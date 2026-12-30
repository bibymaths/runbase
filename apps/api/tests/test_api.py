"""Basic API endpoint tests for Runbase."""

from __future__ import annotations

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
        from tests.conftest import TEST_ADMIN, TEST_PASSWORD

        r = client.post("/auth/login", json={"email": TEST_ADMIN, "password": TEST_PASSWORD})
        assert r.status_code == 200
        assert "access_token" in r.json()
        bad = client.post("/auth/login", json={"email": "a@b.com", "password": "x"})
        assert bad.status_code == 401

    def test_logout(self, client: TestClient) -> None:
        r = client.post("/auth/logout")
        assert r.status_code == 200

    def test_me(self, client: TestClient) -> None:
        r = client.get("/auth/me")
        assert r.status_code == 200
        assert r.json()["email"] == "admin@example.org"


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

    def test_create_tool_with_dot_slug(self, client: TestClient) -> None:
        """Slugs with dots (e.g. version-suffixed tools like blastn-2.14) must be accepted."""
        r = client.post(
            "/tools",
            json={
                "slug": "blastn-2.14",
                "name": "BLAST+ Nucleotide",
                "runtime_type": "cpp",
                "install_mode": "binary",
            },
        )
        assert r.status_code == 201
        assert r.json()["slug"] == "blastn-2.14"

    def test_create_tool_version(self, client: TestClient) -> None:
        # Ensure tool exists
        client.post(
            "/tools",
            json={
                "slug": "versioned-tool",
                "name": "Versioned Tool",
                "runtime_type": "cpp",
                "install_mode": "binary",
            },
        )
        r = client.post(
            "/tools/versioned-tool/versions",
            json={
                "version_label": "1.2.3",
                "compatibility_notes": "Initial release",
            },
        )
        assert r.status_code == 201
        data = r.json()
        assert data["version_label"] == "1.2.3"

        # Verify it appears in the list
        r2 = client.get("/tools/versioned-tool/versions")
        assert r2.status_code == 200
        assert len(r2.json()) >= 1

    def test_create_version_unknown_tool(self, client: TestClient) -> None:
        r = client.post("/tools/ghost-tool/versions", json={"version_label": "1.0"})
        assert r.status_code == 404

    def test_delete_tool(self, client: TestClient) -> None:
        client.post(
            "/tools",
            json={
                "slug": "deletable-tool",
                "name": "Deletable",
                "runtime_type": "python",
                "install_mode": "pypi",
            },
        )
        r = client.delete("/tools/deletable-tool")
        assert r.status_code == 200
        assert r.json()["ok"] is True

        # Tool should now be inactive and excluded from active_only list
        r2 = client.get("/tools?active_only=true")
        slugs = [t["slug"] for t in r2.json()["items"]]
        assert "deletable-tool" not in slugs

        # But visible with active_only=false
        r3 = client.get("/tools?active_only=false")
        slugs3 = [t["slug"] for t in r3.json()["items"]]
        assert "deletable-tool" in slugs3

    def test_delete_nonexistent_tool(self, client: TestClient) -> None:
        r = client.delete("/tools/ghost-tool-xyz")
        assert r.status_code == 404

    def test_list_tools_active_only_filter(self, client: TestClient) -> None:
        """active_only=true must exclude inactive tools."""
        client.post(
            "/tools",
            json={
                "slug": "active-filter-tool",
                "name": "Active Filter Tool",
                "runtime_type": "python",
                "install_mode": "pypi",
            },
        )
        client.delete("/tools/active-filter-tool")

        r_active = client.get("/tools?active_only=true")
        r_all = client.get("/tools?active_only=false")
        active_slugs = [t["slug"] for t in r_active.json()["items"]]
        all_slugs = [t["slug"] for t in r_all.json()["items"]]
        assert "active-filter-tool" not in active_slugs
        assert "active-filter-tool" in all_slugs


