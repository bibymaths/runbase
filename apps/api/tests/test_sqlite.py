"""SQLite is the default database; PostgreSQL stays available (#18)."""

from __future__ import annotations

import sys
import time

from sqlalchemy import text

import app.models  # noqa: F401 - register every model on the metadata
from app.core.config import Settings, settings
from app.db.session import create_engine_for, engine_options
from app.models.base import Base
from app.models.job import Job, JobLog
from app.schemas.tool import ToolCreate
from app.services import job_service, tool_service


def test_default_database_is_a_sqlite_file():
    assert Settings(_env_file=None).database_url == "sqlite:///./data/app.db"


def test_sqlite_file_gets_wal_foreign_keys_and_its_folder(tmp_path):
    db_file = tmp_path / "nested" / "app.db"
    engine = create_engine_for(f"sqlite:///{db_file}")
    try:
        with engine.connect() as conn:
            assert conn.execute(text("PRAGMA foreign_keys")).scalar() == 1
            assert conn.execute(text("PRAGMA journal_mode")).scalar() == "wal"
        assert db_file.parent.is_dir()
    finally:
        engine.dispose()


def test_in_memory_sqlite_gets_foreign_keys():
    engine = create_engine_for("sqlite://")
    try:
        with engine.connect() as conn:
            assert conn.execute(text("PRAGMA foreign_keys")).scalar() == 1
    finally:
        engine.dispose()


def test_pool_options_only_for_server_databases():
    assert "pool_size" not in engine_options("sqlite:///./data/app.db")
    server = engine_options("postgresql+psycopg://u:p@localhost/db")
    assert server["pool_size"] == 10
    assert server["max_overflow"] == 20


def test_foreign_keys_are_enforced_on_sqlite(tmp_path):
    engine = create_engine_for(f"sqlite:///{tmp_path}/fk.db")
    Base.metadata.create_all(engine)
    try:
        from sqlalchemy.exc import IntegrityError
        from sqlalchemy.orm import Session

        with Session(engine) as db:
            db.add(JobLog(job_id="no-such-job", stream_type="stdout", chunk_index=0))
            try:
                db.commit()
            except IntegrityError:
                db.rollback()
            else:  # pragma: no cover - the assertion below explains
                raise AssertionError("a log row for a missing job was accepted")
    finally:
        engine.dispose()


def test_worker_runs_a_job_end_to_end_on_a_sqlite_file(tmp_path, monkeypatch):
    """The worker needs nothing but a SQLite file: no server, no Docker."""
    from sqlalchemy.orm import Session

    from app.workers import run_batch

    url = f"sqlite:///{tmp_path}/worker.db"
    monkeypatch.setattr(settings, "database_url", url)
    monkeypatch.setattr(settings, "artifact_storage_root", str(tmp_path / "storage"))

    engine = create_engine_for(url)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        tool_service.create_tool(
            db,
            ToolCreate(
                slug="hello",
                name="Hello",
                runtime_type="python",
                install_mode="pypi",
                default_command_template=(f"{sys.executable} -c \"print('hello ${{name}}')\""),
            ),
        )
        job = job_service.submit_job(db, "hello", input_json={"name": "sqlite"})
        job_id = job.id

    assert run_batch(batch_size=5, max_workers=1) == 1

    deadline = time.monotonic() + 30
    with Session(engine) as db:
        while True:
            job = db.get(Job, job_id)
            db.refresh(job)
            if job.status in {"succeeded", "failed"} or time.monotonic() > deadline:
                break
            time.sleep(0.1)
        assert job.status == "succeeded", job.failure_reason
        logs = "".join(log.content or "" for log in job.logs)
        assert "hello sqlite" in logs
    engine.dispose()


def test_migrations_build_a_fresh_sqlite_file(tmp_path):
    """alembic upgrade head works on a SQLite file whose folder does not exist."""
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import inspect

    from tests.test_db_session import API_DIR

    db_file = tmp_path / "data" / "app.db"
    cfg = Config(str(API_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file}")
    cfg.attributes["configure_logger"] = False
    command.upgrade(cfg, "head")

    engine = create_engine_for(f"sqlite:///{db_file}")
    try:
        assert {"jobs", "tools", "users", "artifacts"} <= set(inspect(engine).get_table_names())
    finally:
        engine.dispose()


def test_workdir_placeholder_is_the_jobs_own_folder(tmp_path, monkeypatch):
    """${workdir} in a command is the job's working folder, where artifacts are kept."""
    from sqlalchemy.orm import Session

    from app.models.artifact import Artifact
    from app.workers import run_batch

    url = f"sqlite:///{tmp_path}/workdir.db"
    monkeypatch.setattr(settings, "database_url", url)
    monkeypatch.setattr(settings, "artifact_storage_root", str(tmp_path / "storage"))
    engine = create_engine_for(url)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        tool_service.create_tool(
            db,
            ToolCreate(
                slug="writes-to-workdir",
                name="W",
                runtime_type="python",
                install_mode="pypi",
                default_command_template=(
                    f"{sys.executable} -c \"open('${{workdir}}/w.txt', 'w').write('ok')\""
                ),
                artifact_rules_json={"patterns": ["*.txt"]},
            ),
        )
        job_id = job_service.submit_job(db, "writes-to-workdir").id

    run_batch(batch_size=1, max_workers=1)
    with Session(engine) as db:
        job = db.get(Job, job_id)
        assert job.status == "succeeded", job.failure_reason
        assert [a.file_name for a in db.query(Artifact).filter_by(job_id=job_id)] == ["w.txt"]
        assert (tmp_path / "storage" / "workdirs" / job_id / "w.txt").is_file()
    engine.dispose()
