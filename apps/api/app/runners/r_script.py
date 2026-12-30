"""r-script runner: an R script run with the packages an renv lock file pins.

A tool with ``install_mode="r-script"`` names

* ``source_reference``: the project folder (absolute, or relative to the
  repository), with ``renv.lock``;
* ``entrypoint``: the script, relative to the project folder.

Before the first job with a given ``renv.lock``, the worker restores its
packages with ``renv::restore()`` into a library of their own under the
tool's build folder, ``<storage>/builds/<slug>/library/<lock hash>``; later
jobs reuse it, and a changed lock file gets a new library. The project's own
folder is not written to. The job then runs ``Rscript <script> <arguments>``
with that library first on ``R_LIBS``; the arguments are the command template,
or the inputs as ``--name value``. Each job records the lock file's SHA-256
and the R version.

The worker's R needs renv (``install.packages("renv")``). R in a pixi
environment runs through ``env-script`` with ``interpreter: Rscript``.
"""

from __future__ import annotations

import hashlib
import json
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

_RESTORE = """\
if (!requireNamespace("renv", quietly = TRUE))
  stop("renv is not installed for the worker's R: install.packages('renv')", call. = FALSE)
dir.create({library}, recursive = TRUE, showWarnings = FALSE)
renv::restore(project = {project}, lockfile = {lockfile}, library = {library}, prompt = FALSE)
"""


def _r_string(value: Path | str) -> str:
    """A string literal R reads back as ``value`` (JSON's escapes are R's)."""
    return json.dumps(str(value))


class RScriptRunner(LocalRunner):
    """Restore ``renv.lock`` into a library of its own, then run the script."""

    @staticmethod
    def project(tool: Tool) -> Path:
        if not tool.source_reference:
            raise BuildError("An r-script tool needs source_reference: the project folder.")
        project = Path(tool.source_reference).expanduser()
        if not project.is_absolute():
            project = REPO_DIR / project
        project = project.resolve()
        if not project.is_dir():
            raise BuildError(f"The project folder {project} does not exist.")
        if not (project / "renv.lock").is_file():
            raise BuildError(
                f"{project} has no renv.lock: lock the project's packages with "
                "renv::snapshot(). (R in a pixi environment runs through env-script.)"
            )
        return project

    @staticmethod
    def script(tool: Tool, project: Path) -> Path:
        if not tool.entrypoint:
            raise BuildError("An r-script tool needs entrypoint: the script to run.")
        script = (project / tool.entrypoint).resolve()
        if project not in script.parents:
            raise BuildError(f"The script {tool.entrypoint} must be inside the project.")
        if not script.is_file():
            raise BuildError(f"The script {tool.entrypoint} is not in {project}.")
        return script

    @staticmethod
    def rscript() -> str:
        path = shutil.which("Rscript", path=os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"))
        if path is None:
            raise BuildError("Rscript was not found on the worker's PATH: install R.")
        return path

    @classmethod
    def library(cls, tool: Tool) -> Path:
        lock = cls.project(tool) / "renv.lock"
        digest = hashlib.sha256(lock.read_bytes()).hexdigest()[:16]
        return build_dir(tool) / "library" / digest

    def prepare_workdir(self, job: Job, tool: Tool) -> Path:
        project = self.project(tool)
        self.script(tool, project)
        rscript = self.rscript()
        library = self.library(tool)
        done = library.with_name(library.name + ".restored")
        with build_lock(library.with_name(library.name + ".lock")):
            if not done.exists():
                expression = _RESTORE.format(
                    project=_r_string(project),
                    lockfile=_r_string(project / "renv.lock"),
                    library=_r_string(library),
                )
                run_build(
                    [rscript, "-e", expression],
                    cwd=build_dir(tool),
                    log=build_dir(tool) / "restore.log",
                    label="The renv restore",
                )
                done.touch()
        return super().prepare_workdir(job, tool)

    def job_env(self, tool: Tool) -> dict[str, str]:
        return {"R_LIBS": str(self.library(tool))}

    def environment_info(self, tool: Tool) -> dict[str, Any]:
        project = self.project(tool)
        lock = project / "renv.lock"
        return {
            "manager": "renv",
            "interpreter": "Rscript",
            "project": str(project),
            "lock_file": lock.name,
            "lock_sha256": hashlib.sha256(lock.read_bytes()).hexdigest(),
            "R": version_of([self.rscript(), "--version"]),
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
        return [self.rscript(), str(script), *args]
