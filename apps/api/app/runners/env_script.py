"""env-script runner: a Python script run inside a pixi or uv project's environment.

Many tools are Python libraries rather than executables: their environment is
a project with a lock file. A tool with ``install_mode="env-script"`` names

* ``source_reference``: the project folder (absolute, or relative to the
  repository root), with ``pixi.toml`` (pixi) or a
  ``pyproject.toml`` (uv), and its lock file (``pixi.lock`` or ``uv.lock``);
* ``entrypoint``: the script, relative to the project folder;
* ``package_name``: for pixi, the environment (``pixi run -e``); default
  ``default``.

The command is ``pixi run --manifest-path <project>/pixi.toml --frozen -e <env>
python <script>`` or ``uv run --project <project> --frozen python <script>``,
followed by the job's arguments: the tool's command template when it has one,
or else each input as ``--name value``. ``--frozen`` runs exactly what the
lock file pins, and every job records the lock file's SHA-256 (a
``env.resolved`` event and the result's summary), so it shows which versions
ran. The run itself is the same as every runner's: the job's working folder as
the current directory, a sanitised environment, resource limits, a timeout
and captured output.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from app.core.config import REPO_DIR
from app.models.job import JobInput
from app.models.tool import Tool
from app.runners.command import CommandRenderError, render_command_template
from app.runners.local_runner import LocalRunner


class EnvScriptError(CommandRenderError):
    """The tool's project, environment or script is missing or invalid."""


class EnvScriptRunner(LocalRunner):
    """Run ``entrypoint`` inside the pixi or uv environment at ``source_reference``."""

    @staticmethod
    def _project(tool: Tool) -> tuple[Path, str, Path]:
        """The project folder, the manager (pixi or uv) and its lock file."""
        if not tool.source_reference:
            raise EnvScriptError("An env-script tool needs source_reference: the project folder.")
        project = Path(tool.source_reference).expanduser()
        if not project.is_absolute():
            # Relative to the repository, like tools/examples/python-env-script.
            project = REPO_DIR / project
        project = project.resolve()
        if not project.is_dir():
            raise EnvScriptError(f"The project folder {project} does not exist.")
        if (project / "pixi.toml").is_file():
            manager, lock = "pixi", project / "pixi.lock"
        elif (project / "pyproject.toml").is_file():
            manager, lock = "uv", project / "uv.lock"
        else:
            raise EnvScriptError(f"{project} has no pixi.toml or a pyproject.toml.")
        if not lock.is_file():
            raise EnvScriptError(
                f"{project} has no {lock.name}: the environment needs a lock file "
                f"({'pixi lock' if manager == 'pixi' else 'uv lock'})."
            )
        return project, manager, lock

    @classmethod
    def _script(cls, tool: Tool, project: Path) -> Path:
        if not tool.entrypoint:
            raise EnvScriptError("An env-script tool needs entrypoint: the script to run.")
        script = (project / tool.entrypoint).resolve()
        if project not in script.parents:
            raise EnvScriptError(f"The script {tool.entrypoint} must be inside the project.")
        if not script.is_file():
            raise EnvScriptError(f"The script {tool.entrypoint} is not in {project}.")
        return script

    @classmethod
    def environment(cls, tool: Tool) -> dict[str, Any]:
        """What the job runs in: the manager, environment and lock file's hash."""
        project, manager, lock = cls._project(tool)
        return {
            "manager": manager,
            "environment": (tool.package_name or "default") if manager == "pixi" else None,
            "project": str(project),
            "lock_file": lock.name,
            "lock_sha256": hashlib.sha256(lock.read_bytes()).hexdigest(),
        }

    def environment_info(self, tool: Tool) -> dict[str, Any] | None:
        return self.environment(tool)

    @staticmethod
    def _options(inputs: dict[str, Any]) -> list[str]:
        """Inputs as command-line options: --name value (a list repeats it)."""
        args: list[str] = []
        for name, value in inputs.items():
            option = f"--{name}"
            if value is None or value is False:
                continue
            if value is True:
                args.append(option)
            elif isinstance(value, list):
                for item in value:
                    args += [option, str(item)]
            else:
                args += [option, str(value)]
        return args

    def render_command(
        self, tool: Tool, job_input: JobInput | None, workdir: Path | None = None
    ) -> list[str]:
        project, manager, _ = self._project(tool)
        script = self._script(tool, project)
        if manager == "pixi":
            env = tool.package_name or "default"
            prefix = [
                "pixi",
                "run",
                "--manifest-path",
                str(project / "pixi.toml"),
                "--frozen",
                "-e",
                env,
            ]
        else:
            prefix = ["uv", "run", "--project", str(project), "--frozen"]
        inputs = dict(job_input.input_json) if job_input and job_input.input_json else {}
        if tool.default_command_template:
            args = render_command_template(
                tool.default_command_template, inputs, workdir or Path(".")
            )
        else:
            args = self._options(inputs)
        return [*prefix, "python", str(script), *args]
