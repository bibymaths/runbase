"""Abstract base runner — template-method pattern for job execution."""

from __future__ import annotations

import logging
import os
import platform
import socket
import subprocess
import threading
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.core.errors import DomainValidationError
from app.models.job import Job, JobInput
from app.models.tool import Tool
from app.services import artifact_service, log_service
from app.services.job_service import record_result, transition_status

logger = logging.getLogger(__name__)

_LOG_CHUNK_SIZE = 4096

# Minimal safe environment keys allowed to pass through to subprocesses
_SAFE_ENV_KEYS = {"PATH", "HOME", "LANG", "LC_ALL", "TMPDIR", "TMP", "TEMP"}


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
    def render_command(self, tool: Tool, job_input: JobInput | None) -> list[str]:
        """Build the command-line argument list for execution."""
        ...

    @abstractmethod
    def execute(self, job_id: str, db_url: str) -> None:
        """Run the job's command (called from the template ``run`` method)."""
        ...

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
    def _make_preexec(timeout_seconds: int | None = None) -> object:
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
                resource.setrlimit(
                    resource.RLIMIT_CPU, (timeout_seconds, hard)
                )

            # Address-space limit — 4 GiB
            _4GB = 4 * 1024 * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_AS, (_4GB, _4GB))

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
        7. Stream stdout/stderr via threads
        8. Check exit code
        9. Collect and register artifacts
        10. Persist JobResult
        11. Transition to ``succeeded`` or ``failed``
        """
        engine = create_engine(db_url, pool_pre_ping=True)
        session_factory = sessionmaker(bind=engine)
        db: Session = session_factory()

        try:
            job = db.query(Job).filter(Job.id == job_id).first()
            if job is None:
                logger.error("Job %s not found — aborting run.", job_id)
                return

            tool = db.query(Tool).filter(Tool.id == job.tool_id).first()
            if tool is None:
                logger.error(
                    "Tool %s not found for job %s.", job.tool_id, job_id
                )
                return

            hostname = socket.gethostname()

            # Transition: pending/queued → running (idempotent-safe)
            try:
                transition_status(
                    db, job.id, "running", runner_host=hostname
                )
            except DomainValidationError:
                logger.warning(
                    "Job %s could not transition to running "
                    "(current status: %s) — skipping.",
                    job_id,
                    job.status,
                )
                return

            # Prepare workdir
            workdir = self.prepare_workdir(job, tool)
            job.working_directory = str(workdir)
            db.commit()

            # Get primary input
            job_input = (
                db.query(JobInput)
                .filter(JobInput.job_id == job.id)
                .first()
            )

            # Render command
            cmd = self.render_command(tool, job_input)
            logger.info(
                "Executing command for job %s: %s", job.public_id, cmd
            )

            # Subprocess execution
            timeout = job.timeout_seconds or settings.default_job_timeout
            env = self._sanitize_env(workdir)
            preexec = self._make_preexec(timeout)

            exit_code: int | None = None
            failure_reason: str | None = None
            started = datetime.now(UTC)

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

                # Stream stdout and stderr concurrently via threads
                def _stream(pipe, stream_type: str) -> None:
                    while True:
                        chunk = pipe.read(_LOG_CHUNK_SIZE)
                        if not chunk:
                            break
                        log_service.append_log(
                            db,
                            job.id,
                            stream_type,
                            chunk.decode("utf-8", errors="replace"),
                        )

                stdout_thread = None
                stderr_thread = None

                if proc.stdout:
                    stdout_thread = threading.Thread(
                        target=_stream,
                        args=(proc.stdout, "stdout"),
                        daemon=True,
                    )
                    stdout_thread.start()

                if proc.stderr:
                    stderr_thread = threading.Thread(
                        target=_stream,
                        args=(proc.stderr, "stderr"),
                        daemon=True,
                    )
                    stderr_thread.start()

                exit_code = proc.wait(timeout=timeout)
                if stdout_thread is not None:
                    stdout_thread.join(timeout=5)
                if stderr_thread is not None:
                    stderr_thread.join(timeout=5)

            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
                failure_reason = f"Process timed out after {timeout}s."
                logger.warning("Job %s timed out.", job.public_id)
                elapsed = (datetime.now(UTC) - started).total_seconds()
                record_result(
                    db,
                    job.id,
                    success=False,
                    summary={"reason": "timeout", "timeout": timeout},
                    metrics={"wall_time_s": round(elapsed, 2)},
                )
                transition_status(
                    db,
                    job.id,
                    "timed_out",
                    exit_code=-1,
                    failure_reason=failure_reason,
                )
                return

            except OSError as exc:
                failure_reason = f"Failed to start process: {exc}"
                logger.error(
                    "Job %s process error: %s", job.public_id, exc
                )
                record_result(
                    db,
                    job.id,
                    success=False,
                    summary={"reason": "os_error", "error": str(exc)},
                )
                transition_status(
                    db,
                    job.id,
                    "failed",
                    exit_code=-1,
                    failure_reason=failure_reason,
                )
                return

            elapsed = (datetime.now(UTC) - started).total_seconds()

            # Determine outcome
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

                record_result(
                    db,
                    job.id,
                    success=True,
                    summary={"artifacts_collected": len(artifact_paths)},
                    metrics={"wall_time_s": round(elapsed, 2)},
                )
                transition_status(
                    db, job.id, "succeeded", exit_code=exit_code
                )
            else:
                failure_reason = (
                    f"Process exited with code {exit_code}."
                )
                record_result(
                    db,
                    job.id,
                    success=False,
                    summary={"reason": "non_zero_exit"},
                    metrics={
                        "wall_time_s": round(elapsed, 2),
                        "exit_code": exit_code,
                    },
                )
                transition_status(
                    db,
                    job.id,
                    "failed",
                    exit_code=exit_code,
                    failure_reason=failure_reason,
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
                logger.exception(
                    "Could not mark job %s as failed.", job_id
                )
        finally:
            db.close()
            engine.dispose()
