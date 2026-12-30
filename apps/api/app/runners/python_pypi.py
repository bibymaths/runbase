"""Python PyPI runner — executes tools installed from the Python Package Index."""

from __future__ import annotations

import glob as globmod
import importlib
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


class PythonPypiRunner(BaseRunner):
    """Runner for Python tools distributed via PyPI.

    On first use the runner can auto-install the package specified by
    ``tool.package_name`` and ``tool.version``.
    """

    # ------------------------------------------------------------------
    # BaseRunner interface
    # ------------------------------------------------------------------

    def prepare_workdir(self, job: Job, tool: Tool) -> Path:
        workdir = Path(settings.artifact_storage_root) / "workdirs" / job.id
        workdir.mkdir(parents=True, exist_ok=True)

        # Verify the package is available, install if missing
        if tool.package_name and not self._is_importable(tool.package_name):
            logger.info(
                "Package %s not found — installing from PyPI …",
                tool.package_name,
            )
            self._pip_install(tool.package_name, tool.version)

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
        if not tool.package_name and not tool.entrypoint:
            problems.append("package_name or entrypoint is required for python/pypi tools")
        if not tool.default_command_template and not tool.entrypoint:
            problems.append("either default_command_template or entrypoint must be set")
        return problems

    @staticmethod
    def _is_importable(package_name: str) -> bool:
        """Return True if *package_name* can be imported."""
        try:
            importlib.import_module(package_name)
            return True
        except ImportError:
            return False

    @staticmethod
    def _pip_install(package_name: str, version: str | None = None) -> None:
        """Install a package from PyPI using pip."""
        spec = f"{package_name}=={version}" if version else package_name
        logger.info("Running: pip install %s", spec)
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", spec, "--quiet"],
        )
