"""Central domain enums shared across models, schemas, and services."""

from enum import StrEnum


class JobStatus(StrEnum):
    pending = "pending"
    queued = "queued"
    running = "running"
    succeeded = "succeeded"
    failed = "failed"
    cancelled = "cancelled"
    timed_out = "timed_out"


class RuntimeType(StrEnum):
    """The languages with runners of their own. runtime_type itself is a free
    lower-case label (rust, go, java, r, julia, ...): see ToolCreate."""

    python = "python"
    cpp = "cpp"


class InstallMode(StrEnum):
    submodule = "submodule"
    pypi = "pypi"
    binary = "binary"
    # A script run inside a pixi or uv project's environment (EnvScriptRunner).
    env_script = "env-script"
    # A program in any language: a path, or a name on PATH (ExecutableRunner).
    executable = "executable"
    # A Rust crate built with cargo, then its binary run (CargoRunner).
    cargo = "cargo"
    # A jar (JVM languages), or one built with Maven or Gradle (JarRunner).
    jar = "jar"
    # An R script with the packages an renv lock file pins (RScriptRunner).
    r_script = "r-script"
    # A Julia script in a project its Manifest.toml pins (JuliaRunner).
    julia_project = "julia-project"
    # A tool in an Apptainer, Docker or Podman image (ContainerRunner).
    container = "container"


class EventLevel(StrEnum):
    debug = "debug"
    info = "info"
    warn = "warn"
    error = "error"


class StreamType(StrEnum):
    stdout = "stdout"
    stderr = "stderr"
    system = "system"


class StorageBackend(StrEnum):
    local = "local"
    s3 = "s3"


class UserRole(StrEnum):
    admin = "admin"
    user = "user"
    viewer = "viewer"


class Theme(StrEnum):
    light = "light"
    dark = "dark"
    system = "system"
