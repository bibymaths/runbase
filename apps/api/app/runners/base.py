"""Abstract base runner — template-method pattern for job execution."""

from __future__ import annotations

import logging
import os
import platform
import queue
import socket
import subprocess
import threading
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.core.errors import DomainValidationError
from app.db.session import create_engine_for
from app.models.job import Job, JobEvent, JobInput
from app.models.tool import Tool
from app.runners.command import CommandRenderError
from app.services import artifact_service, log_service
from app.services.job_service import record_result, transition_status

logger = logging.getLogger(__name__)

_LOG_CHUNK_SIZE = 4096

# Minimal safe environment keys allowed to pass through to subprocesses
_SAFE_ENV_KEYS = {"PATH", "HOME", "LANG", "LC_ALL", "TMPDIR", "TMP", "TEMP"}


def setup_failure(exc: Exception) -> str:
    """The reason a tool could not be set up, for the job's failure_reason."""
    if isinstance(exc, CommandRenderError):
        return str(exc)
    return f"Could not set up the tool: {type(exc).__name__}: {exc}"


def record_environment(db, job: Job, env_info: dict | None) -> None:
    """Record what the job runs in (an ``env.resolved`` event), if anything."""
    if env_info:
        db.add(
            JobEvent(
                job_id=job.id,
                level="info",
                event_type="env.resolved",
                message=f"Environment: {env_info.get('manager')}",
                payload_json=env_info,
            )
        )


