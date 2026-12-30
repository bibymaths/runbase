"""After-job hooks: plugins called with a finished job and its outputs (#32).

A hook is a callable that takes one :class:`HookContext`. By default it is
called after a job succeeds; a hook that also wants failed or timed-out jobs
says so with an ``events`` attribute::

    def notify(ctx):
        ...
    notify.events = ("succeeded", "failed", "timed_out")

Hooks come from two places, in this order:

* ``AFTER_JOB_HOOKS`` in .env: comma-separated ``module:function`` paths;
* Python entry points in the group ``platform.hooks``, so an installed
  package can add one without changing the template::

      [project.entry-points."platform.hooks"]
      manifest = "manifest_hook:write_manifest"

Each hook runs with a time limit (``HOOK_TIMEOUT_SECONDS``). A hook that
cannot be loaded, raises or runs out of time is recorded as an event on the
job (``hook.failed`` or ``hook.timeout``); it never changes the job's status,
and the next hook still runs. A hook that succeeds is recorded as ``hook.ok``.
The hooks of a job run once, after the job has finished (cancelled jobs call
none).
"""

from __future__ import annotations

import importlib
import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from importlib.metadata import entry_points
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.artifact import Artifact
from app.models.job import Job, JobEvent, JobInput
from app.models.tool import Tool
from app.storage import Storage, get_storage

logger = logging.getLogger(__name__)

ENTRY_POINT_GROUP = "platform.hooks"
#: The job states that call hooks; a hook's ``events`` chooses among them.
FINISHED = ("succeeded", "failed", "timed_out")
DEFAULT_EVENTS = ("succeeded",)
_RAN = "hooks.ran"

Hook = Callable[["HookContext"], Any]


@dataclass(frozen=True)
class HookContext:
    """What a hook gets: the finished job, its tool, inputs and outputs."""

    #: Why the hook is called: the job's final status (succeeded, failed, timed_out).
    event: str
    #: The job: id, public_id, status, exit_code, failure_reason, user_id,
    #: timestamps (ISO 8601), scheduler and scheduler_job_id.
    job: dict[str, Any]
    #: The tool: slug, name, version, runtime_type and install_mode.
    tool: dict[str, Any]
    inputs: dict[str, Any]
    #: The kept outputs: id, file_name, storage_key, mime_type, size_bytes, sha256.
    artifacts: list[dict[str, Any]] = field(default_factory=list)
    #: The job's working folder, while retention keeps it.
    workdir: Path | None = None
    #: The configured storage: ``storage.open(artifact["storage_key"])``.
    storage: Storage | None = None


def _import(path: str) -> Hook:
    module, _, attr = path.partition(":")
    if not module or not attr:
        raise ValueError(f"{path!r} is not module:function")
    return getattr(importlib.import_module(module), attr)


def _entry_point_hooks() -> list[tuple[str, Callable[[], Hook]]]:
    return [(f"entry point {ep.name}", ep.load) for ep in entry_points(group=ENTRY_POINT_GROUP)]


def configured_hooks() -> list[tuple[str, Callable[[], Hook]]]:
    """(name, loader) of every hook: AFTER_JOB_HOOKS, then the entry points."""
    named = [p.strip() for p in settings.after_job_hooks.split(",") if p.strip()]
    return [(p, lambda p=p: _import(p)) for p in named] + _entry_point_hooks()


def _iso(value) -> str | None:
    return value.isoformat() if value is not None else None


def context(db: Session, job: Job) -> HookContext:
    tool = db.get(Tool, job.tool_id)
    job_input = db.query(JobInput).filter(JobInput.job_id == job.id).first()
    artifacts = db.query(Artifact).filter(Artifact.job_id == job.id).all()
    workdir = Path(job.working_directory) if job.working_directory else None
    return HookContext(
        event=job.status,
        job={
            "id": job.id,
            "public_id": job.public_id,
            "status": job.status,
            "exit_code": job.exit_code,
            "failure_reason": job.failure_reason,
            "user_id": job.user_id,
            "created_at": _iso(job.created_at),
            "started_at": _iso(job.started_at),
            "finished_at": _iso(job.finished_at),
            "scheduler": job.scheduler_name,
            "scheduler_job_id": job.scheduler_job_id,
        },
        tool={
            "slug": tool.slug,
            "name": tool.name,
            "version": tool.version,
            "runtime_type": tool.runtime_type,
            "install_mode": tool.install_mode,
        }
        if tool
        else {},
        inputs=dict(job_input.input_json) if job_input and job_input.input_json else {},
        artifacts=[
            {
                "id": a.id,
                "file_name": a.file_name,
                "storage_key": a.storage_key,
                "mime_type": a.mime_type,
                "size_bytes": a.size_bytes,
                "sha256": a.sha256,
            }
            for a in artifacts
        ],
        workdir=workdir if workdir and workdir.is_dir() else None,
        storage=get_storage(),
    )


def _call(hook: Hook, ctx: HookContext, timeout: float) -> tuple[str, str | None]:
    """Run one hook in a thread: ("ok" | "failed" | "timeout", the error)."""
    outcome: dict[str, BaseException | None] = {}

    def target() -> None:
        try:
            hook(ctx)
            outcome["error"] = None
        except BaseException as exc:  # a hook must never take the worker down
            outcome["error"] = exc

    thread = threading.Thread(target=target, name="after-job-hook", daemon=True)
    thread.start()
    thread.join(timeout)
    if thread.is_alive():
        return "timeout", f"still running after {timeout:g} s"
    error = outcome.get("error")
    if error is not None:
        return "failed", f"{type(error).__name__}: {error}"
    return "ok", None


def _event(db: Session, job: Job, kind: str, message: str, level: str = "info") -> None:
    db.add(JobEvent(job_id=job.id, level=level, event_type=kind, message=message))
    db.commit()


def run_after_job(db: Session, job_id: str) -> None:
    """Call the hooks of a finished job, once. Never raises."""
    try:
        job = db.get(Job, job_id)
        if job is None:
            return
        db.refresh(job)
        if job.status not in FINISHED:
            return
        if (
            db.query(JobEvent)
            .filter(JobEvent.job_id == job.id, JobEvent.event_type == _RAN)
            .first()
        ):
            return
        hooks = configured_hooks()
        _event(db, job, _RAN, f"{len(hooks)} hook(s) configured.")
        if not hooks:
            return
        ctx = context(db, job)
        for name, load in hooks:
            try:
                hook = load()
            except Exception as exc:
                logger.exception("After-job hook %s could not be loaded.", name)
                _event(db, job, "hook.failed", f"{name} could not be loaded: {exc}", "error")
                continue
            if ctx.event not in getattr(hook, "events", DEFAULT_EVENTS):
                continue
            result, error = _call(hook, ctx, settings.hook_timeout_seconds)
            if result == "ok":
                _event(db, job, "hook.ok", f"{name} ran.")
            elif result == "timeout":
                logger.warning("After-job hook %s timed out on job %s.", name, job.public_id)
                _event(db, job, "hook.timeout", f"{name} {error}; left running.", "warn")
            else:
                logger.warning("After-job hook %s failed on job %s: %s", name, job.public_id, error)
                _event(db, job, "hook.failed", f"{name} failed: {error}", "error")
    except Exception:
        logger.exception("After-job hooks of job %s could not run.", job_id)
        db.rollback()
