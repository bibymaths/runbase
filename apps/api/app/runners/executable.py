"""executable runner: a program in any language (Rust, Go, Fortran, C, ...).

A tool with ``install_mode="executable"`` names its program in
``executable_path``: a path, or a name looked up on the worker's PATH. The
command is the tool's template, with ``${executable}`` for the program, or the
program followed by the job's inputs as ``--name value`` options. It runs like
every runner: in the job's working folder, without a shell, with a sanitised
environment, resource limits and the timeout.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from app.core.config import REPO_DIR
from app.models.job import Job, JobInput
from app.models.tool import Tool
from app.runners.command import CommandRenderError, inputs_as_options, render_command_template
from app.runners.local_runner import LocalRunner


class ExecutableError(CommandRenderError):
    """The tool's program cannot be found or run."""


def resolve(name: str | None) -> str:
    """The program's absolute path: checked to exist and to be runnable."""
    if not name:
        raise ExecutableError("An executable tool needs executable_path: a path or a name on PATH.")
    if os.sep in name:
        path = Path(name).expanduser()
        if not path.is_absolute():
            # Relative to the repository, like tools/examples/executable/count.sh.
            path = REPO_DIR / path
        if not path.is_file():
            raise ExecutableError(f"The program {name} was not found.")
    else:
        found = shutil.which(name, path=os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"))
        if found is None:
            raise ExecutableError(f"The program {name} was not found on PATH.")
        path = Path(found)
    if not os.access(path, os.X_OK):
        raise ExecutableError(f"The program {path} is not executable.")
    return str(path.resolve())


class ExecutableRunner(LocalRunner):
    """Run ``executable_path`` (any language), from its template or with options."""

    def prepare_workdir(self, job: Job, tool: Tool) -> Path:
        resolve(tool.executable_path)  # fail early, with the reason
        return super().prepare_workdir(job, tool)

    def render_command(
        self, tool: Tool, job_input: JobInput | None, workdir: Path | None = None
    ) -> list[str]:
        program = resolve(tool.executable_path)
        inputs = dict(job_input.input_json) if job_input and job_input.input_json else {}
        if tool.default_command_template:
            return render_command_template(
                tool.default_command_template,
                {**inputs, "executable": program},
                workdir or Path("."),
            )
        return [program, *inputs_as_options(inputs)]
