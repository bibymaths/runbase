"""C++ submodule runner — builds and executes C++ tools from local source."""

from __future__ import annotations

import glob as globmod
import logging
import subprocess
from pathlib import Path

from app.core.config import settings
from app.models.job import Job, JobInput
from app.models.tool import Tool
from app.runners.base import BaseRunner
from app.runners.command import render_command_template

logger = logging.getLogger(__name__)


class CppSubmoduleRunner(BaseRunner):
    """Runner for C++ tools compiled from a local source tree.

    Expects ``tool.source_reference`` to point to a directory with a
    ``CMakeLists.txt`` (or similar build system) and ``tool.executable_path``
    to indicate where the compiled binary will be after building.
    """

    # ------------------------------------------------------------------
    # BaseRunner interface
    # ------------------------------------------------------------------

    def prepare_workdir(self, job: Job, tool: Tool) -> Path:
        workdir = Path(settings.artifact_storage_root) / "workdirs" / job.id
        workdir.mkdir(parents=True, exist_ok=True)

        # Build the binary if it doesn't exist yet
        if tool.executable_path:
            exe = Path(tool.executable_path)
            if not exe.is_file():
                logger.info(
                    "Executable %s not found — attempting build …",
                    tool.executable_path,
                )
                self._build(tool)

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

        # Resolve ${executable} from the tool's executable_path
        if tool.executable_path:
            input_vars["executable"] = str(Path(tool.executable_path).resolve())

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
            problems.append("source_reference is required for cpp/submodule tools")
        if not tool.executable_path:
            problems.append("executable_path is required for cpp/submodule tools")
        return problems

    @staticmethod
    def _build(tool: Tool) -> None:
        """Run a CMake build in the tool's source directory."""
        if not tool.source_reference:
            raise FileNotFoundError("No source_reference configured for tool.")

        src = Path(tool.source_reference)
        if not src.is_dir():
            raise FileNotFoundError(f"Source directory does not exist: {src}")

        build_dir = src / "build"
        build_dir.mkdir(parents=True, exist_ok=True)

        logger.info("Building C++ tool in %s …", build_dir)
        subprocess.check_call(["cmake", ".."], cwd=str(build_dir))
        subprocess.check_call(["make"], cwd=str(build_dir))
        logger.info("Build complete.")
