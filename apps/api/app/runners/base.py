"""Abstract base runner — template-method pattern for job execution."""

from __future__ import annotations

import logging
import socket
import subprocess
from abc import ABC, abstractmethod
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.models.job import Job, JobInput
from app.models.tool import Tool
from app.services import artifact_service, log_service
from app.services.job_service import transition_status

logger = logging.getLogger(__name__)

# Maximum bytes to read per log chunk from stdout/stderr
_LOG_CHUNK_SIZE = 4096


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
    def render_command(self, tool: Tool, job_input: JobInput) -> list[str]:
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

    def run(self, job_id: str, db_url: str) -> None:  # noqa: C901
        """Template method: execute a job through its full lifecycle.

        1. Open a dedicated DB session
        2. Load job and tool
        3. Transition to ``running``
        4. Prepare working directory
        5. Render command
        6. Execute subprocess with timeout
        7. Capture stdout/stderr as log chunks
        8. Check exit code
        9. Collect and register artifacts
        10. Transition to ``succeeded`` or ``failed``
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
                logger.error("Tool %s not found for job %s.", job.tool_id, job_id)
                return

            hostname = socket.gethostname()

            # Transition: pending/queued -> running
            try:
                transition_status(
                    db,
                    job.id,
                    "running",
                    runner_host=hostname,
                )
            except Exception:
                logger.exception("Failed to transition job %s to running.", job_id)
                return

            # Prepare workdir
            workdir = self.prepare_workdir(job, tool)
            job.working_directory = str(workdir)
            db.commit()

            # Get the first input (primary input for the job)
            job_input = db.query(JobInput).filter(JobInput.job_id == job.id).first()

            # Render command
            cmd = self.render_command(tool, job_input)
            logger.info("Executing command for job %s: %s", job.public_id, cmd)

            # Execute subprocess
            timeout = job.timeout_seconds or 3600
            exit_code: int | None = None
            failure_reason: str | None = None

            try:
                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    cwd=str(workdir),
                )

                # Stream stdout
                if proc.stdout:
                    while True:
                        chunk = proc.stdout.read(_LOG_CHUNK_SIZE)
                        if not chunk:
                            break
                        log_service.append_log(
                            db, job.id, "stdout",
                            chunk.decode("utf-8", errors="replace"),
                        )

                # Stream stderr
                if proc.stderr:
                    while True:
                        chunk = proc.stderr.read(_LOG_CHUNK_SIZE)
                        if not chunk:
                            break
                        log_service.append_log(
                            db, job.id, "stderr",
                            chunk.decode("utf-8", errors="replace"),
                        )

                exit_code = proc.wait(timeout=timeout)

            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
                failure_reason = f"Process timed out after {timeout}s."
                logger.warning("Job %s timed out.", job.public_id)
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
                logger.error("Job %s process error: %s", job.public_id, exc)
                transition_status(
                    db,
                    job.id,
                    "failed",
                    exit_code=-1,
                    failure_reason=failure_reason,
                )
                return

            # Determine outcome
            if exit_code == 0:
                # Collect artifacts
                artifact_paths = self.collect_artifacts(job, workdir)
                for i, artifact_path in enumerate(artifact_paths):
                    artifact_service.register_artifact(
                        db=db,
                        job_id=job.id,
                        file_path=artifact_path,
                        category="output",
                        logical_name=artifact_path.name,
                        is_primary=(i == 0),
                    )

                transition_status(db, job.id, "succeeded", exit_code=exit_code)
            else:
                failure_reason = f"Process exited with code {exit_code}."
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
                logger.exception("Could not mark job %s as failed.", job_id)
        finally:
            db.close()
            engine.dispose()
