"""Parameter sweeps: one tool over a grid of inputs (#56)."""

from __future__ import annotations

from itertools import count

import pytest

from app.core.config import settings
from app.models.job import Job
from tests.conftest import _SessionLocal

_n = count()
SCHEMA = {
    "type": "object",
    "properties": {
        "values": {"type": "string"},
        "seed": {"type": "integer"},
        "label": {"type": "string"},
    },
    "required": ["values"],
}


@pytest.fixture
def tool(client) -> str:
    slug = f"sweep-tool-{next(_n)}"
    r = client.post(
        "/tools",
        json={
            "slug": slug,
            "name": "S",
            "runtime_type": "python",
            "install_mode": "pypi",
            "input_schema_json": SCHEMA,
        },
    )
    assert r.status_code == 201
    return slug


def _jobs(sweep_id: str) -> list[dict]:
    """The sweep's jobs: id, public_id and inputs."""
    from app.models.sweep import Sweep

    db = _SessionLocal()
    try:
        sweep = db.query(Sweep).filter(Sweep.public_id == sweep_id).one()
        jobs = db.query(Job).filter(Job.sweep_id == sweep.id).all()
        return [
            {"id": j.id, "public_id": j.public_id, "inputs": j.inputs[0].input_json} for j in jobs
        ]
    finally:
        db.close()


def test_a_grid_makes_one_job_per_combination(client, tool):
    r = client.post(
        "/sweeps",
        json={
            "tool_slug": tool,
            "name": "grid",
            "inputs": {"label": "fixed"},
            "grid": {"values": ["1,2", "3,4"], "seed": [1, 2, 3]},
        },
    )
    assert r.status_code == 201, r.text
    sweep = r.json()
    assert sweep["total"] == 6 and sweep["counts"] == {"pending": 6}
    inputs = sorted((j["inputs"]["values"], j["inputs"]["seed"]) for j in _jobs(sweep["public_id"]))
    assert inputs == [("1,2", 1), ("1,2", 2), ("1,2", 3), ("3,4", 1), ("3,4", 2), ("3,4", 3)]
    assert {j["inputs"]["label"] for j in _jobs(sweep["public_id"])} == {"fixed"}


def test_input_sets_make_one_job_each(client, tool):
    r = client.post(
        "/sweeps",
        json={"tool_slug": tool, "input_sets": [{"values": "1"}, {"values": "2", "seed": 7}]},
    )
    assert r.status_code == 201
    assert r.json()["total"] == 2


def test_every_input_set_is_checked_and_nothing_is_made_if_one_fails(client, tool):
    before = client.get("/sweeps").json()["meta"]["total"]
    r = client.post(
        "/sweeps", json={"tool_slug": tool, "input_sets": [{"values": "1"}, {"values": 2}]}
    )
    assert r.status_code == 422
    assert any(e["path"] == "input_sets.1.values" for e in r.json()["errors"])
    assert client.get("/sweeps").json()["meta"]["total"] == before


@pytest.mark.parametrize(
    "body",
    [
        {},  # neither grid nor input_sets
        {"grid": {"values": ["1"]}, "input_sets": [{"values": "1"}]},  # both
        {"grid": {"values": []}},  # an empty axis
    ],
)
def test_a_sweep_needs_exactly_one_kind_of_inputs(client, tool, body):
    assert client.post("/sweeps", json={"tool_slug": tool, **body}).status_code == 422


def test_the_size_is_limited(client, tool, monkeypatch):
    monkeypatch.setattr(settings, "max_sweep_size", 5)
    r = client.post(
        "/sweeps", json={"tool_slug": tool, "grid": {"values": ["a", "b", "c"], "seed": [1, 2]}}
    )
    assert r.status_code == 422 and "MAX_SWEEP_SIZE" in r.text


def test_progress_cancel_and_retry(client, tool):
    sweep = client.post(
        "/sweeps", json={"tool_slug": tool, "grid": {"values": ["1", "2", "3"]}}
    ).json()
    sid = sweep["public_id"]
    jobs = _jobs(sid)
    db = _SessionLocal()
    db.query(Job).filter(Job.id == jobs[0]["id"]).update({"status": "succeeded"})
    db.query(Job).filter(Job.id == jobs[1]["id"]).update({"status": "failed"})
    db.commit()
    db.close()

    detail = client.get(f"/sweeps/{sid}").json()
    assert detail["counts"] == {"succeeded": 1, "failed": 1, "pending": 1}
    assert len(detail["jobs"]) == 3

    r = client.post(f"/sweeps/{sid}/cancel")
    assert r.status_code == 200 and r.json()["cancelled"] == 1
    assert client.get(f"/sweeps/{sid}").json()["counts"] == {
        "succeeded": 1,
        "failed": 1,
        "cancelled": 1,
    }

    r = client.post(f"/sweeps/{sid}/retry")
    assert r.status_code == 200 and r.json()["retried"] == 2
    detail = client.get(f"/sweeps/{sid}").json()
    assert detail["total"] == 5 and detail["counts"]["pending"] == 2


def test_jobs_carry_their_sweep(client, tool):
    sweep = client.post("/sweeps", json={"tool_slug": tool, "grid": {"values": ["x"]}}).json()
    (job,) = _jobs(sweep["public_id"])
    r = client.get(f"/jobs/{job['public_id']}").json()
    assert r["sweep_id"] == sweep["id"]
