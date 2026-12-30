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

    def render_command(
        self, tool: Tool, job_input: JobInput | None, workdir: Path | None = None
    ) -> list[str]:
        """Render the tool's command template with input variables."""
        template = tool.default_command_template
        if not template:
            return ["echo", "no command template defined"]

        input_vars: dict = {}
        if job_input and job_input.input_json:
            input_vars = dict(job_input.input_json)

        # ${workdir} is the job's working folder; a placeholder when rendered
        # without one (to preview a command).
        if workdir is None:
            workdir = Path(settings.artifact_storage_root) / "workdirs" / "render"
        return render_command_template(template, input_vars, workdir)

    def execute(self, job_id: str, db_url: str) -> None:
        """Execute a job by delegating to the base ``run`` template method."""
        self.run(job_id, db_url)

    def collect_artifacts(self, job: Job, workdir: Path) -> list[Path]:
        """Collect output files based on the tool's artifact_rules_json."""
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
            for p in workdir.iterdir():
                if p.is_file():
                    collected.append(p)

        return collected
