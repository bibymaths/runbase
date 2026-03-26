"""Tests for the AlgoCell execution backend enhancements.

Covers: secure subprocess env, idempotent transitions, record_result,
auto-retry, batch worker, seashells support, and scheduler cancel/status.
"""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.errors import DomainValidationError
from app.models.job import JobEvent
from app.models.tool import Tool
from app.runners.base import BaseRunner
from app.schemas.tool import ToolCreate
from app.services import job_service, tool_service

# ── Helpers ─────────────────────────────────────────────────────────────────

def _get_db_session():
    from tests.conftest import _SessionLocal

    return _SessionLocal()


def _make_tool(db: Session, slug: str, **kwargs) -> Tool:
    defaults = {
        "slug": slug,
        "name": slug.replace("-", " ").title(),
        "runtime_type": "python",
        "install_mode": "pypi",
    }
    defaults.update(kwargs)
    data = ToolCreate(**defaults)
    return tool_service.create_tool(db, data)


# ── Secure subprocess env ───────────────────────────────────────────────────


class TestSanitizeEnv:
    def test_only_safe_keys(self) -> None:
        """Only safe environment keys are propagated."""
        env = BaseRunner._sanitize_env()
        for key in env:
            assert key in {
                "PATH", "HOME", "LANG", "LC_ALL", "TMPDIR", "TMP", "TEMP"
            }, f"Unexpected key: {key}"

    def test_path_always_present(self) -> None:
        """PATH is always set even if missing from host env."""
        with patch.dict(os.environ, {}, clear=True):
            env = BaseRunner._sanitize_env()
            assert "PATH" in env
            assert "/usr/bin" in env["PATH"]

    def test_tmpdir_in_workdir(self, tmp_path: Path) -> None:
        """TMPDIR points into the workdir when provided."""
        env = BaseRunner._sanitize_env(workdir=tmp_path)
        assert env["TMPDIR"] == str(tmp_path / "tmp")
        assert (tmp_path / "tmp").is_dir()

    def test_no_secret_leakage(self) -> None:
        """Secrets from host environment are not propagated."""
        with patch.dict(
            os.environ,
            {"SECRET_KEY": "supersecret", "AWS_ACCESS_KEY": "ak"},
            clear=False,
        ):
            env = BaseRunner._sanitize_env()
            assert "SECRET_KEY" not in env
            assert "AWS_ACCESS_KEY" not in env


class TestMakePreexec:
    def test_returns_callable_on_linux(self) -> None:
        """On Linux, returns a callable that sets rlimits."""
        import platform

        preexec = BaseRunner._make_preexec(timeout_seconds=60)
        if platform.system() == "Linux":
            assert callable(preexec)
        else:
            assert preexec is None

    def test_returns_none_on_non_linux(self) -> None:
        """On non-Linux platforms, returns None."""
        with patch("app.runners.base.platform") as mock_platform:
            mock_platform.system.return_value = "Darwin"
            preexec = BaseRunner._make_preexec(timeout_seconds=60)
            assert preexec is None

    def test_preexec_sets_limits(self) -> None:
        """Verify the preexec function calls setrlimit without changing real limits."""
        import platform

        if platform.system() != "Linux":
            pytest.skip("rlimit tests only run on Linux")

        import resource as resource_module

        # Patch setrlimit on the actual resource module so we verify the calls
        # without applying real limits to the pytest process.
        with patch.object(resource_module, "setrlimit") as mock_setrlimit:
            preexec = BaseRunner._make_preexec(timeout_seconds=120)
            assert callable(preexec)
            preexec()

        assert mock_setrlimit.called


# ── Idempotent transitions ──────────────────────────────────────────────────


