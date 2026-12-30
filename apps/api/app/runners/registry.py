"""Runner registry — maps (runtime_type, install_mode) to runner classes.

Usage::

    from app.runners.registry import get_runner

    runner = get_runner("python", "submodule")
    runner.execute(job_id, db_url)
"""

from __future__ import annotations

from app.runners.base import BaseRunner
from app.runners.cargo import CargoRunner
from app.runners.container import ContainerRunner
from app.runners.cpp_binary import CppBinaryRunner
from app.runners.cpp_submodule import CppSubmoduleRunner
from app.runners.env_script import EnvScriptRunner
from app.runners.executable import ExecutableRunner
from app.runners.jar import JarRunner
from app.runners.julia import JuliaRunner
from app.runners.local_runner import LocalRunner
from app.runners.python_pypi import PythonPypiRunner
from app.runners.python_submodule import PythonSubmoduleRunner
from app.runners.r_script import RScriptRunner

# Canonical mapping of (runtime_type, install_mode) → runner class.
_REGISTRY: dict[tuple[str, str], type[BaseRunner]] = {
    ("python", "submodule"): PythonSubmoduleRunner,
    ("python", "pypi"): PythonPypiRunner,
    ("cpp", "submodule"): CppSubmoduleRunner,
    ("cpp", "binary"): CppBinaryRunner,
    ("python", "env-script"): EnvScriptRunner,
}


class UnknownRunnerError(Exception):
    """Raised when no runner is registered for the given combination."""


def get_runner(runtime_type: str, install_mode: str) -> BaseRunner:
    """Return an instantiated runner for the given *runtime_type* and *install_mode*.

    Parameters
    ----------
    runtime_type:
        The tool's runtime type (e.g. ``"python"``, ``"cpp"``).
    install_mode:
        The tool's installation mode (e.g. ``"submodule"``, ``"pypi"``, ``"binary"``).

    Returns
    -------
    BaseRunner
        A concrete runner instance ready to execute jobs.

    Raises
    ------
    UnknownRunnerError
        If the combination is not registered.
    """
    key = (runtime_type.lower(), install_mode.lower())
    cls = _REGISTRY.get(key) or _ANY_LANGUAGE.get(key[1])
    if cls is None:
        raise UnknownRunnerError(
            f"No runner registered for runtime_type={runtime_type!r}, "
            f"install_mode={install_mode!r}. "
            f"Available: {sorted(_REGISTRY.keys())}"
        )
    return cls()


# Install modes that work for any language (runtime_type is only a label).
_ANY_LANGUAGE: dict[str, type[BaseRunner]] = {
    "executable": ExecutableRunner,
    "cargo": CargoRunner,
    "jar": JarRunner,
    "r-script": RScriptRunner,
    "julia-project": JuliaRunner,
    "container": ContainerRunner,
    # pixi environments hold R and Julia as well as Python (interpreter).
    "env-script": EnvScriptRunner,
}


def runner_for(tool) -> BaseRunner:
    """The runner the worker uses for ``tool``: the one registered for its
    (runtime_type, install_mode), else the one for its install mode in any
    language, else the plain local runner."""
    mode = (tool.install_mode or "").lower()
    key = ((tool.runtime_type or "").lower(), mode)
    cls = _REGISTRY.get(key) or _ANY_LANGUAGE.get(mode) or LocalRunner
    return cls()


def list_runners() -> list[dict[str, str]]:
    """Return a summary of all registered runners."""
    return [
        {
            "runtime_type": rt,
            "install_mode": im,
            "runner_class": cls.__name__,
        }
        for (rt, im), cls in sorted(_REGISTRY.items())
    ]


def register_runner(
    runtime_type: str,
    install_mode: str,
    runner_cls: type[BaseRunner],
) -> None:
    """Register a new runner class (useful for plugins / extensions)."""
    _REGISTRY[(runtime_type.lower(), install_mode.lower())] = runner_cls
