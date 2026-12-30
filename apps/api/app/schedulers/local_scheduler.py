"""Local in-process scheduler — dispatches jobs using a thread pool."""

from __future__ import annotations

import logging
import threading
from concurrent.futures import Future, ThreadPoolExecutor

from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.models.job import Job
from app.models.tool import Tool
from app.runners.local_runner import LocalRunner
from app.runners.registry import runner_for
from app.schedulers.base import BaseScheduler
from app.services import dependencies
from app.services.job_service import transition_status

logger = logging.getLogger(__name__)


class LocalScheduler(BaseScheduler):
    """In-process scheduler backed by a :class:`ThreadPoolExecutor`.

    Polls the database for ``pending`` jobs, transitions them to ``queued``,
    and dispatches each in a worker thread to the runner registered for its
    tool (``runner_for``: e.g. env-script), or the plain :class:`LocalRunner`.
    """

    def __init__(
        self,
        db_url: str,
        max_workers: int = 4,
    ) -> None:
        self._db_url = db_url
        self._max_workers = max_workers
        self._executor = ThreadPoolExecutor(max_workers=max_workers)
        self._runner = LocalRunner()
        self._active_futures: dict[str, Future] = {}  # job_id -> Future
        self._lock = threading.Lock()

        from app.db.session import create_engine_for

        self._engine = create_engine_for(db_url)
        self._session_factory = sessionmaker(bind=self._engine)

    def enqueue(self, job_id: str) -> None:
        """Transition job to queued and submit it to the thread pool."""
        db: Session = self._session_factory()
        try:
            transition_status(db, job_id, "queued")
            job = db.get(Job, job_id)
            tool = db.get(Tool, job.tool_id) if job else None
            runner = runner_for(tool) if tool else self._runner
        except Exception:
            logger.exception("Failed to transition job %s to queued.", job_id)
            return
        finally:
            db.close()

        future = self._executor.submit(runner.run, job_id, self._db_url)
        with self._lock:
            self._active_futures[job_id] = future

        future.add_done_callback(lambda f, jid=job_id: self._on_complete(jid, f))

    def poll(self) -> None:
        """Scan for pending jobs, enqueue them, then auto-retry failures."""
        db: Session = self._session_factory()
        try:
            with self._lock:
                active_count = sum(1 for f in self._active_futures.values() if not f.done())

            available_slots = self._max_workers - active_count
            if available_slots <= 0:
                return

            # Jobs whose dependency failed are cancelled; jobs still waiting
            # for one are skipped, so they never take the free slots (#57).
            dependencies.cancel_blocked(db)
            pending_jobs = (
                dependencies.runnable_pending(db)
                .order_by(Job.created_at.asc())
                .limit(available_slots)
                .all()
            )

            for job in pending_jobs:
                logger.info("Scheduler picking up job %s (%s).", job.public_id, job.id)
                self.enqueue(job.id)

        except Exception:
            logger.exception("Error during scheduler poll.")
        finally:
            db.close()

        self._auto_retry()

    def heartbeat(self) -> dict:
        """Return scheduler status metrics."""
        with self._lock:
            active = sum(1 for f in self._active_futures.values() if not f.done())
            total_tracked = len(self._active_futures)

        return {
            "scheduler": "local",
            "max_workers": self._max_workers,
            "active_jobs": active,
            "total_tracked": total_tracked,
            "db_url": self._db_url[:30] + "...",
        }

    def shutdown(self, wait: bool = True) -> None:
        """Gracefully shut down the thread pool."""
        logger.info("Shutting down local scheduler (wait=%s).", wait)
        self._executor.shutdown(wait=wait)
        self._engine.dispose()

    # ------------------------------------------------------------------
    # Auto-retry
    # ------------------------------------------------------------------

    def _auto_retry(self) -> None:
        """Re-enqueue recently failed jobs that haven't exceeded max retries.

        After scheduling a retry the original job's ``retry_count`` is set to
        ``settings.max_retries`` so it is not picked up again on subsequent
        poll cycles. The newly created retry job starts with ``retry_count=0``
        and can itself be retried up to ``max_retries`` times if it fails.
        """
        db: Session = self._session_factory()
        try:
            retryable = (
                db.query(Job)
                .filter(
                    Job.status.in_(["failed", "timed_out"]),
                    Job.retry_count < settings.max_retries,
                )
                .order_by(Job.finished_at.asc())
                .limit(self._max_workers)
                .all()
            )
            for job in retryable:
                logger.info(
                    "Auto-retrying job %s (attempt %d/%d).",
                    job.public_id,
                    job.retry_count + 1,
                    settings.max_retries,
                )
                try:
                    from app.services.job_service import retry_job

                    new_job = retry_job(db, job.public_id)
                    # Exhaust the original's retry budget so it is not picked
                    # up again by future poll cycles.  The new retry job has
                    # its own budget starting from 0.
                    db.refresh(job)
                    job.retry_count = settings.max_retries
                    db.commit()
                    self.enqueue(new_job.id)
                except Exception:
                    logger.exception("Failed to auto-retry job %s.", job.public_id)
        except Exception:
            logger.exception("Error during auto-retry scan.")
        finally:
            db.close()

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _on_complete(self, job_id: str, future: Future) -> None:
        """Callback invoked when a job's future completes."""
        exc = future.exception()
        if exc:
            logger.error("Job %s raised an exception: %s", job_id, exc)

        # Clean up finished futures periodically
        with self._lock:
            if job_id in self._active_futures:
                f = self._active_futures[job_id]
                if f.done():
                    del self._active_futures[job_id]