class BaseRunner(ABC):
    """Abstract base class for job runners.

    Subclasses implement the four abstract methods; the ``run`` template
    method orchestrates the full lifecycle of a job execution.
    """

    @abstractmethod
    def prepare_workdir(self, job: Job, tool: Tool) -> Path:
        """Create and return the working directory for this job."""
        ...

    @abstractmethod
    def render_command(
        self, tool: Tool, job_input: JobInput | None, workdir: Path | None = None
    ) -> list[str]:
        """Build the command-line argument list; ``${workdir}`` is ``workdir``."""
        ...

    @abstractmethod
    def execute(self, job_id: str, db_url: str) -> None:
        """Run the job's command (called from the template ``run`` method)."""
        ...

    def environment_info(self, tool: Tool) -> dict | None:
        """What the job runs in, recorded on the job (an ``env.resolved`` event
        and the result's summary); None when there is nothing to record."""
        return None

    def on_timeout(self, tool: Tool, workdir: Path) -> None:
        """Called after a timed-out command was killed, for what it leaves
        running (a Docker container); nothing by default."""

    def job_env(self, tool: Tool) -> dict[str, str]:
        """Variables the runner adds to the job's sanitised environment (an R
        library, a Julia project); none by default."""
        return {}

    @abstractmethod
    def collect_artifacts(self, job: Job, workdir: Path) -> list[Path]:
        """Gather output artifact file paths from the working directory."""
        ...

    # ------------------------------------------------------------------
    # Security helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _sanitize_env(workdir: Path | None = None) -> dict[str, str]:
        """Build a minimal environment dict for subprocess execution.

        Only propagates safe, non-secret variables from the host
        environment.  The subprocess inherits a restricted PATH and
        TMPDIR pointing into the working directory when available.
        """
        env: dict[str, str] = {}
        for key in _SAFE_ENV_KEYS:
            val = os.environ.get(key)
            if val is not None:
                env[key] = val

        # Ensure a PATH always exists
        if "PATH" not in env:
            env["PATH"] = "/usr/local/bin:/usr/bin:/bin"

        # Point TMPDIR into the workdir so scratch files stay contained
        if workdir is not None:
            tmp = workdir / "tmp"
            tmp.mkdir(exist_ok=True)
            env["TMPDIR"] = str(tmp)

        return env

    @staticmethod
    def _make_preexec(timeout_seconds: int | None = None, memory_mb: int | None = None) -> object:
        """Return a preexec_fn that sets resource limits on Linux.

        On non-Linux platforms returns *None* (no-op).
        """
        if platform.system() != "Linux":
            return None

        def _set_limits() -> None:
            import resource

            # CPU time limit — soft = timeout, hard = timeout + 60s grace
            if timeout_seconds and timeout_seconds > 0:
                hard = timeout_seconds + 60
                resource.setrlimit(resource.RLIMIT_CPU, (timeout_seconds, hard))

            # Address-space limit: the tool's memory_mb, else JOB_MEMORY_LIMIT_MB
            # (0: none).
            limit_mb = settings.job_memory_limit_mb if memory_mb is None else memory_mb
            if limit_mb > 0:
                limit = limit_mb * 1024 * 1024
                resource.setrlimit(resource.RLIMIT_AS, (limit, limit))

        return _set_limits

    # ------------------------------------------------------------------
    # Template method
    # ------------------------------------------------------------------

    def run(self, job_id: str, db_url: str) -> None:  # noqa: C901
        """Template method: execute a job through its full lifecycle.

        1. Open a dedicated DB session
        2. Load job and tool
        3. Transition to ``running``
        4. Prepare working directory
        5. Render command
        6. Execute subprocess with timeout, sanitized env, and rlimits
        7. Collect stdout/stderr via a thread-safe queue; write to DB on the
           main thread after both reader threads complete
        8. Check exit code
        9. Transition to ``succeeded`` or ``failed`` *first*, then persist
           JobResult — if the transition is blocked (e.g., concurrent cancel)
           result persistence is skipped to avoid inconsistent state
        10. Collect and register artifacts on success
        """
        engine = create_engine_for(db_url)
        session_factory = sessionmaker(bind=engine)
        db: Session = session_factory()

        try:
            job = db.query(Job).filter(Job.id == job_id).first()
            if job is None:
                logger.error("Job %s not found — aborting run.", job_id)
                return

            tool = db.query(Tool).filter(Tool.id == job.tool_id).first()
            if tool is None:
                logger.error("Tool %s not found for job %s.", job.tool_id, job_id)
                return

            hostname = socket.gethostname()

            # Transition: pending/queued → running (idempotent-safe)
            try:
                transition_status(db, job.id, "running", runner_host=hostname)
            except DomainValidationError:
                logger.warning(
                    "Job %s could not transition to running (current status: %s) — skipping.",
                    job_id,
                    job.status,
                )
                return

            # Prepare workdir. A tool that cannot be set up (a missing program,
            # a failed build or install) fails the job with the reason.
            try:
                workdir = self.prepare_workdir(job, tool)
            except Exception as exc:
                reason = setup_failure(exc)
                logger.warning("Job %s: %s", job.public_id, reason)
                transition_status(db, job.id, "failed", exit_code=-1, failure_reason=reason)
                record_result(db, job.id, success=False, summary={"reason": "setup_failed"})
                return
            job.working_directory = str(workdir)
            db.commit()

            # The outputs of the jobs this one waited for: <workdir>/inputs/<alias>/.
            from app.services import dependencies

            dependencies.stage_inputs(db, job, workdir)

            # Get primary input
            job_input = db.query(JobInput).filter(JobInput.job_id == job.id).first()

            # The environment the job runs in (e.g. a lock file's hash), and the
            # command. A tool that cannot be run fails with the reason.
            try:
                env_info = self.environment_info(tool)
                cmd = self.render_command(tool, job_input, workdir)
            except CommandRenderError as exc:
                transition_status(db, job.id, "failed", exit_code=-1, failure_reason=str(exc))
                record_result(db, job.id, success=False, summary={"reason": "invalid_tool"})
                return
            extra = {"environment": env_info} if env_info else {}
            record_environment(db, job, env_info)
            db.commit()
            logger.info("Executing command for job %s: %s", job.public_id, cmd)

            # Subprocess execution
            timeout = job.timeout_seconds or settings.default_job_timeout
            env = self._sanitize_env(workdir)
            env.update(self.job_env(tool))
            memory_mb = (tool.resource_defaults_json or {}).get("memory_mb")
            preexec = self._make_preexec(timeout, int(memory_mb) if memory_mb else None)

            # Thread-safe queue collects (stream_type, content) tuples from
            # reader threads; the main thread drains it after join.
            log_queue: queue.Queue[tuple[str, str]] = queue.Queue()
            threads: list[threading.Thread] = []

            def _stream(pipe, stream_type: str) -> None:
                while True:
                    chunk = pipe.read(_LOG_CHUNK_SIZE)
                    if not chunk:
                        break
                    log_queue.put((stream_type, chunk.decode("utf-8", errors="replace")))

            def _flush_log_queue() -> None:
                """Drain the log queue and write chunks to DB (main thread)."""
                while True:
                    try:
                        stream_type, content = log_queue.get_nowait()
                        log_service.append_log(db, job.id, stream_type, content)
                    except queue.Empty:
                        break

            exit_code: int | None = None
            failure_reason: str | None = None
            started = datetime.now(UTC)
            proc: subprocess.Popen | None = None

            try:
                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    cwd=str(workdir),
                    env=env,
                    preexec_fn=preexec,
                )

                # Seashells session URL (stored even if streaming fails)
                if settings.seashells_enabled and proc.pid:
                    url = f"{settings.seashells_url}/s/{job.public_id}"
                    job.seashells_session_url = url
                    db.commit()

                # Start non-daemon reader threads — they push chunks into the
                # shared queue; no DB access from these threads.
                if proc.stdout:
                    t = threading.Thread(target=_stream, args=(proc.stdout, "stdout"))
                    t.start()
                    threads.append(t)

                if proc.stderr:
                    t = threading.Thread(target=_stream, args=(proc.stderr, "stderr"))
                    t.start()
                    threads.append(t)

                exit_code = proc.wait(timeout=timeout)

                # Process exited — pipes are closed so threads will finish.
                for t in threads:
                    t.join()

                # Write all collected log chunks serially on the main thread.
                _flush_log_queue()

            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
                self.on_timeout(tool, workdir)
                # Pipes are now closed; join threads so all chunks are captured.
                for t in threads:
                    t.join()
                _flush_log_queue()
                failure_reason = f"Process timed out after {timeout}s."
                logger.warning("Job %s timed out.", job.public_id)
                elapsed = (datetime.now(UTC) - started).total_seconds()
                # Transition first; skip result if transition is blocked.
                try:
                    transition_status(
                        db,
                        job.id,
                        "timed_out",
                        exit_code=-1,
                        failure_reason=failure_reason,
                    )
                except DomainValidationError:
                    logger.warning(
                        "Job %s could not transition to timed_out — skipping.",
                        job.public_id,
                    )
                    return
                record_result(
                    db,
                    job.id,
                    success=False,
                    summary={**extra, "reason": "timeout", "timeout": timeout},
                    metrics={"wall_time_s": round(elapsed, 2)},
                )
                return

            except OSError as exc:
                failure_reason = f"Failed to start process: {exc}"
                logger.error("Job %s process error: %s", job.public_id, exc)
                for t in threads:
                    t.join()
                _flush_log_queue()
                try:
                    transition_status(
                        db,
                        job.id,
                        "failed",
                        exit_code=-1,
                        failure_reason=failure_reason,
                    )
                except DomainValidationError:
                    logger.warning(
                        "Job %s could not transition to failed — skipping.",
                        job.public_id,
                    )
                    return
                record_result(
                    db,
                    job.id,
                    success=False,
                    summary={**extra, "reason": "os_error", "error": str(exc)},
                )
                return

            elapsed = (datetime.now(UTC) - started).total_seconds()

            # Determine outcome — transition first, persist result only on
            # success so a concurrent cancel cannot produce a contradictory
            # JobResult.
            if exit_code == 0:
                artifact_paths = self.collect_artifacts(job, workdir)
                for i, ap in enumerate(artifact_paths):
                    artifact_service.register_artifact(
                        db=db,
                        job_id=job.id,
                        file_path=ap,
                        category="output",
                        logical_name=ap.name,
                        is_primary=(i == 0),
                    )

                try:
                    transition_status(db, job.id, "succeeded", exit_code=exit_code)
                except DomainValidationError:
                    logger.warning(
                        "Job %s could not transition to succeeded — skipping.",
                        job.public_id,
                    )
                    return
                record_result(
                    db,
                    job.id,
                    success=True,
                    summary={**extra, "artifacts_collected": len(artifact_paths)},
                    metrics={"wall_time_s": round(elapsed, 2)},
                )
            else:
                failure_reason = f"Process exited with code {exit_code}."
                try:
                    transition_status(
                        db,
                        job.id,
                        "failed",
                        exit_code=exit_code,
                        failure_reason=failure_reason,
                    )
                except DomainValidationError:
                    logger.warning(
                        "Job %s could not transition to failed — skipping.",
                        job.public_id,
                    )
                    return
                record_result(
                    db,
                    job.id,
                    success=False,
                    summary={**extra, "reason": "non_zero_exit"},
                    metrics={
                        "wall_time_s": round(elapsed, 2),
                        "exit_code": exit_code,
                    },
                )

        except Exception:
            logger.exception("Unexpected error running job %s.", job_id)
            try:
                transition_status(
                    db,
                    job_id,
                    "failed",
                    exit_code=-1,
                    failure_reason="Unexpected runner error.",
                )
            except Exception:
                logger.exception("Could not mark job %s as failed.", job_id)
        finally:
            # After-job hooks: once per finished job, never changing its status.
            from app import hooks

            hooks.run_after_job(db, job_id)
            db.close()
            engine.dispose()
