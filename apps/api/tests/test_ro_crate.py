"""Provenance export: a job as an RO-Crate (#58)."""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from datetime import UTC, datetime, timedelta
from itertools import count

import pytest

from app.models.job import Job, JobEvent
from app.services import artifact_service, log_service
from tests.conftest import TEST_ADMIN, _SessionLocal

_n = count()
LOCK = {
    "manager": "uv",
    "environment": None,
    "project": "tools/x",
    "lock_file": "uv.lock",
    "lock_sha256": "ab" * 32,
}


@pytest.fixture
def finished_job(client, tmp_path):
    """A succeeded job with inputs, an output, a log and an environment record."""
    slug = f"crate-{next(_n)}"
    client.post(
        "/tools",
        json={
            "slug": slug,
            "name": "Crate tool",
            "runtime_type": "python",
            "install_mode": "pypi",
            "version": "1.4.2",
        },
    )
    job = client.post(
        "/jobs", json={"tool_slug": slug, "input_json": {"values": "1,2", "repeats": 3}}
    ).json()
    db = _SessionLocal()
    row = db.query(Job).filter(Job.public_id == job["public_id"]).one()
    start = datetime.now(UTC) - timedelta(seconds=40)
    row.status, row.exit_code = "succeeded", 0
    row.started_at, row.finished_at = start, start + timedelta(seconds=38)
    db.add(JobEvent(job_id=row.id, level="info", event_type="env.resolved", payload_json=LOCK))
    db.commit()
    out = tmp_path / "summary.json"
    out.write_text('{"mean": 1.5}')
    artifact_service.register_artifact(db, row.id, out, "output", "summary.json")
    log_service.append_log(db, row.id, "stdout", "n=2 mean=1.5\n")
    db.close()
    return job["public_id"], slug, hashlib.sha256(out.read_bytes()).hexdigest()


def _crate(client, public_id):
    r = client.get(f"/jobs/{public_id}/ro-crate")
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/zip"
    assert f"{public_id}-ro-crate.zip" in r.headers["content-disposition"]
    zf = zipfile.ZipFile(io.BytesIO(r.content))
    meta = json.loads(zf.read("ro-crate-metadata.json"))
    return zf, meta, {e["@id"]: e for e in meta["@graph"]}


def test_the_crate_holds_metadata_outputs_and_logs(client, finished_job):
    public_id, _, _ = finished_job
    zf, _, _ = _crate(client, public_id)
    assert set(zf.namelist()) == {
        "ro-crate-metadata.json",
        "outputs/summary.json",
        "logs/stdout.txt",
    }
    assert zf.read("outputs/summary.json") == b'{"mean": 1.5}'


def test_the_metadata_describes_the_run(client, finished_job):
    public_id, slug, digest = finished_job
    _, meta, graph = _crate(client, public_id)
    assert meta["@context"] == "https://w3id.org/ro/crate/1.1/context"
    descriptor = graph["ro-crate-metadata.json"]
    assert descriptor["about"] == {"@id": "./"}
    root = graph["./"]
    assert root["@type"] == "Dataset"
    assert root["conformsTo"] == [{"@id": "https://w3id.org/ro/wfrun/process/0.5"}]
    assert graph["https://w3id.org/ro/wfrun/process/0.5"]["@type"] == "CreativeWork"
    assert graph[root["license"]["@id"]]["name"] == "No licence set"
    (action_ref,) = root["mentions"]
    action = graph[action_ref["@id"]]
    assert action["@type"] == "CreateAction"
    assert action["actionStatus"] == "http://schema.org/CompletedActionStatus"
    assert action["startTime"] < action["endTime"]
    tool = graph[action["instrument"]["@id"]]
    assert tool["@type"] == "SoftwareApplication"
    assert tool["name"] == "Crate tool" and tool["softwareVersion"] == "1.4.2"
    env = graph[tool["softwareRequirements"]["@id"]]
    assert env["identifier"] == f"sha256:{LOCK['lock_sha256']}" and "uv.lock" in env["name"]
    inputs = {graph[o["@id"]]["name"]: graph[o["@id"]]["value"] for o in action["object"]}
    assert inputs == {"values": "1,2", "repeats": 3}
    (result,) = action["result"]
    out = graph[result["@id"]]
    assert out["@id"] == "outputs/summary.json" and out["@type"] == "File"
    assert out["identifier"] == f"sha256:{digest}" and out["contentSize"] == 13
    agent = graph[action["agent"]["@id"]]
    assert agent["@type"] == "Person" and agent["email"] == TEST_ADMIN
    assert {"@id": "outputs/summary.json"} in root["hasPart"]


def test_a_failed_job_says_so(client, finished_job):
    public_id, _, _ = finished_job
    db = _SessionLocal()
    db.query(Job).filter(Job.public_id == public_id).update(
        {"status": "failed", "exit_code": 2, "failure_reason": "Process exited with code 2."}
    )
    db.commit()
    db.close()
    _, _, graph = _crate(client, public_id)
    action = next(e for e in graph.values() if e.get("@type") == "CreateAction")
    assert action["actionStatus"] == "http://schema.org/FailedActionStatus"
    assert action["error"] == "Process exited with code 2."


def test_an_unfinished_job_has_no_crate_yet(client):
    slug = f"crate-wip-{next(_n)}"
    client.post(
        "/tools", json={"slug": slug, "name": "W", "runtime_type": "python", "install_mode": "pypi"}
    )
    job = client.post("/jobs", json={"tool_slug": slug}).json()
    assert client.get(f"/jobs/{job['public_id']}/ro-crate").status_code == 409


def test_the_licence_comes_from_the_setting(client, finished_job, monkeypatch):
    from app.core.config import settings

    url = "https://creativecommons.org/licenses/by/4.0/"
    monkeypatch.setattr(settings, "ro_crate_license", url)
    _, _, graph = _crate(client, finished_job[0])
    assert graph["./"]["license"] == {"@id": url}