class TestIdempotentTransitions:
    def test_same_status_returns_job(self) -> None:
        """Transitioning to the same status returns the job without error."""
        db = _get_db_session()
        try:
            _make_tool(db, f"idem-tool-{uuid4().hex[:6]}")
            slug = db.query(Tool).order_by(Tool.created_at.desc()).first().slug
            job = job_service.submit_job(db, slug)
            assert job.status == "pending"

            # Transition pending -> pending (idempotent)
            result = job_service.transition_status(db, job.id, "pending")
            assert result.status == "pending"
            assert result.id == job.id
        finally:
            db.close()

    def test_idempotent_creates_event(self) -> None:
        """An idempotent no-op creates a diagnostic event."""
        db = _get_db_session()
        try:
            tool = _make_tool(db, f"idem-evt-{uuid4().hex[:6]}")
            job = job_service.submit_job(db, tool.slug)

            initial_events = (
                db.query(JobEvent)
                .filter(JobEvent.job_id == job.id)
                .count()
            )

            job_service.transition_status(db, job.id, "pending")

            new_events = (
                db.query(JobEvent)
                .filter(JobEvent.job_id == job.id)
                .count()
            )
            assert new_events == initial_events + 1

            # At least one event should be marked idempotent
            idempotent_events = (
                db.query(JobEvent)
                .filter(
                    JobEvent.job_id == job.id,
                    JobEvent.event_type.contains("idempotent"),
                )
                .all()
            )
            assert len(idempotent_events) >= 1
        finally:
            db.close()

    def test_invalid_transition_still_raises(self) -> None:
        """Invalid transitions still raise DomainValidationError."""
        db = _get_db_session()
        try:
            tool = _make_tool(db, f"idem-inv-{uuid4().hex[:6]}")
            job = job_service.submit_job(db, tool.slug)

            # pending -> succeeded is invalid
            with pytest.raises(DomainValidationError):
                job_service.transition_status(db, job.id, "succeeded")
        finally:
            db.close()


# ── Record result ───────────────────────────────────────────────────────────


class TestRecordResult:
    def test_create_result(self) -> None:
        """record_result creates a new JobResult."""
        db = _get_db_session()
        try:
            tool = _make_tool(db, f"res-{uuid4().hex[:6]}")
            job = job_service.submit_job(db, tool.slug)

            result = job_service.record_result(
                db, job.id,
                success=True,
                summary={"artifacts_collected": 3},
                metrics={"wall_time_s": 12.5},
            )
            assert result.job_id == job.id
            assert result.completed_successfully is True
            assert result.summary_json == {"artifacts_collected": 3}
            assert result.metrics_json == {"wall_time_s": 12.5}
        finally:
            db.close()

    def test_update_existing_result(self) -> None:
        """record_result updates an existing JobResult."""
        db = _get_db_session()
        try:
            tool = _make_tool(db, f"res-upd-{uuid4().hex[:6]}")
            job = job_service.submit_job(db, tool.slug)

            r1 = job_service.record_result(db, job.id, success=False)
            r2 = job_service.record_result(
                db, job.id, success=True,
                summary={"updated": True},
            )
            assert r2.id == r1.id
            assert r2.completed_successfully is True
            assert r2.summary_json == {"updated": True}
        finally:
            db.close()

    def test_result_data(self) -> None:
        """record_result stores result_data."""
        db = _get_db_session()
        try:
            tool = _make_tool(db, f"res-data-{uuid4().hex[:6]}")
            job = job_service.submit_job(db, tool.slug)

            result = job_service.record_result(
                db, job.id,
                success=True,
                result_data={"alignment_score": 0.95},
            )
            assert result.result_json == {"alignment_score": 0.95}
        finally:
            db.close()

    def test_record_result_missing_job_raises(self) -> None:
        """record_result raises NotFoundError for an unknown job_id."""
        from app.core.errors import NotFoundError

        db = _get_db_session()
        try:
            with pytest.raises(NotFoundError):
                job_service.record_result(db, "nonexistent-job-id", success=True)
        finally:
            db.close()


# ── Batch worker ────────────────────────────────────────────────────────────


class TestBatchWorker:
    def test_run_batch_import(self) -> None:
        """run_batch is importable from app.workers."""
        from app.workers import run_batch

        assert callable(run_batch)

    def test_run_batch_signature(self) -> None:
        """run_batch accepts batch_size and max_workers."""
        import inspect

        from app.workers import run_batch

        sig = inspect.signature(run_batch)
        assert "batch_size" in sig.parameters
        assert "max_workers" in sig.parameters

    def test_run_batch_zero_raises(self) -> None:
        """run_batch raises ValueError for batch_size=0."""
        from app.workers import run_batch

        with pytest.raises(ValueError, match="positive integer"):
            run_batch(batch_size=0)

    def test_run_batch_negative_raises(self) -> None:
        """run_batch raises ValueError for batch_size < 0."""
        from app.workers import run_batch

        with pytest.raises(ValueError, match="positive integer"):
            run_batch(batch_size=-1)


# ── Scheduler cancel/status ─────────────────────────────────────────────────


