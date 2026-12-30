"""Python submodule runner — executes Python tools installed from local source."""

from __future__ import annotations

import glob as globmod
import logging
import subprocess
import sys
from pathlib import Path

from app.core.config import settings
from app.models.job import Job, JobInput
from app.models.tool import Tool
from app.runners.base import BaseRunner
from app.runners.command import render_command_template

logger = logging.getLogger(__name__)


class PythonSubmoduleRunner(BaseRunner):
    """Runner for Python tools that are vendored as local packages.

    Expects the tool's ``source_reference`` to point to a directory containing
    a ``pyproject.toml`` (or ``setup.py``) that can be ``pip install -e``'d.
    """

    # ------------------------------------------------------------------
    # BaseRunner interface
    # ------------------------------------------------------------------

    def prepare_workdir(self, job: Job, tool: Tool) -> Path:
        workdir = Path(settings.artifact_storage_root) / "workdirs" / job.id
        workdir.mkdir(parents=True, exist_ok=True)

        # Validate source path
        if tool.source_reference:
            src = Path(tool.source_reference)
            if not src.is_dir():
                logger.warning(
                    "Source reference %s does not exist for tool %s.",
                    tool.source_reference,
                    tool.slug,
                )
        return workdir

    def render_command(
        self, tool: Tool, job_input: JobInput | None, workdir: Path | None = None
    ) -> list[str]:
        template = tool.default_command_template
        if not template:
            entrypoint = tool.entrypoint or "echo no-entrypoint"
            return entrypoint.split()

        input_vars: dict = {}
        if job_input and job_input.input_json:
            input_vars = dict(job_input.input_json)

        # Provide a default for optional 'mode' if not supplied
        if "mode" not in input_vars:
            input_vars["mode"] = "fast"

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
        if not tool.source_reference:
            problems.append("source_reference is required for python/submodule tools")
        if not tool.default_command_template and not tool.entrypoint:
            problems.append("either default_command_template or entrypoint must be set")
        return problems

    @staticmethod
    def ensure_installed(tool: Tool) -> None:
        """Run ``pip install -e .`` in the tool's source directory if needed."""
        if not tool.source_reference:
            return
        src = Path(tool.source_reference)
        if not src.is_dir():
            raise FileNotFoundError(f"Source reference directory does not exist: {src}")
        logger.info("Installing Python submodule tool from %s …", src)
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "-e", str(src), "--quiet"],
        )
