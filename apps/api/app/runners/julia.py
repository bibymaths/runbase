"""julia-project runner: a Julia script in a project its Manifest.toml pins.

A tool with ``install_mode="julia-project"`` names

* ``source_reference``: the project folder (absolute, or relative to the
  repository), with ``Project.toml`` and ``Manifest.toml``;
* ``entrypoint``: the script, relative to the project folder.

Each tool has a Julia depot of its own, ``<storage>/builds/<slug>/depot``.
Before the first job with a given ``Manifest.toml`` the worker runs
``Pkg.instantiate()`` and ``Pkg.precompile()`` into it; later jobs reuse it.
The job runs ``julia --project=<project> --startup-file=no <script>
<arguments>`` with ``JULIA_DEPOT_PATH=<depot>:``: the trailing empty entry
adds Julia's bundled depots but not the user's ``~/.julia``, so a job sees
only what the manifest pins. The arguments are the command template, or the
inputs as ``--name value``. Each job records the manifest's SHA-256 and the
Julia version.

Julia from a pixi environment runs through ``env-script`` with
``interpreter: julia`` instead.
"""

from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path
from typing import Any

from app.core.config import REPO_DIR
from app.models.job import Job, JobInput
from app.models.tool import Tool
from app.runners.build import BuildError, build_dir, build_lock, run_build, version_of
from app.runners.command import inputs_as_options, render_command_template
from app.runners.local_runner import LocalRunner

_INSTANTIATE = "using Pkg; Pkg.instantiate(); Pkg.precompile()"


class JuliaRunner(LocalRunner):
    """Instantiate the project's manifest into the tool's depot, then run."""

    @staticmethod
    def project(tool: Tool) -> Path:
        if not tool.source_reference:
            raise BuildError("A julia-project tool needs source_reference: the project folder.")
        project = Path(tool.source_reference).expanduser()
        if not project.is_absolute():
            project = REPO_DIR / project
        project = project.resolve()
        if not project.is_dir():
            raise BuildError(f"The project folder {project} does not exist.")
        if not (project / "Project.toml").is_file():
            raise BuildError(f"{project} has no Project.toml.")
        if not (project / "Manifest.toml").is_file():
            raise BuildError(
                f"{project} has no Manifest.toml: commit one (Pkg.instantiate() or "
                "Pkg.resolve()) so jobs run the same package versions."
            )
        return project

    @staticmethod
    def script(tool: Tool, project: Path) -> Path:
        if not tool.entrypoint:
            raise BuildError("A julia-project tool needs entrypoint: the script to run.")
        script = (project / tool.entrypoint).resolve()
        if project not in script.parents:
            raise BuildError(f"The script {tool.entrypoint} must be inside the project.")
        if not script.is_file():
            raise BuildError(f"The script {tool.entrypoint} is not in {project}.")
        return script

    @staticmethod
    def julia() -> str:
        path = shutil.which("julia", path=os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"))
        if path is None:
            raise BuildError("julia was not found on the worker's PATH: install Julia.")
        return path

    @staticmethod
    def depot_path(tool: Tool) -> str:
        return f"{build_dir(tool) / 'depot'}:"

    @classmethod
    def manifest_sha256(cls, tool: Tool) -> str:
        return hashlib.sha256((cls.project(tool) / "Manifest.toml").read_bytes()).hexdigest()

    def prepare_workdir(self, job: Job, tool: Tool) -> Path:
        project = self.project(tool)
        self.script(tool, project)
        julia = self.julia()
        marks = build_dir(tool) / "instantiated"
        done = marks / self.manifest_sha256(tool)[:16]
        with build_lock(marks / "lock"):
            if not done.exists():
                run_build(
                    [julia, f"--project={project}", "--startup-file=no", "-e", _INSTANTIATE],
                    cwd=build_dir(tool),
                    log=build_dir(tool) / "instantiate.log",
                    label="Pkg.instantiate",
                    env={"JULIA_DEPOT_PATH": self.depot_path(tool)},
                )
                done.touch()
        return super().prepare_workdir(job, tool)

    def job_env(self, tool: Tool) -> dict[str, str]:
        return {"JULIA_DEPOT_PATH": self.depot_path(tool)}

    def environment_info(self, tool: Tool) -> dict[str, Any]:
        return {
            "manager": "julia",
            "project": str(self.project(tool)),
            "lock_file": "Manifest.toml",
            "lock_sha256": self.manifest_sha256(tool),
            "julia": version_of([self.julia(), "--version"]),
        }

    def render_command(
        self, tool: Tool, job_input: JobInput | None, workdir: Path | None = None
    ) -> list[str]:
        project = self.project(tool)
        script = self.script(tool, project)
        inputs = dict(job_input.input_json) if job_input and job_input.input_json else {}
        if tool.default_command_template:
            args = render_command_template(
                tool.default_command_template, inputs, workdir or Path(".")
            )
        else:
            args = inputs_as_options(inputs)
        return [self.julia(), f"--project={project}", "--startup-file=no", str(script), *args]
