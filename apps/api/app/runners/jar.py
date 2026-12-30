"""jar runner: Java and other JVM tools (Kotlin, Scala, Clojure, ...).

A tool with ``install_mode="jar"`` names in ``source_reference`` either

* a ``.jar`` file, run as it is; or
* a project folder with ``pom.xml`` (Maven) or ``build.gradle(.kts)`` (Gradle,
  through its ``gradlew`` when it has one). Before each job the worker mirrors
  the project into the tool's build folder (``app.runners.build``), so the
  source tree stays clean, and runs ``mvn -B -q package -DskipTests`` or
  ``gradle --no-daemon -q build -x test`` there. The jar is ``entrypoint``
  (relative to the project) or the one jar in ``target/`` or ``build/libs/``.

The job runs ``java <java_options> -jar <jar> <arguments>``, or ``-cp <jar>
<main class>`` when ``package_name`` names a main class. ``java`` is
``$JAVA_HOME/bin/java`` when the worker has ``JAVA_HOME``, else the one on
PATH. ``java_options`` come from the tool's ``resource_defaults_json``, by
default ``-Xmx1g``: the JVM otherwise sizes its heap from the machine's memory
and does not fit in the job's memory limit. The arguments are the tool's
command template, or the inputs as ``--name value``. Each job records the
Java version, the jar's SHA-256 and the build file's.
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
from app.runners.build import BuildError, build_dir, find, mirror, run_build, version_of
from app.runners.command import inputs_as_options, render_command_template
from app.runners.local_runner import LocalRunner

DEFAULT_JAVA_OPTIONS = ["-Xmx1g"]
BUILD_OUTPUTS = ("target", "build", ".gradle")
_NOT_RUNNABLE = ("-sources.jar", "-javadoc.jar", "-plain.jar", "-tests.jar")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class JarRunner(LocalRunner):
    """Run a jar, built first with Maven or Gradle when the tool is a project."""

    # ── Where things are ────────────────────────────────────────────────────

    @staticmethod
    def source(tool: Tool) -> Path:
        if not tool.source_reference:
            raise BuildError(
                "A jar tool needs source_reference: a .jar file, or a Maven or Gradle project."
            )
        path = Path(tool.source_reference).expanduser()
        if not path.is_absolute():
            path = REPO_DIR / path
        path = path.resolve()
        if not path.exists():
            raise BuildError(f"{path} does not exist.")
        return path

    @staticmethod
    def build_system(project: Path) -> str:
        if (project / "pom.xml").is_file():
            return "maven"
        if any((project / name).is_file() for name in ("build.gradle", "build.gradle.kts")):
            return "gradle"
        raise BuildError(
            f"{project} has no pom.xml (Maven) or build.gradle(.kts) (Gradle); "
            "or point source_reference at a .jar file."
        )

    @staticmethod
    def build_file(project: Path, system: str) -> Path:
        if system == "maven":
            return project / "pom.xml"
        return next(
            project / name
            for name in ("build.gradle.kts", "build.gradle")
            if (project / name).is_file()
        )

    @classmethod
    def workspace(cls, tool: Tool) -> Path:
        return build_dir(tool) / "src"

    @classmethod
    def jar(cls, tool: Tool) -> Path:
        """The jar the job runs (for a project, after its build)."""
        source = cls.source(tool)
        if source.is_file():
            return source
        built = cls.workspace(tool)
        if tool.entrypoint:
            jar = built / tool.entrypoint
            if not jar.is_file():
                raise BuildError(f"The build made no {tool.entrypoint}.")
            return jar
        jars = sorted(
            p
            for folder in ("target", "build/libs")
            for p in (built / folder).glob("*.jar")
            if not p.name.endswith(_NOT_RUNNABLE) and not p.name.startswith("original-")
        )
        if len(jars) != 1:
            found = ", ".join(p.name for p in jars) or "none"
            raise BuildError(
                f"Expected one jar in target/ or build/libs/ (found: {found}): set the tool's "
                "entrypoint to the jar, relative to the project."
            )
        return jars[0]

    @staticmethod
    def java() -> str:
        home = os.environ.get("JAVA_HOME")
        if home and (Path(home) / "bin" / "java").is_file():
            return str(Path(home) / "bin" / "java")
        path = shutil.which("java", path=os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"))
        if path is None:
            raise BuildError("java was not found: install a JDK, or set JAVA_HOME for the worker.")
        return path

    @staticmethod
    def java_options(tool: Tool) -> list[str]:
        options = (tool.resource_defaults_json or {}).get("java_options")
        if options is None:
            return list(DEFAULT_JAVA_OPTIONS)
        if isinstance(options, str):
            return options.split()
        return [str(o) for o in options]

    # ── The runner ──────────────────────────────────────────────────────────

    def prepare_workdir(self, job: Job, tool: Tool) -> Path:
        self.java()
        source = self.source(tool)
        if source.is_dir():
            system = self.build_system(source)
            workspace = self.workspace(tool)
            mirror(source, workspace, keep=BUILD_OUTPUTS)
            if system == "maven":
                command = [find("mvn", "Maven"), "-B", "-q", "package", "-DskipTests"]
            else:
                wrapper = workspace / "gradlew"
                program = str(wrapper) if wrapper.is_file() else find("gradle", "Gradle")
                command = [program, "--no-daemon", "-q", "build", "-x", "test"]
            run_build(command, workspace, build_dir(tool) / "build.log", f"The {system} build")
            self.jar(tool)
        return super().prepare_workdir(job, tool)

    def environment_info(self, tool: Tool) -> dict[str, Any]:
        source = self.source(tool)
        jar = self.jar(tool)
        info: dict[str, Any] = {
            "manager": "java",
            "jar": jar.name,
            "jar_sha256": _sha256(jar),
            "java": version_of([self.java(), "-version"]),
            "java_options": self.java_options(tool),
        }
        if source.is_dir():
            system = self.build_system(source)
            build_file = self.build_file(source, system)
            info.update(
                manager=system,
                project=str(source),
                build_file=build_file.name,
                build_file_sha256=_sha256(build_file),
            )
            lock = source / "gradle.lockfile"
            if lock.is_file():
                info.update(lock_file=lock.name, lock_sha256=_sha256(lock))
        return info

    def render_command(
        self, tool: Tool, job_input: JobInput | None, workdir: Path | None = None
    ) -> list[str]:
        jar = str(self.jar(tool))
        prefix = [self.java(), *self.java_options(tool)]
        prefix += ["-cp", jar, tool.package_name] if tool.package_name else ["-jar", jar]
        inputs = dict(job_input.input_json) if job_input and job_input.input_json else {}
        if tool.default_command_template:
            args = render_command_template(
                tool.default_command_template, inputs, workdir or Path(".")
            )
        else:
            args = inputs_as_options(inputs)
        return [*prefix, *args]
