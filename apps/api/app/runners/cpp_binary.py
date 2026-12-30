"""C++ binary runner — executes a prebuilt system binary."""

from __future__ import annotations

import glob as globmod
import logging
import os
from pathlib import Path

from app.core.config import settings
from app.models.job import Job, JobInput
from app.models.tool import Tool
from app.runners.base import BaseRunner
from app.runners.command import render_command_template

logger = logging.getLogger(__name__)


class CppBinaryRunner(BaseRunner):
    """Runner for prebuilt C++ executables already present on the system.

    Validates that ``tool.executable_path`` is present and executable during
    workdir preparation.
    """

    # ------------------------------------------------------------------
    # BaseRunner interface
    # ------------------------------------------------------------------

    def prepare_workdir(self, job: Job, tool: Tool) -> Path:
        workdir = Path(settings.artifact_storage_root) / "workdirs" / job.id
        workdir.mkdir(parents=True, exist_ok=True)

        # Validate the executable
        if tool.executable_path:
            exe = Path(tool.executable_path)
            if not exe.is_file():
                raise FileNotFoundError(f"Executable not found: {tool.executable_path}")
            if not os.access(exe, os.X_OK):
                raise PermissionError(f"Executable is not runnable: {tool.executable_path}")
        else:
            raise ValueError("No executable_path configured for binary tool.")

        return workdir

    def render_command(
        self, tool: Tool, job_input: JobInput | None, workdir: Path | None = None
    ) -> list[str]:
        template = tool.default_command_template
        if not template:
            exe = tool.executable_path or "echo"
            return [exe]

        input_vars: dict = {}
        if job_input and job_input.input_json:
            input_vars = dict(job_input.input_json)

        # Resolve ${executable}
        if tool.executable_path:
            input_vars["executable"] = tool.executable_path

        # ${workdir} is the job's working folder; a placeholder when rendered
        # without one (to preview a command).
        if workdir is None:
            workdir = Path(settings.artifact_storage_root) / "workdirs" / "render"
        return render_command_template(template, input_vars, workdir)

    def execute(self, job_id: str, db_url: str) -> None:
        self.run(job_id, db_url)

    def collect_artifacts(self, job: Job, workdir: Path) -> list[Path]:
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

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def validate_config(tool: Tool) -> list[str]:
        """Validate that *tool* has a complete configuration for this runner.

        Returns a list of human-readable problem strings.  An empty list
        means the configuration is valid.

        Parameters
        ----------
        tool:
            The :class:`~app.models.tool.Tool` instance to validate.
        """
        problems: list[str] = []
        if not tool.executable_path:
            problems.append("executable_path is required for cpp/binary tools")
            return problems

        # If an executable path is configured, ensure it exists and is runnable.
        exe = Path(tool.executable_path)
        if not exe.is_file():
            problems.append(f"Executable not found at '{tool.executable_path}'.")
        elif not os.access(exe, os.X_OK):
            problems.append(
                f"Executable at '{tool.executable_path}' is not runnable "
                "(missing execute permission)."
            )
        return problems
