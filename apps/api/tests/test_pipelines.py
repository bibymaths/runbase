"""Pipelines: jobs that start when the jobs they depend on succeed (#57)."""

from __future__ import annotations

import sys
from itertools import count

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import create_engine_for
from app.models.base import Base
from app.models.job import Job, JobEvent
from app.schemas.tool import ToolCreate
from app.services import job_service, tool_service

_n = count()
PY = sys.executable


# ── Through the worker, on a SQLite file ────────────────────────────────────


@pytest.fixture
def worker(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path}/pipe.db"
    monkeypatch.setattr(settings, "database_url", url)
    monkeypatch.setattr(settings, "artifact_storage_root", str(tmp_path / "storage"))
    from app import storage

    storage.get_storage.cache_clear()
    engine = create_engine_for(url)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        tool_service.create_tool(
            db,
            ToolCreate(
                slug="make",
                name="Make",
                runtime_type="python",
                install_mode="pypi",
                default_command_template=f"{PY} -c \"open('data.txt', 'w').write('${{text}}')\"",
                artifact_rules_json={"patterns": ["*.txt"]},
            ),
        )
        tool_service.create_tool(
            db,
            ToolCreate(
                slug="upper",
                name="Upper",
                runtime_type="python",
                install_mode="pypi",
                default_command_template=(
                    f'{PY} -c "import pathlib; '
                    "t = pathlib.Path('${workdir}/inputs/${source}/data.txt').read_text(); "
                    "open('upper.txt', 'w').write(t.upper())\""
                ),
                artifact_rules_json={"patterns": ["upper.txt"]},
            ),
        )
        tool_service.create_tool(
            db,
            ToolCreate(
                slug="fail",
                name="Fail",
                runtime_type="python",
                install_mode="pypi",
                default_command_template=f'{PY} -c "import sys; sys.exit(1)"',
            ),
        )
    yield engine
    engine.dispose()
    storage.get_storage.cache_clear()


def _run(engine):
    from app.workers import run_batch

    return run_batch(batch_size=10, max_workers=1)


def _status(engine, job_id):
    with Session(engine) as db:
        job = db.get(Job, job_id)
        return job.status, job.failure_reason


def test_a_job_waits_for_its_dependency_and_gets_its_outputs(worker, tmp_path):
    with Session(worker) as db:
        first = job_service.submit_job(db, "make", input_json={"text": "hello"})
        second = job_service.submit_job(
            db, "upper", input_json={"source": first.public_id}, depends_on=[first.public_id]
        )
        first_id, second_id = first.id, second.id
    assert _run(worker) == 1  # only the first one is runnable
    assert _status(worker, first_id)[0] == "succeeded"
    assert _status(worker, second_id)[0] == "pending"
    assert _run(worker) == 1
    assert _status(worker, second_id) == ("succeeded", None)
    out = tmp_path / "storage" / "workdirs" / second_id
    assert (out / "inputs" / first.public_id / "data.txt").read_text() == "hello"
    assert (out / "upper.txt").read_text() == "HELLO"


def test_a_failed_dependency_cancels_the_jobs_after_it(worker):
    with Session(worker) as db:
        bad = job_service.submit_job(db, "fail")
        after = job_service.submit_job(
            db, "make", input_json={"text": "x"}, depends_on=[bad.public_id]
        )
        later = job_service.submit_job(
            db, "make", input_json={"text": "y"}, depends_on=[after.public_id]
        )
        ids = bad.id, after.id, later.id
    _run(worker)
    _run(worker)
    assert _status(worker, ids[0])[0] == "failed"
    status, reason = _status(worker, ids[1])
    assert status == "cancelled" and bad.public_id in reason
    assert _status(worker, ids[2])[0] == "cancelled"


def test_blocked_jobs_do_not_take_the_free_slots(worker):
    with Session(worker) as db:
        root = job_service.submit_job(db, "make", input_json={"text": "r"})
        for _ in range(5):
            job_service.submit_job(
                db, "make", input_json={"text": "b"}, depends_on=[root.public_id]
            )
        free = job_service.submit_job(db, "make", input_json={"text": "f"})
        root_id, free_id = root.id, free.id
    from app.workers import run_batch

    assert run_batch(batch_size=2, max_workers=1) == 2
    assert _status(worker, root_id)[0] == "succeeded"
    assert _status(worker, free_id)[0] == "succeeded"


