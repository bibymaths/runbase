"""Tests for the repository layer and enhanced error model."""

from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.enums import (
    EventLevel,
    InstallMode,
    JobStatus,
    RuntimeType,
    StorageBackend,
    StreamType,
    Theme,
    UserRole,
)
from app.core.errors import (
    AlgoCellError,
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    DomainValidationError,
    NotFoundError,
    ServiceUnavailableError,
    StorageError,
)
from app.repositories import (
    JobRepository,
    SettingsRepository,
    ToolRepository,
    UserRepository,
)

# ── Enum tests ──────────────────────────────────────────────────────────────


class TestCentralEnums:
    def test_job_status_values(self) -> None:
        assert JobStatus.pending == "pending"
        assert JobStatus.succeeded == "succeeded"
        assert len(JobStatus) == 7

    def test_runtime_type_values(self) -> None:
        assert RuntimeType.python == "python"
        assert RuntimeType.cpp == "cpp"

    def test_install_mode_values(self) -> None:
        assert InstallMode.submodule == "submodule"
        assert InstallMode.pypi == "pypi"
        assert InstallMode.binary == "binary"

    def test_event_level_values(self) -> None:
        assert EventLevel.debug == "debug"
        assert EventLevel.error == "error"

    def test_stream_type_values(self) -> None:
        assert StreamType.stdout == "stdout"
        assert StreamType.stderr == "stderr"
        assert StreamType.system == "system"

    def test_storage_backend_values(self) -> None:
        assert StorageBackend.local == "local"
        assert StorageBackend.s3 == "s3"

    def test_user_role_values(self) -> None:
        assert UserRole.admin == "admin"
        assert UserRole.user == "user"
        assert UserRole.viewer == "viewer"

    def test_theme_values(self) -> None:
        assert Theme.light == "light"
        assert Theme.dark == "dark"
        assert Theme.system == "system"


# ── Error model tests ──────────────────────────────────────────────────────


class TestErrorModel:
    def test_base_error_has_code(self) -> None:
        err = AlgoCellError()
        assert err.code == "internal_error"
        assert err.status_code == 500

    def test_not_found_error_code(self) -> None:
        err = NotFoundError("Gone")
        assert err.code == "not_found"
        assert err.status_code == 404
        assert err.detail == "Gone"

    def test_conflict_error_code(self) -> None:
        err = ConflictError()
        assert err.code == "conflict"
        assert err.status_code == 409

    def test_domain_validation_error_code(self) -> None:
        err = DomainValidationError()
        assert err.code == "validation_error"
        assert err.status_code == 422

    def test_storage_error_code(self) -> None:
        err = StorageError()
        assert err.code == "storage_error"

    def test_service_unavailable_error_code(self) -> None:
        err = ServiceUnavailableError()
        assert err.code == "service_unavailable"
        assert err.status_code == 503

    def test_authentication_error_code(self) -> None:
        err = AuthenticationError()
        assert err.code == "authentication_error"
        assert err.status_code == 401

    def test_authorization_error_code(self) -> None:
        err = AuthorizationError()
        assert err.code == "authorization_error"
        assert err.status_code == 403

    def test_error_response_format(self, client: TestClient) -> None:
        """Error responses should include both 'code' and 'detail' fields."""
        # Create a tool, then try to create a duplicate to trigger ConflictError
        payload = {
            "slug": "err-format-tool",
            "name": "Error Format",
            "runtime_type": "python",
            "install_mode": "pypi",
        }
        client.post("/tools", json=payload)
        r = client.post("/tools", json=payload)
        assert r.status_code == 409
        body = r.json()
        assert "code" in body
        assert "detail" in body
        assert body["code"] == "conflict"


# ── Repository tests ───────────────────────────────────────────────────────


def _get_db_session():
    from tests.conftest import _SessionLocal

    return _SessionLocal()


class TestToolRepository:
    def test_create_and_get_by_slug(self) -> None:
        db = _get_db_session()
        try:
            repo = ToolRepository(db)
            tool = repo.create(
                slug="repo-test-tool",
                name="Repo Test Tool",
                runtime_type="python",
                install_mode="pypi",
            )
            db.commit()
            assert tool.slug == "repo-test-tool"
            assert tool.id is not None

            found = repo.get_by_slug("repo-test-tool")
            assert found is not None
            assert found.id == tool.id
        finally:
            db.close()

    def test_get_by_id(self) -> None:
        db = _get_db_session()
        try:
            repo = ToolRepository(db)
            tool = repo.create(
                slug="repo-id-tool",
                name="Repo ID Tool",
                runtime_type="cpp",
                install_mode="binary",
            )
            db.commit()
            found = repo.get_by_id(tool.id)
            assert found is not None
            assert found.slug == "repo-id-tool"
        finally:
            db.close()

    def test_count(self) -> None:
        db = _get_db_session()
        try:
            repo = ToolRepository(db)
            count = repo.count()
            assert count >= 0
        finally:
            db.close()

    def test_list_all(self) -> None:
        db = _get_db_session()
        try:
            repo = ToolRepository(db)
            tools = repo.list_all(active_only=False)
            assert isinstance(tools, list)
        finally:
            db.close()

    def test_update(self) -> None:
        db = _get_db_session()
        try:
            repo = ToolRepository(db)
            tool = repo.create(
                slug="repo-upd-tool",
                name="Old Name",
                runtime_type="python",
                install_mode="pypi",
            )
            db.commit()
            updated = repo.update(tool, name="New Name")
            db.commit()
            assert updated.name == "New Name"
        finally:
            db.close()

    def test_create_and_list_versions(self) -> None:
        db = _get_db_session()
        try:
            repo = ToolRepository(db)
            tool = repo.create(
                slug="repo-ver-tool",
                name="Ver Tool",
                runtime_type="python",
                install_mode="pypi",
            )
            db.commit()
            repo.create_version(tool_id=tool.id, version_label="1.0.0")
            db.commit()
            versions = repo.list_versions(tool.id)
            assert len(versions) == 1
            assert versions[0].version_label == "1.0.0"
        finally:
            db.close()