class TestJobs:
    def test_list_jobs_empty(self, client: TestClient) -> None:
        r = client.get("/jobs")
        assert r.status_code == 200
        assert "items" in r.json()

    def test_submit_job(self, client: TestClient) -> None:
        # Ensure tool exists
        client.post(
            "/tools",
            json={
                "slug": "job-tool",
                "name": "Job Tool",
                "runtime_type": "python",
                "install_mode": "pypi",
            },
        )
        r = client.post(
            "/jobs",
            json={
                "tool_slug": "job-tool",
                "input_json": {"sequences": ["ACGT"]},
            },
        )
        assert r.status_code == 201
        job = r.json()
        assert job["status"] == "pending"
        assert len(job["public_id"]) == 8

        # Get detail
        r2 = client.get(f"/jobs/{job['public_id']}")
        assert r2.status_code == 200

    def test_submit_job_bad_tool(self, client: TestClient) -> None:
        r = client.post("/jobs", json={"tool_slug": "nope"})
        assert r.status_code == 404

    def test_cancel_job(self, client: TestClient) -> None:
        client.post(
            "/tools",
            json={
                "slug": "cancel-tool",
                "name": "Cancel Tool",
                "runtime_type": "python",
                "install_mode": "pypi",
            },
        )
        r = client.post("/jobs", json={"tool_slug": "cancel-tool"})
        pid = r.json()["public_id"]

        r2 = client.post(f"/jobs/{pid}/cancel")
        assert r2.status_code == 200

        # Cannot cancel again
        r3 = client.post(f"/jobs/{pid}/cancel")
        assert r3.status_code == 409

    def test_job_inputs(self, client: TestClient) -> None:
        client.post(
            "/tools",
            json={
                "slug": "inp-tool",
                "name": "Inp Tool",
                "runtime_type": "python",
                "install_mode": "pypi",
            },
        )
        r = client.post(
            "/jobs",
            json={
                "tool_slug": "inp-tool",
                "input_json": {"x": 1},
            },
        )
        pid = r.json()["public_id"]
        r2 = client.get(f"/jobs/{pid}/inputs")
        assert r2.status_code == 200
        assert len(r2.json()) == 1

    def test_job_results_empty(self, client: TestClient) -> None:
        client.post(
            "/tools",
            json={
                "slug": "res-tool",
                "name": "Res Tool",
                "runtime_type": "python",
                "install_mode": "pypi",
            },
        )
        r = client.post("/jobs", json={"tool_slug": "res-tool"})
        pid = r.json()["public_id"]
        r2 = client.get(f"/jobs/{pid}/results")
        assert r2.status_code == 200

    def test_job_artifacts_empty(self, client: TestClient) -> None:
        client.post(
            "/tools",
            json={
                "slug": "art-tool",
                "name": "Art Tool",
                "runtime_type": "python",
                "install_mode": "pypi",
            },
        )
        r = client.post("/jobs", json={"tool_slug": "art-tool"})
        pid = r.json()["public_id"]
        r2 = client.get(f"/jobs/{pid}/artifacts")
        assert r2.status_code == 200
        assert r2.json() == []

    def test_job_logs_empty(self, client: TestClient) -> None:
        client.post(
            "/tools",
            json={
                "slug": "log-tool",
                "name": "Log Tool",
                "runtime_type": "python",
                "install_mode": "pypi",
            },
        )
        r = client.post("/jobs", json={"tool_slug": "log-tool"})
        pid = r.json()["public_id"]
        r2 = client.get(f"/jobs/{pid}/logs")
        assert r2.status_code == 200

    def test_job_events(self, client: TestClient) -> None:
        client.post(
            "/tools",
            json={
                "slug": "evt-tool",
                "name": "Evt Tool",
                "runtime_type": "python",
                "install_mode": "pypi",
            },
        )
        r = client.post("/jobs", json={"tool_slug": "evt-tool"})
        pid = r.json()["public_id"]
        r2 = client.get(f"/jobs/{pid}/events")
        assert r2.status_code == 200
        # Should have the initial "job.submitted" event
        assert len(r2.json()) >= 1

    def test_list_jobs_status_filter(self, client: TestClient) -> None:
        r = client.get("/jobs?status=pending")
        assert r.status_code == 200
        data = r.json()
        assert "items" in data
        for item in data["items"]:
            assert item["status"] == "pending"

    def test_list_jobs_invalid_status_rejected(self, client: TestClient) -> None:
        r = client.get("/jobs?status=invalid_status")
        assert r.status_code == 422

    def test_list_jobs_invalid_sort_rejected(self, client: TestClient) -> None:
        r = client.get("/jobs?sort=nonexistent_column")
        assert r.status_code == 422

    def test_list_jobs_sort_order(self, client: TestClient) -> None:
        r_asc = client.get("/jobs?sort=created_at&order=asc")
        r_desc = client.get("/jobs?sort=created_at&order=desc")
        assert r_asc.status_code == 200
        assert r_desc.status_code == 200

    def test_job_logs_stream_endpoint_exists(self, client: TestClient) -> None:
        """Verify the SSE stream endpoint is reachable (immediate termination for terminal jobs)."""
        client.post(
            "/tools",
            json={
                "slug": "stream-tool",
                "name": "Stream Tool",
                "runtime_type": "python",
                "install_mode": "pypi",
            },
        )
        r = client.post("/jobs", json={"tool_slug": "stream-tool"})
        pid = r.json()["public_id"]
        # Cancel so the stream terminates quickly
        client.post(f"/jobs/{pid}/cancel")
        # SSE stream should complete for a terminal job
        r2 = client.get(f"/jobs/{pid}/logs/stream")
        assert r2.status_code == 200

    def test_job_not_found(self, client: TestClient) -> None:
        r = client.get("/jobs/nonexistent")
        assert r.status_code == 404

    def test_retry_job(self, client: TestClient) -> None:
        client.post(
            "/tools",
            json={
                "slug": "retry-tool",
                "name": "Retry Tool",
                "runtime_type": "python",
                "install_mode": "pypi",
            },
        )
        r = client.post("/jobs", json={"tool_slug": "retry-tool"})
        pid = r.json()["public_id"]
        client.post(f"/jobs/{pid}/cancel")
        r2 = client.post(f"/jobs/{pid}/retry")
        assert r2.status_code == 201
        assert r2.json()["submit_source"] == "retry"


