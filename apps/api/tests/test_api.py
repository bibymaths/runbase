"""Smoke tests for the API."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_studies_returns_list() -> None:
    response = client.get("/studies")
    assert response.status_code == 200
    body = response.json()
    assert "items" in body
    assert "meta" in body


def test_proteins_returns_list() -> None:
    response = client.get("/proteins")
    assert response.status_code == 200


def test_jobs_returns_list() -> None:
    response = client.get("/jobs")
    assert response.status_code == 200


def test_protein_not_found() -> None:
    response = client.get("/proteins/does-not-exist")
    assert response.status_code == 404


def test_job_not_found() -> None:
    response = client.get("/jobs/does-not-exist")
    assert response.status_code == 404


def test_search_endpoint() -> None:
    response = client.post("/search", json={"query": "EGFR"})
    assert response.status_code == 200
    body = response.json()
    assert "items" in body
