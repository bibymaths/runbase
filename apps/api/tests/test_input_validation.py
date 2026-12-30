"""Job inputs are checked against the tool's input schema (#48)."""

from __future__ import annotations

from itertools import count

import pytest

SCHEMA = {
    "type": "object",
    "properties": {
        "values": {"type": "string"},
        "repeats": {"type": "integer", "minimum": 1},
    },
    "required": ["values"],
    "additionalProperties": False,
}
_n = count()


@pytest.fixture
def tool(client) -> str:
    slug = f"schema-tool-{next(_n)}"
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
    assert r.status_code == 201, r.text
    return slug


def _submit(client, slug, inputs):
    return client.post("/jobs", json={"tool_slug": slug, "input_json": inputs})


def test_valid_inputs_are_accepted(client, tool):
    assert _submit(client, tool, {"values": "1,2", "repeats": 3}).status_code == 201


@pytest.mark.parametrize(
    ("inputs", "path", "words"),
    [
        ({}, "", "'values' is a required property"),
        ({"values": 12}, "values", "is not of type 'string'"),
        ({"values": "1", "repeats": 0}, "repeats", "less than the minimum of 1"),
        ({"values": "1", "colour": "red"}, "", "Additional properties are not allowed"),
    ],
)
def test_invalid_inputs_are_422_with_each_error(client, tool, inputs, path, words):
    r = _submit(client, tool, inputs)
    assert r.status_code == 422
    body = r.json()
    assert body["code"] == "validation_error"
    assert any(e["path"] == path and words in e["message"] for e in body["errors"]), body


def test_no_inputs_are_checked_as_an_empty_object(client, tool):
    r = client.post("/jobs", json={"tool_slug": tool})
    assert r.status_code == 422


def test_a_tool_without_a_schema_accepts_any_inputs(client):
    slug = f"free-tool-{next(_n)}"
    client.post(
        "/tools", json={"slug": slug, "name": "F", "runtime_type": "python", "install_mode": "pypi"}
    )
    assert _submit(client, slug, {"anything": [1, 2]}).status_code == 201


def test_an_invalid_schema_is_refused_when_registering(client):
    r = client.post(
        "/tools",
        json={
            "slug": f"bad-schema-{next(_n)}",
            "name": "B",
            "runtime_type": "python",
            "install_mode": "pypi",
            "input_schema_json": {"type": "no-such-type"},
        },
    )
    assert r.status_code == 422
    assert "input_schema_json" in r.text


def test_an_invalid_schema_is_refused_when_updating(client, tool):
    r = client.patch(f"/tools/{tool}", json={"input_schema_json": {"required": "values"}})
    assert r.status_code == 422


def test_a_retry_is_checked_against_the_current_schema(client, tool):
    from app.models.job import Job
    from tests.conftest import _SessionLocal

    job = _submit(client, tool, {"values": "1"}).json()
    db = _SessionLocal()
    db.query(Job).filter(Job.public_id == job["public_id"]).update({"status": "failed"})
    db.commit()
    db.close()
    stricter = {**SCHEMA, "required": ["values", "repeats"]}
    assert client.patch(f"/tools/{tool}", json={"input_schema_json": stricter}).status_code == 200
    r = client.post(f"/jobs/{job['public_id']}/retry")
    assert r.status_code == 422
    assert "'repeats' is a required property" in r.text
