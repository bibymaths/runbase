"""Basic API endpoint tests for AlgoCell."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


class TestHealth:
    def test_health(self, client: TestClient) -> None:
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

    def test_health_db(self, client: TestClient) -> None:
        r = client.get("/health/db")
        assert r.status_code == 200
        # SQLite in tests, so db check should succeed
        assert r.json()["status"] in ("ok", "degraded")


class TestAuth:
    def test_login(self, client: TestClient) -> None:
        r = client.post("/auth/login", json={"email": "a@b.com", "password": "x"})
        assert r.status_code == 200
        assert "access_token" in r.json()

    def test_logout(self, client: TestClient) -> None:
        r = client.post("/auth/logout")
        assert r.status_code == 200

    def test_me(self, client: TestClient) -> None:
        r = client.get("/auth/me")
        assert r.status_code == 200
        assert r.json()["email"] == "dev@algocell.io"


class TestTools:
    def test_list_tools_empty(self, client: TestClient) -> None:
        r = client.get("/tools")
        assert r.status_code == 200
        data = r.json()
        assert "items" in data
        assert "meta" in data

    def test_create_and_get_tool(self, client: TestClient) -> None:
        payload = {
            "slug": "test-tool",
            "name": "Test Tool",
            "runtime_type": "python",
            "install_mode": "pypi",
        }
        r = client.post("/tools", json=payload)
        assert r.status_code == 201
        tool = r.json()
        assert tool["slug"] == "test-tool"

        r2 = client.get("/tools/test-tool")
        assert r2.status_code == 200
        assert r2.json()["name"] == "Test Tool"

    def test_create_duplicate_slug(self, client: TestClient) -> None:
        payload = {
            "slug": "dupe-tool",
            "name": "Dupe",
            "runtime_type": "python",
            "install_mode": "pypi",
        }
        client.post("/tools", json=payload)
        r = client.post("/tools", json=payload)
        assert r.status_code == 409

    def test_get_tool_versions(self, client: TestClient) -> None:
        r = client.get("/tools/test-tool/versions")
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_get_nonexistent_tool(self, client: TestClient) -> None:
        r = client.get("/tools/nope")
        assert r.status_code == 404


class TestJobs:
    def test_list_jobs_empty(self, client: TestClient) -> None:
        r = client.get("/jobs")
        assert r.status_code == 200
        assert "items" in r.json()

    def test_submit_job(self, client: TestClient) -> None:
        # Ensure tool exists
        client.post("/tools", json={
            "slug": "job-tool",
            "name": "Job Tool",
            "runtime_type": "python",
            "install_mode": "pypi",
        })
        r = client.post("/jobs", json={
            "tool_slug": "job-tool",
            "input_json": {"sequences": ["ACGT"]},
        })
        assert r.status_code == 201
        job = r.json()
        assert job["status"] == "pending"
        assert len(job["public_id"]) == 12

        # Get detail
        r2 = client.get(f"/jobs/{job['public_id']}")
        assert r2.status_code == 200

    def test_submit_job_bad_tool(self, client: TestClient) -> None:
        r = client.post("/jobs", json={"tool_slug": "nope"})
        assert r.status_code == 404

    def test_cancel_job(self, client: TestClient) -> None:
        client.post("/tools", json={
            "slug": "cancel-tool",
            "name": "Cancel Tool",
            "runtime_type": "python",
            "install_mode": "pypi",
        })
        r = client.post("/jobs", json={"tool_slug": "cancel-tool"})
        pid = r.json()["public_id"]

        r2 = client.post(f"/jobs/{pid}/cancel")
        assert r2.status_code == 200

        # Cannot cancel again
        r3 = client.post(f"/jobs/{pid}/cancel")
        assert r3.status_code == 409

    def test_job_inputs(self, client: TestClient) -> None:
        client.post("/tools", json={
            "slug": "inp-tool",
            "name": "Inp Tool",
            "runtime_type": "python",
            "install_mode": "pypi",
        })
        r = client.post("/jobs", json={
            "tool_slug": "inp-tool",
            "input_json": {"x": 1},
        })
        pid = r.json()["public_id"]
        r2 = client.get(f"/jobs/{pid}/inputs")
        assert r2.status_code == 200
        assert len(r2.json()) == 1

    def test_job_results_empty(self, client: TestClient) -> None:
        client.post("/tools", json={
            "slug": "res-tool",
            "name": "Res Tool",
            "runtime_type": "python",
            "install_mode": "pypi",
        })
        r = client.post("/jobs", json={"tool_slug": "res-tool"})
        pid = r.json()["public_id"]
        r2 = client.get(f"/jobs/{pid}/results")
        assert r2.status_code == 200

    def test_job_artifacts_empty(self, client: TestClient) -> None:
        client.post("/tools", json={
            "slug": "art-tool",
            "name": "Art Tool",
            "runtime_type": "python",
            "install_mode": "pypi",
        })
        r = client.post("/jobs", json={"tool_slug": "art-tool"})
        pid = r.json()["public_id"]
        r2 = client.get(f"/jobs/{pid}/artifacts")
        assert r2.status_code == 200
        assert r2.json() == []

    def test_job_logs_empty(self, client: TestClient) -> None:
        client.post("/tools", json={
            "slug": "log-tool",
            "name": "Log Tool",
            "runtime_type": "python",
            "install_mode": "pypi",
        })
        r = client.post("/jobs", json={"tool_slug": "log-tool"})
        pid = r.json()["public_id"]
        r2 = client.get(f"/jobs/{pid}/logs")
        assert r2.status_code == 200

    def test_job_events(self, client: TestClient) -> None:
        client.post("/tools", json={
            "slug": "evt-tool",
            "name": "Evt Tool",
            "runtime_type": "python",
            "install_mode": "pypi",
        })
        r = client.post("/jobs", json={"tool_slug": "evt-tool"})
        pid = r.json()["public_id"]
        r2 = client.get(f"/jobs/{pid}/events")
        assert r2.status_code == 200
        # Should have the initial "job.submitted" event
        assert len(r2.json()) >= 1


class TestAdmin:
    def test_admin_health(self, client: TestClient) -> None:
        r = client.get("/admin/health")
        assert r.status_code == 200

    def test_queue_depth(self, client: TestClient) -> None:
        r = client.get("/admin/queue-depth")
        assert r.status_code == 200
        assert "pending" in r.json()

    def test_failed_jobs(self, client: TestClient) -> None:
        r = client.get("/admin/failed-jobs")
        assert r.status_code == 200


class TestPreferences:
    def test_get_preferences_empty(self, client: TestClient) -> None:
        r = client.get("/preferences")
        assert r.status_code == 200

    def test_put_preferences(self, client: TestClient) -> None:
        r = client.put("/preferences", json={"theme": "dark"})
        assert r.status_code == 200
        assert r.json()["theme"] == "dark"
