"""Tests for the execution subsystem — services, runners, schedulers, command rendering."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.job import JobEvent
from app.models.tool import Tool
from app.runners.command import CommandRenderError, render_command_template
from app.schemas.tool import ToolCreate, ToolUpdate
from app.services import artifact_service, job_service, log_service, tool_service

# ── Helpers ─────────────────────────────────────────────────────────────────


def _make_tool(db: Session, slug: str, **kwargs) -> Tool:
    """Create a tool via the service for use in tests."""
    defaults = {
        "slug": slug,
        "name": slug.replace("-", " ").title(),
        "runtime_type": "python",
        "install_mode": "pypi",
    }
    defaults.update(kwargs)
    data = ToolCreate(**defaults)
    return tool_service.create_tool(db, data)


def _get_db_session():
    """Get a test DB session from the conftest override."""
    from tests.conftest import _SessionLocal

    return _SessionLocal()


# ── Command Rendering ───────────────────────────────────────────────────────


class TestCommandRendering:
    def test_basic_substitution(self) -> None:
        cmd = render_command_template(
            "echo ${greeting} ${name}",
            {"greeting": "hello", "name": "world"},
            Path("/work"),
        )
        assert cmd == ["echo", "hello", "world"]

    def test_workdir_substitution(self) -> None:
        cmd = render_command_template(
            "python run.py --output ${workdir}/result.txt",
            {},
            Path("/my/workdir"),
        )
        assert cmd == ["python", "run.py", "--output", "/my/workdir/result.txt"]

    def test_complex_template(self) -> None:
        cmd = render_command_template(
            (
                "python -m mytool --input ${input_file}"
                " --output ${workdir}/result.csv --threads ${threads}"
            ),
            {"input_file": "/data/input.fasta", "threads": "4"},
            Path("/jobs/123"),
        )
        assert cmd == [
            "python",
            "-m",
            "mytool",
            "--input",
            "/data/input.fasta",
            "--output",
            "/jobs/123/result.csv",
            "--threads",
            "4",
        ]

    def test_unresolved_variable_raises(self) -> None:
        with pytest.raises(CommandRenderError, match="Unresolved"):
            render_command_template(
                "echo ${missing_var}",
                {},
                Path("/work"),
            )

    def test_safe_substitute_partial(self) -> None:
        # If one var is resolved but another isn't, should still raise
        with pytest.raises(CommandRenderError, match="unknown"):
            render_command_template(
                "echo ${known} ${unknown}",
                {"known": "ok"},
                Path("/work"),
            )

    def test_empty_inputs(self) -> None:
        cmd = render_command_template(
            "echo ${workdir}",
            {},
            Path("/w"),
        )
        assert cmd == ["echo", "/w"]

    # An input's value is one argument, whatever it holds: it cannot add
    # options or split (the template is split first, then filled in).
    @pytest.mark.parametrize(
        "value",
        ["two words", "x --overwrite /etc/passwd", "a'b", 'say "hi"', "$(rm -rf ~)", "${workdir}",
         "", "  padded  ", "line\nbreak"],
    )  # fmt: skip
    def test_a_value_is_one_argument(self, value) -> None:
        cmd = render_command_template("tool --text ${text} --n 1", {"text": value}, Path("/w"))
        assert cmd == ["tool", "--text", value, "--n", "1"]

    def test_a_value_inside_a_word_stays_in_it(self) -> None:
        cmd = render_command_template(
            "tool --out=${workdir}/${name}.csv", {"name": "my run"}, Path("/w")
        )
        assert cmd == ["tool", "--out=/w/my run.csv"]

    def test_quoting_in_the_template_still_works(self) -> None:
        cmd = render_command_template("tool --label 'a fixed label' ${x}", {"x": "1"}, Path("/w"))
        assert cmd == ["tool", "--label", "a fixed label", "1"]

    def test_numbers_and_flags_are_text(self) -> None:
        cmd = render_command_template("tool ${n} ${f}", {"n": 3, "f": True}, Path("/w"))
        assert cmd == ["tool", "3", "True"]

    def test_unresolved_names_come_from_the_template_not_values(self) -> None:
        with pytest.raises(CommandRenderError, match="missing"):
            render_command_template("tool ${a} ${missing}", {"a": "${b}"}, Path("/w"))
        # A value that looks like a placeholder is just text.
        assert render_command_template("tool ${a}", {"a": "${b}"}, Path("/w")) == [
            "tool",
            "${b}",
        ]


# ── Tool Service ────────────────────────────────────────────────────────────


class TestToolService:
    def test_create_tool(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            tool = _make_tool(db, "svc-tool-1")
            assert tool.slug == "svc-tool-1"
            assert tool.is_active is True
        finally:
            db.close()

    def test_create_duplicate_slug_raises(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            _make_tool(db, "svc-dupe")
            from app.core.errors import ConflictError

            with pytest.raises(ConflictError):
                _make_tool(db, "svc-dupe")
        finally:
            db.close()

    def test_get_tool_by_slug(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            _make_tool(db, "svc-get-tool")
            tool = tool_service.get_tool_by_slug(db, "svc-get-tool")
            assert tool is not None
            assert tool.slug == "svc-get-tool"
        finally:
            db.close()

    def test_get_tool_by_slug_missing(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            result = tool_service.get_tool_by_slug(db, "nonexistent-slug")
            assert result is None
        finally:
            db.close()

    def test_list_tools(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            tools = tool_service.list_tools(db, active_only=False)
            assert isinstance(tools, list)
        finally:
            db.close()

    def test_update_tool(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            _make_tool(db, "svc-update-tool")
            updated = tool_service.update_tool(
                db, "svc-update-tool", ToolUpdate(name="Updated Name")
            )
            assert updated.name == "Updated Name"
        finally:
            db.close()

    def test_update_nonexistent_raises(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            from app.core.errors import NotFoundError

            with pytest.raises(NotFoundError):
                tool_service.update_tool(db, "ghost", ToolUpdate(name="X"))
        finally:
            db.close()

    def test_create_tool_version(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            tool = _make_tool(db, "svc-versioned-tool")
            version = tool_service.create_tool_version(db, tool.id, {"version_label": "1.0.0"})
            assert version.version_label == "1.0.0"
            assert version.tool_id == tool.id
        finally:
            db.close()


# ── Job Service ─────────────────────────────────────────────────────────────


class TestJobService:
    def test_submit_job(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            _make_tool(db, "js-submit-tool")
            job = job_service.submit_job(db, "js-submit-tool", input_json={"x": 1})
            assert job.status == "pending"
            assert len(job.public_id) == 8
            assert job.tool_id is not None
        finally:
            db.close()

    def test_submit_job_unknown_tool(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            from app.core.errors import NotFoundError

            with pytest.raises(NotFoundError):
                job_service.submit_job(db, "nope-tool")
        finally:
            db.close()

    def test_submit_job_inactive_tool(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            tool = _make_tool(db, "js-inactive-tool")
            tool.is_active = False
            db.commit()
            from app.core.errors import DomainValidationError

            with pytest.raises(DomainValidationError):
                job_service.submit_job(db, "js-inactive-tool")
        finally:
            db.close()

    def test_cancel_job(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            _make_tool(db, "js-cancel-tool")
            job = job_service.submit_job(db, "js-cancel-tool")
            cancelled = job_service.cancel_job(db, job.public_id)
            assert cancelled.status == "cancelled"
            assert cancelled.cancelled_at is not None
        finally:
            db.close()

    def test_cancel_terminal_job_raises(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            _make_tool(db, "js-cancel-term-tool")
            job = job_service.submit_job(db, "js-cancel-term-tool")
            job_service.cancel_job(db, job.public_id)
            from app.core.errors import ConflictError

            with pytest.raises(ConflictError):
                job_service.cancel_job(db, job.public_id)
        finally:
            db.close()

    def test_retry_job(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            _make_tool(db, "js-retry-tool")
            job = job_service.submit_job(db, "js-retry-tool", input_json={"seq": "ACGT"})
            job_service.cancel_job(db, job.public_id)
            new_job = job_service.retry_job(db, job.public_id)
            assert new_job.id != job.id
            assert new_job.status == "pending"
            assert new_job.submit_source == "retry"
        finally:
            db.close()

    def test_retry_non_terminal_raises(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            _make_tool(db, "js-retry-pend-tool")
            job = job_service.submit_job(db, "js-retry-pend-tool")
            from app.core.errors import ConflictError

            with pytest.raises(ConflictError):
                job_service.retry_job(db, job.public_id)
        finally:
            db.close()

    def test_get_job_detail(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            _make_tool(db, "js-detail-tool")
            job = job_service.submit_job(db, "js-detail-tool")
            detail = job_service.get_job_detail(db, job.public_id)
            assert detail is not None
            assert detail.id == job.id
        finally:
            db.close()

    def test_get_job_detail_missing(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            assert job_service.get_job_detail(db, "nope1234") is None
        finally:
            db.close()

    def test_transition_status_valid(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            _make_tool(db, "js-trans-tool")
            job = job_service.submit_job(db, "js-trans-tool")

            # pending -> queued
            job = job_service.transition_status(db, job.id, "queued")
            assert job.status == "queued"
            assert job.queued_at is not None

            # queued -> running
            job = job_service.transition_status(db, job.id, "running")
            assert job.status == "running"
            assert job.started_at is not None

            # running -> succeeded
            job = job_service.transition_status(db, job.id, "succeeded", exit_code=0)
            assert job.status == "succeeded"
            assert job.finished_at is not None
            assert job.exit_code == 0
        finally:
            db.close()

    def test_transition_status_invalid(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            _make_tool(db, "js-bad-trans-tool")
            job = job_service.submit_job(db, "js-bad-trans-tool")
            from app.core.errors import DomainValidationError

            # pending -> succeeded is not valid
            with pytest.raises(DomainValidationError):
                job_service.transition_status(db, job.id, "succeeded")
        finally:
            db.close()

    def test_transition_to_failed(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            _make_tool(db, "js-fail-trans-tool")
            job = job_service.submit_job(db, "js-fail-trans-tool")
            job_service.transition_status(db, job.id, "queued")
            job_service.transition_status(db, job.id, "running")
            job = job_service.transition_status(
                db, job.id, "failed", exit_code=1, failure_reason="segfault"
            )
            assert job.status == "failed"
            assert job.exit_code == 1
            assert job.failure_reason == "segfault"
        finally:
            db.close()

    def test_transition_to_timed_out(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            _make_tool(db, "js-timeout-trans-tool")
            job = job_service.submit_job(db, "js-timeout-trans-tool")
            job_service.transition_status(db, job.id, "queued")
            job_service.transition_status(db, job.id, "running")
            job = job_service.transition_status(db, job.id, "timed_out")
            assert job.status == "timed_out"
        finally:
            db.close()

    def test_transition_creates_events(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            _make_tool(db, "js-event-trans-tool")
            job = job_service.submit_job(db, "js-event-trans-tool")
            job_service.transition_status(db, job.id, "queued")
            events = db.query(JobEvent).filter(JobEvent.job_id == job.id).all()
            # Should have: submitted + queued events
            assert len(events) >= 2
        finally:
            db.close()


# ── Log Service ─────────────────────────────────────────────────────────────


class TestLogService:
    def test_append_and_get_logs(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            _make_tool(db, "log-svc-tool")
            job = job_service.submit_job(db, "log-svc-tool")

            log_service.append_log(db, job.id, "stdout", "line 1\n")
            log_service.append_log(db, job.id, "stdout", "line 2\n")
            log_service.append_log(db, job.id, "stderr", "error 1\n")

            all_logs = log_service.get_logs(db, job.id)
            assert len(all_logs) == 3

            stdout_logs = log_service.get_logs(db, job.id, stream_type="stdout")
            assert len(stdout_logs) == 2

            stderr_logs = log_service.get_logs(db, job.id, stream_type="stderr")
            assert len(stderr_logs) == 1
        finally:
            db.close()

    def test_after_chunk_filtering(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            _make_tool(db, "log-chunk-tool")
            job = job_service.submit_job(db, "log-chunk-tool")

            log_service.append_log(db, job.id, "stdout", "chunk 0\n")
            log_service.append_log(db, job.id, "stdout", "chunk 1\n")
            log_service.append_log(db, job.id, "stdout", "chunk 2\n")

            logs = log_service.get_logs(db, job.id, after_chunk=0)
            assert len(logs) >= 2
            for log in logs:
                assert log.chunk_index > 0
        finally:
            db.close()

    def test_auto_increment_chunk_index(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            _make_tool(db, "log-autoinc-tool")
            job = job_service.submit_job(db, "log-autoinc-tool")

            l1 = log_service.append_log(db, job.id, "stdout", "a")
            l2 = log_service.append_log(db, job.id, "stdout", "b")
            assert l2.chunk_index > l1.chunk_index
        finally:
            db.close()


# ── Artifact Service ────────────────────────────────────────────────────────


class TestArtifactService:
    def test_register_and_get_artifact(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            _make_tool(db, "art-svc-tool")
            job = job_service.submit_job(db, "art-svc-tool")

            # Create a test file
            test_dir = Path("storage_data/test_artifacts")
            test_dir.mkdir(parents=True, exist_ok=True)
            test_file = test_dir / "result.txt"
            test_file.write_text("test output content")

            artifact = artifact_service.register_artifact(
                db=db,
                job_id=job.id,
                file_path=test_file,
                category="output",
                logical_name="result.txt",
                is_primary=True,
            )

            assert artifact.job_id == job.id
            assert artifact.category == "output"
            assert artifact.is_primary is True
            assert artifact.size_bytes > 0
            assert artifact.sha256 is not None
            assert artifact.mime_type == "text/plain"

            # Retrieve it
            fetched = artifact_service.get_artifact(db, artifact.id)
            assert fetched is not None
            assert fetched.id == artifact.id

            # List by job
            artifacts = artifact_service.list_job_artifacts(db, job.id)
            assert len(artifacts) >= 1

            # It is in the configured storage
            from app.storage import get_storage

            assert get_storage().exists(artifact.storage_key)
        finally:
            db.close()

    def test_register_missing_file_raises(self, client: TestClient) -> None:
        db = _get_db_session()
        try:
            _make_tool(db, "art-missing-tool")
            job = job_service.submit_job(db, "art-missing-tool")
            from app.core.errors import StorageError

            with pytest.raises(StorageError):
                artifact_service.register_artifact(
                    db=db,
                    job_id=job.id,
                    file_path="/nonexistent/file.txt",
                    category="output",
                    logical_name="x",
                )
        finally:
            db.close()


# ── Scheduler ───────────────────────────────────────────────────────────────


class TestLocalScheduler:
    def test_heartbeat(self, client: TestClient) -> None:
        from app.schedulers.local_scheduler import LocalScheduler

        scheduler = LocalScheduler(db_url="sqlite://", max_workers=2)
        hb = scheduler.heartbeat()
        assert hb["scheduler"] == "local"
        assert hb["max_workers"] == 2
        assert hb["active_jobs"] == 0
        scheduler.shutdown(wait=False)


# ── API Route Integration ───────────────────────────────────────────────────


class TestJobRoutesIntegration:
    """Verify the updated routes work end-to-end with services."""

    def test_submit_via_service(self, client: TestClient) -> None:
        client.post(
            "/tools",
            json={
                "slug": "exec-route-tool",
                "name": "Exec Route Tool",
                "runtime_type": "python",
                "install_mode": "pypi",
            },
        )
        r = client.post(
            "/jobs",
            json={
                "tool_slug": "exec-route-tool",
                "input_json": {"param": "value"},
            },
        )
        assert r.status_code == 201
        job = r.json()
        assert job["status"] == "pending"
        assert len(job["public_id"]) == 8

    def test_cancel_via_service(self, client: TestClient) -> None:
        client.post(
            "/tools",
            json={
                "slug": "exec-cancel-route-tool",
                "name": "Exec Cancel Route",
                "runtime_type": "python",
                "install_mode": "pypi",
            },
        )
        r = client.post("/jobs", json={"tool_slug": "exec-cancel-route-tool"})
        pid = r.json()["public_id"]

        r2 = client.post(f"/jobs/{pid}/cancel", json={"reason": "test cancel"})
        assert r2.status_code == 200

        # Check it's actually cancelled
        r3 = client.get(f"/jobs/{pid}")
        assert r3.json()["status"] == "cancelled"

    def test_retry_via_service(self, client: TestClient) -> None:
        client.post(
            "/tools",
            json={
                "slug": "exec-retry-route-tool",
                "name": "Exec Retry Route",
                "runtime_type": "python",
                "install_mode": "pypi",
            },
        )
        r = client.post("/jobs", json={"tool_slug": "exec-retry-route-tool"})
        pid = r.json()["public_id"]

        # Cancel first
        client.post(f"/jobs/{pid}/cancel")
        # Now retry
        r2 = client.post(f"/jobs/{pid}/retry")
        assert r2.status_code == 201
        new_job = r2.json()
        assert new_job["public_id"] != pid
        assert new_job["status"] == "pending"

    def test_logs_with_filters(self, client: TestClient) -> None:
        client.post(
            "/tools",
            json={
                "slug": "exec-log-route-tool",
                "name": "Log Route",
                "runtime_type": "python",
                "install_mode": "pypi",
            },
        )
        r = client.post("/jobs", json={"tool_slug": "exec-log-route-tool"})
        pid = r.json()["public_id"]

        # Get logs with stream filter
        r2 = client.get(f"/jobs/{pid}/logs?stream=stdout")
        assert r2.status_code == 200

        # Get logs with after_chunk filter
        r3 = client.get(f"/jobs/{pid}/logs?after_chunk=0")
        assert r3.status_code == 200


class TestToolRoutesIntegration:
    """Verify the updated tool routes work end-to-end with services."""

    def test_update_tool_route(self, client: TestClient) -> None:
        client.post(
            "/tools",
            json={
                "slug": "exec-update-route-tool",
                "name": "Before Update",
                "runtime_type": "python",
                "install_mode": "pypi",
            },
        )
        r = client.patch("/tools/exec-update-route-tool", json={"name": "After Update"})
        assert r.status_code == 200
        assert r.json()["name"] == "After Update"

    def test_update_nonexistent_tool_404(self, client: TestClient) -> None:
        r = client.patch("/tools/no-such-tool", json={"name": "X"})
        assert r.status_code == 404
