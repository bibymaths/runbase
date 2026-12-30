"""GET /jobs/{id}/logs/stream: live output for the web app (#51)."""

from __future__ import annotations

import json
import threading
import time
from itertools import count

from fastapi.testclient import TestClient

from app.main import app
from app.models.job import Job
from app.services import job_service, log_service
from tests.conftest import _SessionLocal

_n = count()


def _job(client, status: str) -> tuple[str, str]:
    slug = f"stream-{next(_n)}"
    client.post(
        "/tools", json={"slug": slug, "name": "S", "runtime_type": "python", "install_mode": "pypi"}
    )
    public_id = client.post("/jobs", json={"tool_slug": slug}).json()["public_id"]
    db = _SessionLocal()
    job = db.query(Job).filter(Job.public_id == public_id).one()
    job.status = status
    db.commit()
    job_id = job.id
    db.close()
    return public_id, job_id


def _log(job_id: str, stream: str, text: str) -> None:
    db = _SessionLocal()
    log_service.append_log(db, job_id, stream, text)
    db.close()


def _events(body: str) -> list[tuple[str, dict]]:
    """(event name, data) for each SSE event; unnamed events are "message"."""
    out = []
    for block in body.strip().split("\n\n"):
        name, data = "message", ""
        for line in block.splitlines():
            if line.startswith("event: "):
                name = line[len("event: ") :]
            elif line.startswith("data: "):
                data += line[len("data: ") :]
        out.append((name, json.loads(data) if data else {}))
    return out


def test_the_stream_needs_a_login(client):
    public_id, _ = _job(client, "succeeded")
    assert TestClient(app).get(f"/jobs/{public_id}/logs/stream").status_code == 401


def test_a_finished_job_streams_its_chunks_in_order_then_done(client):
    public_id, job_id = _job(client, "succeeded")
    for text in ("one\n", "two\n", "three\n"):
        _log(job_id, "stdout", text)
    _log(job_id, "stderr", "warning\n")
    with client.stream("GET", f"/jobs/{public_id}/logs/stream") as r:
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("text/event-stream")
        events = _events(r.read().decode())
    data = [d for name, d in events if name == "message"]
    stdout = [d["content"] for d in data if d["stream_type"] == "stdout"]
    assert stdout == ["one\n", "two\n", "three\n"]
    assert [d["content"] for d in data if d["stream_type"] == "stderr"] == ["warning\n"]
    assert events[-1][0] == "done"


def test_a_running_job_streams_new_output_until_it_ends(client):
    public_id, job_id = _job(client, "running")
    _log(job_id, "stdout", "before\n")

    def later():
        time.sleep(1.5)
        _log(job_id, "stdout", "during\n")
        db = _SessionLocal()
        job_service.transition_status(db, job_id, "succeeded", exit_code=0)
        db.close()

    threading.Thread(target=later).start()
    started = time.monotonic()
    with client.stream("GET", f"/jobs/{public_id}/logs/stream") as r:
        events = _events(r.read().decode())
    assert time.monotonic() - started < 15
    contents = [d.get("content") for name, d in events if name == "message"]
    assert contents == ["before\n", "during\n"]
    assert events[-1] == ("done", {"status": "succeeded"})


def test_the_stream_can_resume_after_a_chunk(client):
    public_id, job_id = _job(client, "failed")
    for text in ("a", "b", "c"):
        _log(job_id, "stdout", text)
    with client.stream("GET", f"/jobs/{public_id}/logs/stream?stream=stdout&after_chunk=0") as r:
        events = _events(r.read().decode())
    assert [d["content"] for name, d in events if name == "message"] == ["b", "c"]