class TestSchedulerInterface:
    def test_base_cancel_is_noop(self) -> None:
        """BaseScheduler.cancel is a no-op by default."""

        # Can't instantiate ABC directly, test via SlurmAdapter
        from app.schedulers.slurm_adapter import SlurmAdapter

        adapter = SlurmAdapter(db_url="sqlite://")
        adapter.cancel("test-123")  # Should not raise

    def test_base_status_returns_none(self) -> None:
        """BaseScheduler.status returns None by default."""
        from app.schedulers.slurm_adapter import SlurmAdapter

        adapter = SlurmAdapter(db_url="sqlite://")
        result = adapter.status("test-123")
        assert result is None

    def test_slurm_cancel(self) -> None:
        """SlurmAdapter.cancel logs the scancel command."""
        from app.schedulers.slurm_adapter import SlurmAdapter

        adapter = SlurmAdapter(db_url="sqlite://")
        adapter.cancel("job-abc")  # Should not raise

    def test_slurm_status(self) -> None:
        """SlurmAdapter.status returns None (stub)."""
        from app.schedulers.slurm_adapter import SlurmAdapter

        adapter = SlurmAdapter(db_url="sqlite://")
        assert adapter.status("job-abc") is None


# ── Auto-retry ──────────────────────────────────────────────────────────────


class TestAutoRetry:
    def test_auto_retry_exists_in_scheduler(self) -> None:
        """LocalScheduler has _auto_retry method."""
        from app.schedulers.local_scheduler import LocalScheduler

        scheduler = LocalScheduler(db_url="sqlite://", max_workers=1)
        assert hasattr(scheduler, "_auto_retry")
        scheduler.shutdown(wait=False)

    def test_auto_retry_called_from_poll(self) -> None:
        """poll() calls _auto_retry."""
        from app.schedulers.local_scheduler import LocalScheduler

        scheduler = LocalScheduler(db_url="sqlite://", max_workers=1)
        with patch.object(scheduler, "_auto_retry") as mock_retry:
            scheduler.poll()
            mock_retry.assert_called_once()
        scheduler.shutdown(wait=False)


# ── Config settings ─────────────────────────────────────────────────────────


class TestConfigSettings:
    def test_max_retries(self) -> None:
        from app.core.config import settings

        assert hasattr(settings, "max_retries")
        assert isinstance(settings.max_retries, int)
        assert settings.max_retries >= 0

    def test_batch_size(self) -> None:
        from app.core.config import settings

        assert hasattr(settings, "batch_size")
        assert isinstance(settings.batch_size, int)
        assert settings.batch_size > 0

    def test_seashells_settings(self) -> None:
        from app.core.config import settings

        assert hasattr(settings, "seashells_enabled")
        assert hasattr(settings, "seashells_url")
        assert isinstance(settings.seashells_enabled, bool)
        # Check the URL is a non-empty string; don't assert protocol so the
        # test remains valid when overridden via environment variables.
        assert isinstance(settings.seashells_url, str)
        assert settings.seashells_url


# ── Runner exports ──────────────────────────────────────────────────────────


class TestRunnerExports:
    def test_package_exports(self) -> None:
        from app.runners import BaseRunner, LocalRunner, get_runner

        assert BaseRunner is not None
        assert LocalRunner is not None
        assert callable(get_runner)

    def test_scheduler_exports(self) -> None:
        from app.schedulers import BaseScheduler, LocalScheduler, SlurmAdapter

        assert BaseScheduler is not None
        assert LocalScheduler is not None
        assert SlurmAdapter is not None


# ── LocalRunner no longer duplicates run() ──────────────────────────────────


class TestLocalRunnerCleanup:
    def test_local_runner_delegates_to_base(self) -> None:
        """LocalRunner.execute delegates to BaseRunner.run."""
        from app.runners.local_runner import LocalRunner

        runner = LocalRunner()
        # execute should call self.run()
        with patch.object(runner, "run") as mock_run:
            runner.execute("job-id", "sqlite://")
            mock_run.assert_called_once_with("job-id", "sqlite://")

    def test_local_runner_has_no_duplicate_run(self) -> None:
        """LocalRunner should NOT override run() anymore."""
        from app.runners.local_runner import LocalRunner

        # run() should come from BaseRunner, not be defined on LocalRunner
        assert "run" not in LocalRunner.__dict__


# ── Worker __main__ CLI ─────────────────────────────────────────────────────


class TestWorkerCLI:
    def test_main_module_parseable(self) -> None:
        """workers/__main__.py can be parsed without error."""
        import ast

        path = Path(__file__).resolve().parent.parent / "app" / "workers" / "__main__.py"
        source = path.read_text()
        # Should parse without syntax errors
        ast.parse(source)
