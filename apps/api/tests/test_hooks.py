"""After-job hooks: plugins called with a finished job's outputs (#32)."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from app import hooks, storage
from app.core.config import Settings, settings
from app.db.session import create_engine_for
from app.models.base import Base
from app.models.job import Job, JobEvent
from app.schemas.tool import ToolCreate
from app.services import job_service, tool_service

EXAMPLE = Path(__file__).resolve().parents[3] / "tools" / "examples" / "after-job-hook"
CALLS: list[hooks.HookContext] = []


# Hooks for the tests, named by "tests.test_hooks:<name>" in AFTER_JOB_HOOKS.
def record(ctx: hooks.HookContext) -> None:
    CALLS.append(ctx)


def record_failures_too(ctx: hooks.HookContext) -> None:
    CALLS.append(ctx)


record_failures_too.events = ("succeeded", "failed", "timed_out")


def explode(ctx: hooks.HookContext) -> None:
    raise RuntimeError("the registry is down")


def sleep(ctx: hooks.HookContext) -> None:
    time.sleep(5)


@pytest.fixture
def worker(tmp_path, monkeypatch):
    """A SQLite file database and storage folder for the worker, and no hooks yet."""
    url = f"sqlite:///{tmp_path}/hooks.db"
    monkeypatch.setattr(settings, "database_url", url)
    monkeypatch.setattr(settings, "artifact_storage_root", str(tmp_path / "storage"))
    monkeypatch.setattr(settings, "after_job_hooks", "")
    monkeypatch.setattr(settings, "hook_timeout_seconds", 30)
    monkeypatch.setattr(hooks, "_entry_point_hooks", lambda: [])
    storage.get_storage.cache_clear()
    CALLS.clear()
    engine = create_engine_for(url)
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()
    storage.get_storage.cache_clear()


def _run(engine, code: str, slug: str = "hooked") -> str:
    """Run one job whose command is ``python -c <code>``; returns its id."""
    from app.workers import run_batch

    with Session(engine) as db:
        tool_service.create_tool(
            db,
            ToolCreate(
                slug=slug,
                name="Hooked",
                runtime_type="python",
                install_mode="pypi",
                default_command_template=f'{sys.executable} -c "{code}"',
                artifact_rules_json={"patterns": ["*.txt"]},
            ),
        )
        job_id = job_service.submit_job(db, slug, input_json={"n": 1}).id
    run_batch(batch_size=1, max_workers=1)
    return job_id


WRITES = "open('out.txt', 'w').write('42')"
FAILS = "import sys; sys.exit(2)"


def _events(engine, job_id: str) -> list[JobEvent]:
    with Session(engine) as db:
        return (
            db.query(JobEvent)
            .filter(JobEvent.job_id == job_id, JobEvent.event_type.like("hook.%"))
            .all()
        )


# ── Settings ────────────────────────────────────────────────────────────────


def test_no_hooks_by_default():
    assert Settings(_env_file=None).after_job_hooks == ""


def test_hooks_come_from_the_setting_and_entry_points(monkeypatch):
    monkeypatch.setattr(settings, "after_job_hooks", "tests.test_hooks:record, json:dumps")

    class FakeEntryPoint:
        name = "from-a-plugin"
        value = "tests.test_hooks:explode"

        def load(self):
            return explode

    monkeypatch.setattr(
        hooks,
        "_entry_point_hooks",
        lambda: [(f"entry point {FakeEntryPoint.name}", FakeEntryPoint().load)],
    )
    names = [name for name, _ in hooks.configured_hooks()]
    assert names == ["tests.test_hooks:record", "json:dumps", "entry point from-a-plugin"]


def test_the_entry_point_group():
    assert hooks.ENTRY_POINT_GROUP == "platform.hooks"


# ── Calling them ────────────────────────────────────────────────────────────


def test_a_succeeded_job_calls_its_hooks_with_its_outputs(worker, monkeypatch):
    monkeypatch.setattr(settings, "after_job_hooks", "tests.test_hooks:record")
    job_id = _run(worker, WRITES)
    (ctx,) = CALLS
    assert ctx.event == "succeeded"
    assert ctx.job["id"] == job_id and ctx.job["status"] == "succeeded"
    assert ctx.job["exit_code"] == 0 and ctx.inputs == {"n": 1}
    assert ctx.tool["slug"] == "hooked"
    (art,) = ctx.artifacts
    assert art["file_name"] == "out.txt" and art["size_bytes"] == 2
    with ctx.storage.open(art["storage_key"]) as fh:
        assert fh.read() == b"42"
    assert ctx.workdir is not None and ctx.workdir.is_dir()
    (event,) = _events(worker, job_id)
    assert event.event_type == "hook.ok" and "tests.test_hooks:record" in event.message


def test_failed_jobs_call_only_hooks_that_ask_for_them(worker, monkeypatch):
    monkeypatch.setattr(
        settings, "after_job_hooks", "tests.test_hooks:record,tests.test_hooks:record_failures_too"
    )
    job_id = _run(worker, FAILS)
    (ctx,) = CALLS  # record() is for succeeded jobs only
    assert ctx.event == "failed" and ctx.job["exit_code"] == 2
    with Session(worker) as db:
        assert db.get(Job, job_id).status == "failed"


def test_a_failing_hook_is_logged_and_never_changes_the_job(worker, monkeypatch):
    monkeypatch.setattr(
        settings, "after_job_hooks", "tests.test_hooks:explode,tests.test_hooks:record"
    )
    job_id = _run(worker, WRITES)
    with Session(worker) as db:
        assert db.get(Job, job_id).status == "succeeded"
    events = {e.event_type: e for e in _events(worker, job_id)}
    assert events["hook.failed"].level == "error"
    assert "the registry is down" in events["hook.failed"].message
    assert len(CALLS) == 1  # the next hook still ran


def test_a_hook_that_cannot_be_loaded_is_logged(worker, monkeypatch):
    monkeypatch.setattr(settings, "after_job_hooks", "no_such_module:hook")
    job_id = _run(worker, WRITES)
    (event,) = _events(worker, job_id)
    assert event.event_type == "hook.failed" and "no_such_module" in event.message


def test_a_hook_that_hangs_times_out(worker, monkeypatch):
    monkeypatch.setattr(settings, "after_job_hooks", "tests.test_hooks:sleep")
    monkeypatch.setattr(settings, "hook_timeout_seconds", 1)
    started = time.monotonic()
    job_id = _run(worker, WRITES)
    assert time.monotonic() - started < 4.5
    (event,) = _events(worker, job_id)
    assert event.event_type == "hook.timeout"
    with Session(worker) as db:
        assert db.get(Job, job_id).status == "succeeded"


def test_cancelled_jobs_call_no_hooks(worker, monkeypatch):
    monkeypatch.setattr(settings, "after_job_hooks", "tests.test_hooks:record_failures_too")
    with Session(worker) as db:
        tool_service.create_tool(
            db, ToolCreate(slug="c", name="C", runtime_type="python", install_mode="pypi")
        )
        job = job_service.submit_job(db, "c")
        job_service.cancel_job(db, job.public_id)
        hooks.run_after_job(db, job.id)
    assert CALLS == []


# ── The worked example ──────────────────────────────────────────────────────


def test_the_example_hook_writes_a_manifest_of_the_outputs(worker, monkeypatch):
    monkeypatch.syspath_prepend(str(EXAMPLE))
    monkeypatch.setattr(settings, "after_job_hooks", "manifest_hook:write_manifest")
    job_id = _run(worker, WRITES)
    with Session(worker) as db:
        public_id = db.get(Job, job_id).public_id
    with storage.get_storage().open(f"manifests/{public_id}.json") as fh:
        manifest = json.load(fh)
    assert manifest["job"]["public_id"] == public_id
    assert manifest["job"]["status"] == "succeeded"
    assert manifest["tool"]["slug"] == "hooked"
    (out,) = manifest["outputs"]
    assert out["file_name"] == "out.txt" and len(out["sha256"]) == 64


def test_the_example_registers_its_entry_point():
    import tomllib

    project = tomllib.loads((EXAMPLE / "pyproject.toml").read_text())["project"]
    assert project["entry-points"]["platform.hooks"] == {"manifest": "manifest_hook:write_manifest"}
