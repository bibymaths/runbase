"""Local runner — executes jobs as subprocesses on the current machine."""

from __future__ import annotations

import glob as globmod
import logging
from pathlib import Path

from app.core.config import settings
from app.models.job import Job, JobInput
from app.models.tool import Tool
from app.runners.base import BaseRunner
from app.runners.command import render_command_template

logger = logging.getLogger(__name__)


class LocalRunner(BaseRunner):
    """Concrete runner that executes jobs locally via subprocess.

    Working directories are created under
    ``<artifact_storage_root>/workdirs/<job_id>/``.
    """

    def prepare_workdir(self, job: Job, tool: Tool) -> Path:
        workdir = Path(settings.artifact_storage_root) / "workdirs" / job.id
        workdir.mkdir(parents=True, exist_ok=True)
        return workdir

    def render_command(self, tool: Tool, job_input: JobInput | None) -> list[str]:
        """Render the tool's command template with input variables.

        Falls back to a simple ``echo`` command if no template is defined.
        """
        template = tool.default_command_template
        if not template:
            return ["echo", "no command template defined"]

        input_vars: dict = {}
        if job_input and job_input.input_json:
            input_vars = dict(job_input.input_json)

        # workdir placeholder — will be substituted by render_command_template
        # but we need a temporary path here; the real workdir is set by run()
        workdir = Path(settings.artifact_storage_root) / "workdirs" / "render"
        return render_command_template(template, input_vars, workdir)

    def execute(self, job_id: str, db_url: str) -> None:
        """Execute a job by delegating to the base ``run`` template method."""
        self.run(job_id, db_url)

    def collect_artifacts(self, job: Job, workdir: Path) -> list[Path]:
        """Collect output files based on the tool's artifact_rules_json.

        ``artifact_rules_json`` is expected to be a list of glob patterns
        relative to the working directory. If no rules are defined, all
        files in the workdir are collected.
        """
        from sqlalchemy.orm import Session, object_session

        tool: Tool | None = None
        session: Session | None = object_session(job)
        if session is not None:
            tool = session.query(Tool).filter(Tool.id == job.tool_id).first()

        patterns: list[str] = []
        if tool and tool.artifact_rules_json:
            rules = tool.artifact_rules_json
            if isinstance(rules, list):
                patterns = rules
            elif isinstance(rules, dict) and "patterns" in rules:
                patterns = rules["patterns"]

        collected: list[Path] = []
        if patterns:
            for pattern in patterns:
                matched = globmod.glob(str(workdir / pattern), recursive=True)
                for m in matched:
                    p = Path(m)
                    if p.is_file():
                        collected.append(p)
        else:
            # Default: collect all files in the workdir
            for p in workdir.iterdir():
                if p.is_file():
                    collected.append(p)

        return collected

    def run(self, job_id: str, db_url: str) -> None:
        """Override to ensure workdir substitution in the rendered command."""
        # We override run to inject the real workdir into command rendering.
        # The base run() handles the full lifecycle, but we need to intercept
        # the command rendering step.
        import socket
        import subprocess

        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker

        from app.models.job import Job as JobModel
        from app.models.job import JobInput as JobInputModel
        from app.models.tool import Tool as ToolModel
        from app.runners.command import render_command_template as render_cmd
        from app.services import artifact_service, log_service
        from app.services.job_service import transition_status

        engine = create_engine(db_url, pool_pre_ping=True)
        session_factory = sessionmaker(bind=engine)
        db = session_factory()

        try:
            job = db.query(JobModel).filter(JobModel.id == job_id).first()
            if job is None:
                logger.error("Job %s not found — aborting run.", job_id)
                return

            tool = db.query(ToolModel).filter(ToolModel.id == job.tool_id).first()
            if tool is None:
                logger.error("Tool %s not found for job %s.", job.tool_id, job_id)
                return

            hostname = socket.gethostname()

            try:
                transition_status(db, job.id, "running", runner_host=hostname)
            except Exception:
                logger.exception("Failed to transition job %s to running.", job_id)
                return

            workdir = self.prepare_workdir(job, tool)
            job.working_directory = str(workdir)
            db.commit()

            job_input = db.query(JobInputModel).filter(JobInputModel.job_id == job.id).first()

            # Render command with real workdir
            template = tool.default_command_template
            if template:
                input_vars: dict = {}
                if job_input and job_input.input_json:
                    input_vars = dict(job_input.input_json)
                cmd = render_cmd(template, input_vars, workdir)
            else:
                cmd = ["echo", "no command template defined"]

            logger.info("Executing command for job %s: %s", job.public_id, cmd)

            timeout = job.timeout_seconds or 3600
            exit_code: int | None = None
            failure_reason: str | None = None
            chunk_size = 4096

            try:
                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    cwd=str(workdir),
                )

                if proc.stdout:
                    while True:
                        chunk = proc.stdout.read(chunk_size)
                        if not chunk:
                            break
                        log_service.append_log(
                            db, job.id, "stdout",
                            chunk.decode("utf-8", errors="replace"),
                        )

                if proc.stderr:
                    while True:
                        chunk = proc.stderr.read(chunk_size)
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
                    db, job.id, "timed_out",
                    exit_code=-1, failure_reason=failure_reason,
                )
                return

            except OSError as exc:
                failure_reason = f"Failed to start process: {exc}"
                logger.error("Job %s process error: %s", job.public_id, exc)
                transition_status(
                    db, job.id, "failed",
                    exit_code=-1, failure_reason=failure_reason,
                )
                return

            if exit_code == 0:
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
                    db, job.id, "failed",
                    exit_code=exit_code, failure_reason=failure_reason,
                )

        except Exception:
            logger.exception("Unexpected error running job %s.", job_id)
            try:
                transition_status(
                    db, job_id, "failed",
                    exit_code=-1, failure_reason="Unexpected runner error.",
                )
            except Exception:
                logger.exception("Could not mark job %s as failed.", job_id)
        finally:
            db.close()
            engine.dispose()
