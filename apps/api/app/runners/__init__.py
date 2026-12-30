"""Runner abstractions — local, batch, and SLURM execution backends."""

from app.runners.base import BaseRunner
from app.runners.local_runner import LocalRunner
from app.runners.registry import get_runner, list_runners, register_runner, runner_for

__all__ = [
    "BaseRunner",
    "LocalRunner",
    "get_runner",
    "list_runners",
    "register_runner",
    "runner_for",
]
