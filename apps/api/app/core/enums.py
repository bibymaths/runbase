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
    python = "python"
    cpp = "cpp"


class InstallMode(StrEnum):
    submodule = "submodule"
    pypi = "pypi"
    binary = "binary"
    # A script run inside a pixi or uv project's environment (EnvScriptRunner).
    env_script = "env-script"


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
