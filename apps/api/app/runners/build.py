"""Building a tool from source before its jobs run (cargo, Maven, Gradle).

Each tool builds into its own folder under ``<storage>/builds/``, kept between
jobs, so a build tool's own incremental build makes later jobs fast: cargo,
for example, takes well under a second when nothing changed, and its lock on
the build folder keeps two jobs from building at once.

The build runs without a shell, with the worker's PATH and the build tool's
own settings (``CARGO_HOME``, ``JAVA_HOME``, proxies, ...) but no other
variables, and with ``BUILD_TIMEOUT_SECONDS``. Its output is kept in
``build.log`` next to the build; a failed build fails the job with the last
lines.
"""

from __future__ import annotations

import contextlib
import fcntl
import os
import re
import shutil
import subprocess
from collections.abc import Iterator
from pathlib import Path

from app.core.config import settings
from app.models.tool import Tool
from app.runners.command import CommandRenderError

# What a build may see of the worker's environment.
BUILD_ENV_KEYS = {
    "PATH", "HOME", "LANG", "LC_ALL", "TMPDIR", "USER", "LOGNAME",
    "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "http_proxy", "https_proxy", "no_proxy",
    "SSL_CERT_FILE", "SSL_CERT_DIR",
    "CARGO_HOME", "RUSTUP_HOME", "RUSTUP_TOOLCHAIN", "CARGO_NET_OFFLINE",
    "JAVA_HOME", "MAVEN_OPTS", "MAVEN_ARGS", "GRADLE_USER_HOME", "GRADLE_OPTS",
    "R_LIBS", "R_LIBS_USER", "R_LIBS_SITE", "RENV_PATHS_ROOT", "RENV_PATHS_CACHE",
    "JULIA_PKG_SERVER", "JULIA_PKG_USE_CLI_GIT", "JULIA_NUM_PRECOMPILE_TASKS",
    "XDG_RUNTIME_DIR", "DOCKER_HOST", "DOCKER_CONFIG", "DOCKER_CONTEXT", "CONTAINER_HOST",
    "REGISTRY_AUTH_FILE", "APPTAINER_CACHEDIR",
}  # fmt: skip

LOG_TAIL_LINES = 20


class BuildError(CommandRenderError):
    """The tool could not be built: the job fails with this message."""


def build_dir(tool: Tool) -> Path:
    """The tool's own build folder, kept between jobs."""
    name = re.sub(r"[^A-Za-z0-9._-]", "_", tool.slug or "tool")
    path = Path(settings.artifact_storage_root) / "builds" / name
    path.mkdir(parents=True, exist_ok=True)
    return path


def build_env() -> dict[str, str]:
    env = {key: value for key, value in os.environ.items() if key in BUILD_ENV_KEYS}
    env.setdefault("PATH", "/usr/local/bin:/usr/bin:/bin")
    return env


def find(program: str, what: str) -> str:
    """The build tool's path on the worker's PATH, or a BuildError saying so."""
    path = shutil.which(program, path=os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"))
    if path is None:
        raise BuildError(f"{program} was not found on the worker's PATH: install {what}.")
    return path


def run_build(
    command: list[str], cwd: Path, log: Path, label: str, env: dict[str, str] | None = None
) -> None:
    """Run one build step; keep its output in ``log``; raise BuildError on failure.
    ``env`` adds variables (a Julia depot) to the build's environment."""
    try:
        result = subprocess.run(  # noqa: S603 - a list, no shell
            command,
            cwd=cwd,
            env={**build_env(), **(env or {})},
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=settings.build_timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise BuildError(
            f"{label} took longer than {settings.build_timeout_seconds} seconds "
            "(BUILD_TIMEOUT_SECONDS)."
        ) from None
    except OSError as exc:
        raise BuildError(f"{label} could not start: {exc}") from None
    log.write_text(result.stdout or "")
    if result.returncode != 0:
        tail = "\n".join((result.stdout or "").strip().splitlines()[-LOG_TAIL_LINES:])
        raise BuildError(f"{label} failed (exit {result.returncode}):\n{tail}")


def version_of(command: list[str]) -> str | None:
    """The first line a ``--version`` command prints, or None."""
    try:
        out = subprocess.run(  # noqa: S603
            command, env=build_env(), capture_output=True, text=True, timeout=30, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    text = (out.stdout or out.stderr or "").strip()
    return text.splitlines()[0] if text else None


def mirror(source: Path, dest: Path, keep: tuple[str, ...] = ()) -> None:
    """Make ``dest`` a copy of ``source``, keeping the build outputs named in
    ``keep`` (top-level folders) so the build tool can build incrementally.
    Files gone from ``source`` are removed from ``dest``; times are kept."""
    skip = {".git", *keep}
    dest.mkdir(parents=True, exist_ok=True)
    for item in dest.iterdir():
        if item.name in skip:
            continue
        if not (source / item.name).exists() or (source / item.name).is_dir() != item.is_dir():
            shutil.rmtree(item) if item.is_dir() and not item.is_symlink() else item.unlink()
    for item in source.iterdir():
        if item.name in skip:
            continue
        target = dest / item.name
        if item.is_dir() and not item.is_symlink():
            mirror(item, target)
        elif not target.exists() or target.stat().st_mtime_ns != item.stat().st_mtime_ns:
            shutil.copy2(item, target)


@contextlib.contextmanager
def build_lock(path: Path) -> Iterator[None]:
    """Hold an exclusive lock on ``path`` (a file), so two jobs of one tool
    do not build or restore at once; the second waits, then finds it done."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)
