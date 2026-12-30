"""Runbase worker entry point.

Creates the scheduler that SCHEDULER names (local or slurm) and runs a
continuous poll loop; --batch runs the pending jobs locally once and exits.
Can be invoked as::

    python -m app.workers

The poll interval and worker count can be configured via
environment variables or command-line arguments.
"""

from __future__ import annotations

import logging
import signal
import time

from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db.session import create_engine_for
from app.models.job import Job
from app.schedulers.local_scheduler import LocalScheduler
from app.services import dependencies

logger = logging.getLogger(__name__)

_shutdown_requested = False


def _handle_signal(signum: int, frame: object) -> None:
    global _shutdown_requested
    _shutdown_requested = True
    logger.info("Shutdown signal received (signal %d).", signum)


def build_scheduler(db_url: str, max_workers: int):
    """The scheduler that SCHEDULER names: local (thread pool) or slurm."""
    if settings.scheduler == "slurm":
        from app.schedulers.slurm_adapter import SlurmAdapter

        return SlurmAdapter(db_url)
    return LocalScheduler(db_url=db_url, max_workers=max_workers)


def run_worker(
    poll_interval: float | None = None,
    max_workers: int | None = None,
) -> None:
    """Start the worker poll loop.

    Parameters
    ----------
    poll_interval:
        Seconds between each poll cycle (default: WORKER_POLL_INTERVAL).
    max_workers:
        Maximum concurrent jobs in the thread pool (default: WORKER_CONCURRENCY).
    """
    if poll_interval is None:
        poll_interval = settings.worker_poll_interval
    if max_workers is None:
        max_workers = settings.worker_concurrency
    global _shutdown_requested
    _shutdown_requested = False

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    db_url = settings.database_url
    scheduler = build_scheduler(db_url, max_workers)

    logger.info(
        "Runbase worker started (poll_interval=%.1fs, max_workers=%d).",
        poll_interval,
        max_workers,
    )

    try:
        while not _shutdown_requested:
            scheduler.poll()
            time.sleep(poll_interval)
    except KeyboardInterrupt:
        logger.info("Worker interrupted.")
    finally:
        logger.info("Shutting down scheduler…")
        scheduler.shutdown(wait=True)
        logger.info("Worker stopped.")


def run_batch(batch_size: int | None = None, max_workers: int | None = None) -> int:
    """Process up to *batch_size* pending jobs, then exit.

    Returns the number of jobs dispatched.  Useful for cron-style
    execution or CI pipelines.

    Raises ``ValueError`` if *batch_size* is zero or negative.
    """
    if batch_size is None:
        size = settings.batch_size
    else:
        size = batch_size

    if max_workers is None:
        max_workers = settings.worker_concurrency
    if size <= 0:
        raise ValueError(f"batch_size must be a positive integer, got {size}.")
    db_url = settings.database_url
    scheduler = LocalScheduler(db_url=db_url, max_workers=max_workers)

    logger.info("Batch worker starting (batch_size=%d).", size)
    dispatched = 0

    engine = create_engine_for(db_url)
    session_factory = sessionmaker(bind=engine)
    db = session_factory()

    try:
        dependencies.cancel_blocked(db)
        pending_jobs = (
            dependencies.runnable_pending(db).order_by(Job.created_at.asc()).limit(size).all()
        )
        for job in pending_jobs:
            scheduler.enqueue(job.id)
            dispatched += 1
    finally:
        db.close()
        engine.dispose()

    logger.info("Batch worker dispatched %d jobs. Waiting for completion.", dispatched)
    scheduler.shutdown(wait=True)
    logger.info("Batch worker finished.")
    return dispatched