class TestJobRepository:
    def _make_tool(self, db):
        """Create a tool with a guaranteed-unique slug using a UUID fragment."""
        repo = ToolRepository(db)
        tool = repo.create(
            slug=f"jobrepo-{uuid4().hex[:8]}",
            name="Job Repo Tool",
            runtime_type="python",
            install_mode="pypi",
        )
        db.commit()
        return tool

    def test_create_and_get_by_public_id(self) -> None:
        db = _get_db_session()
        try:
            tool = self._make_tool(db)
            repo = JobRepository(db)
            job = repo.create(public_id="aabb1122", tool_id=tool.id)
            db.commit()
            db.refresh(job)

            found = repo.get_by_public_id("aabb1122")
            assert found is not None
            assert found.id == job.id
        finally:
            db.close()

    def test_count(self) -> None:
        db = _get_db_session()
        try:
            repo = JobRepository(db)
            count = repo.count()
            assert count >= 0
        finally:
            db.close()

    def test_create_input(self) -> None:
        db = _get_db_session()
        try:
            tool = self._make_tool(db)
            repo = JobRepository(db)
            job = repo.create(public_id="ccdd3344", tool_id=tool.id)
            db.commit()
            repo.create_input(job_id=job.id, input_json={"x": 1})
            db.commit()
            inputs = repo.list_inputs(job.id)
            assert len(inputs) == 1
        finally:
            db.close()

    def test_create_event(self) -> None:
        db = _get_db_session()
        try:
            tool = self._make_tool(db)
            repo = JobRepository(db)
            job = repo.create(public_id="eeff5566", tool_id=tool.id)
            db.commit()
            repo.create_event(
                job_id=job.id, level="info", event_type="test", message="hello"
            )
            db.commit()
            events = repo.list_events(job.id)
            assert len(events) == 1
            assert events[0].message == "hello"
        finally:
            db.close()

    def test_create_log(self) -> None:
        db = _get_db_session()
        try:
            tool = self._make_tool(db)
            repo = JobRepository(db)
            job = repo.create(public_id="11223344", tool_id=tool.id)
            db.commit()
            idx = repo.next_log_chunk_index(job.id, "stdout")
            assert idx == 0
            repo.create_log(
                job_id=job.id, stream_type="stdout", chunk_index=idx, content="line1"
            )
            db.commit()
            logs = repo.list_logs(job.id)
            assert len(logs) == 1
        finally:
            db.close()

    def test_get_result_none(self) -> None:
        db = _get_db_session()
        try:
            tool = self._make_tool(db)
            repo = JobRepository(db)
            job = repo.create(public_id="55667788", tool_id=tool.id)
            db.commit()
            assert repo.get_result(job.id) is None
        finally:
            db.close()


class TestUserRepository:
    def test_create_and_get_by_email(self) -> None:
        db = _get_db_session()
        try:
            repo = UserRepository(db)
            user = repo.create(
                email="repo-test@example.com",
                hashed_password="fakehash",
                display_name="Test User",
            )
            db.commit()
            assert user.email == "repo-test@example.com"
            found = repo.get_by_email("repo-test@example.com")
            assert found is not None
            assert found.id == user.id
        finally:
            db.close()

    def test_upsert_preference(self) -> None:
        db = _get_db_session()
        try:
            user_repo = UserRepository(db)
            user = user_repo.create(
                email="pref-test@example.com",
                hashed_password="fakehash",
            )
            db.commit()
            pref = user_repo.upsert_preference(user.id, theme="dark")
            db.commit()
            assert pref.theme == "dark"

            pref2 = user_repo.upsert_preference(user.id, theme="light")
            db.commit()
            assert pref2.theme == "light"
            assert pref2.id == pref.id
        finally:
            db.close()


class TestSettingsRepository:
    def test_upsert_and_get_setting(self) -> None:
        db = _get_db_session()
        try:
            repo = SettingsRepository(db)
            setting = repo.upsert_setting("test_key", {"value": 42})
            db.commit()
            assert setting.key == "test_key"
            assert setting.value_json == {"value": 42}

            found = repo.get_setting("test_key")
            assert found is not None
            assert found.value_json == {"value": 42}

            # Update existing
            updated = repo.upsert_setting("test_key", {"value": 100})
            db.commit()
            assert updated.value_json == {"value": 100}
        finally:
            db.close()

    def test_list_settings(self) -> None:
        db = _get_db_session()
        try:
            repo = SettingsRepository(db)
            settings = repo.list_settings()
            assert isinstance(settings, list)
        finally:
            db.close()