class TestArtifacts:
    def _create_job(self, client: TestClient, slug: str) -> str:
        client.post(
            "/tools",
            json={
                "slug": slug,
                "name": slug,
                "runtime_type": "python",
                "install_mode": "pypi",
            },
        )
        r = client.post("/jobs", json={"tool_slug": slug})
        return r.json()["public_id"]

    def test_artifact_not_found(self, client: TestClient) -> None:
        r = client.get("/artifacts/nonexistent-id")
        assert r.status_code == 404

    def test_artifact_download_not_found(self, client: TestClient) -> None:
        r = client.get("/artifacts/nonexistent-id/download")
        assert r.status_code == 404

    def test_artifact_delete_not_found(self, client: TestClient) -> None:
        r = client.delete("/artifacts/nonexistent-id")
        assert r.status_code == 404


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

    def test_stats(self, client: TestClient) -> None:
        r = client.get("/admin/stats")
        assert r.status_code == 200
        data = r.json()
        assert "total" in data
        assert "by_status" in data

    def test_requeue_failed(self, client: TestClient) -> None:
        r = client.post("/admin/requeue-failed")
        assert r.status_code == 200
        assert r.json()["ok"] is True

    def test_settings_lifecycle(self, client: TestClient) -> None:
        # Upsert
        r = client.put(
            "/admin/settings/test.key",
            json={"value_json": {"workers": 2}},
        )
        assert r.status_code == 200
        assert r.json()["key"] == "test.key"

        # Get
        r2 = client.get("/admin/settings/test.key")
        assert r2.status_code == 200
        assert r2.json()["value_json"]["workers"] == 2

        # List
        r3 = client.get("/admin/settings")
        assert r3.status_code == 200
        assert isinstance(r3.json(), list)
        assert any(s["key"] == "test.key" for s in r3.json())

        # Delete
        r4 = client.delete("/admin/settings/test.key")
        assert r4.status_code == 200

        # Confirm gone
        r5 = client.get("/admin/settings/test.key")
        assert r5.status_code == 404

    def test_settings_not_found(self, client: TestClient) -> None:
        r = client.get("/admin/settings/no.such.key")
        assert r.status_code == 404


class TestPreferences:
    def test_get_preferences_empty(self, client: TestClient) -> None:
        client.delete("/preferences")
        r = client.get("/preferences")
        assert r.status_code == 200
        body = r.json()
        # The schema's defaults, not None, when nothing is saved (#19).
        assert body["theme"] == "system"
        assert body["accent_color"] == "turquoise"
        assert body["particles_enabled"] is True
        assert body["id"] is None

    def test_defaults_come_back_after_reset(self, client: TestClient) -> None:
        client.put("/preferences", json={"accent_color": "violet"})
        assert client.get("/preferences").json()["accent_color"] == "violet"
        client.delete("/preferences")
        assert client.get("/preferences").json()["accent_color"] == "turquoise"

    def test_put_null_keeps_the_saved_value(self, client: TestClient) -> None:
        client.put("/preferences", json={"accent_color": "violet"})
        r = client.put("/preferences", json={"accent_color": None, "theme": "dark"})
        assert r.status_code == 200
        assert r.json()["accent_color"] == "violet"
        assert r.json()["theme"] == "dark"

    def test_put_preferences(self, client: TestClient) -> None:
        r = client.put("/preferences", json={"theme": "dark"})
        assert r.status_code == 200
        assert r.json()["theme"] == "dark"

    def test_reset_preferences(self, client: TestClient) -> None:
        client.put("/preferences", json={"theme": "light"})
        r = client.delete("/preferences")
        assert r.status_code == 200
        assert r.json()["ok"] is True