# ── The API ─────────────────────────────────────────────────────────────────


@pytest.fixture
def tool(client) -> str:
    slug = f"pipe-tool-{next(_n)}"
    client.post(
        "/tools",
        json={
            "slug": slug,
            "name": "P",
            "runtime_type": "python",
            "install_mode": "pypi",
            "input_schema_json": {"type": "object", "properties": {"n": {"type": "integer"}}},
        },
    )
    return slug


def test_a_pipeline_makes_its_jobs_with_their_dependencies(client, tool):
    r = client.post(
        "/pipelines",
        json={
            "steps": [
                {"name": "report", "tool_slug": tool, "after": ["prepare", "summarise"]},
                {"name": "prepare", "tool_slug": tool, "input_json": {"n": 1}},
                {"name": "summarise", "tool_slug": tool, "after": ["prepare"]},
            ]
        },
    )
    assert r.status_code == 201, r.text
    jobs = r.json()["jobs"]
    assert set(jobs) == {"prepare", "summarise", "report"}
    deps = client.get(f"/jobs/{jobs['report']}/dependencies").json()
    assert {(d["alias"], d["job"]["public_id"]) for d in deps["depends_on"]} == {
        ("prepare", jobs["prepare"]),
        ("summarise", jobs["summarise"]),
    }
    needed = client.get(f"/jobs/{jobs['prepare']}/dependencies").json()["needed_by"]
    assert {d["public_id"] for d in needed} == {jobs["summarise"], jobs["report"]}


@pytest.mark.parametrize(
    ("steps", "words"),
    [
        ([{"name": "a", "after": ["b"]}, {"name": "b", "after": ["a"]}], "cycle"),
        ([{"name": "a", "after": ["a"]}], "cycle"),
        ([{"name": "a", "after": ["nope"]}], "nope"),
        ([{"name": "a"}, {"name": "a"}], "twice"),
        ([{"name": "a", "input_json": {"n": "x"}}], "steps.a.n"),
    ],
)
def test_bad_pipelines_are_refused_and_make_no_job(client, tool, steps, words):
    before = client.get("/jobs").json()["meta"]["total"]
    r = client.post("/pipelines", json={"steps": [{"tool_slug": tool, **s} for s in steps]})
    assert r.status_code == 422
    assert words in r.text
    assert client.get("/jobs").json()["meta"]["total"] == before


def test_depends_on_through_post_jobs(client, tool):
    first = client.post("/jobs", json={"tool_slug": tool}).json()
    r = client.post("/jobs", json={"tool_slug": tool, "depends_on": [first["public_id"]]})
    assert r.status_code == 201
    deps = client.get(f"/jobs/{r.json()['public_id']}/dependencies").json()["depends_on"]
    assert [d["job"]["public_id"] for d in deps] == [first["public_id"]]
    assert (
        client.post("/jobs", json={"tool_slug": tool, "depends_on": ["nope0000"]}).status_code
        == 404
    )


def test_a_user_cannot_depend_on_another_users_job(client, tool):
    from app import auth
    from tests.conftest import _SessionLocal
    from tests.test_auth import PASSWORD

    theirs = client.post("/jobs", json={"tool_slug": tool}).json()["public_id"]  # the admin's
    email = f"piper{next(_n)}@example.org"
    db = _SessionLocal()
    auth.create_user(db, email, PASSWORD, "user")
    db.commit()
    db.close()
    anon = TestClient(client.app)
    token = anon.post("/auth/login", json={"username": email, "password": PASSWORD}).json()
    r = anon.post(
        "/jobs",
        json={"tool_slug": tool, "depends_on": [theirs]},
        headers={"Authorization": f"Bearer {token['access_token']}"},
    )
    assert r.status_code == 403


def test_the_cancel_reason_is_an_event(worker):
    with Session(worker) as db:
        bad = job_service.submit_job(db, "fail")
        after = job_service.submit_job(
            db, "make", input_json={"text": "x"}, depends_on=[bad.public_id]
        )
        after_id = after.id
    _run(worker)
    _run(worker)
    with Session(worker) as db:
        events = db.query(JobEvent).filter_by(job_id=after_id, event_type="job.cancelled").all()
        assert events
