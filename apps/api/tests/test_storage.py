"""Storage behind one interface: local files and S3 (#29).

The same contract tests run on both backends; S3 runs against moto's
in-process fake, or a real endpoint when STORAGE_TEST_S3_ENDPOINT is set (CI
runs moto's server over HTTP).
"""

from __future__ import annotations

import io
import os
import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app import storage
from app.core.config import Settings, settings
from app.models.artifact import Artifact
from app.models.job import Job, JobEvent
from app.models.tool import Tool
from app.services import artifact_service
from tests.conftest import _SessionLocal


@pytest.fixture
def local(tmp_path) -> storage.Storage:
    return storage.LocalStorage(tmp_path / "store")


@pytest.fixture
def s3():
    boto3 = pytest.importorskip("boto3")
    endpoint = os.environ.get("STORAGE_TEST_S3_ENDPOINT")
    if endpoint:
        creds = {
            "access_key_id": os.environ.get("STORAGE_TEST_S3_KEY", "testing"),
            "secret_access_key": os.environ.get("STORAGE_TEST_S3_SECRET", "testing"),
        }
        bucket = f"test-{uuid.uuid4().hex[:12]}"
        boto3.client(
            "s3",
            endpoint_url=endpoint,
            region_name="us-east-1",
            aws_access_key_id=creds["access_key_id"],
            aws_secret_access_key=creds["secret_access_key"],
        ).create_bucket(Bucket=bucket)
        yield storage.S3Storage(
            bucket, endpoint_url=endpoint, region="us-east-1", prefix="runs", **creds
        )
        return
    moto = pytest.importorskip("moto")
    with moto.mock_aws():
        boto3.client("s3", region_name="us-east-1").create_bucket(Bucket="runbase-test")
        yield storage.S3Storage("runbase-test", region="us-east-1", prefix="runs")


@pytest.fixture(params=["local", "s3"])
def backend(request) -> storage.Storage:
    return request.getfixturevalue(request.param)


# ── The contract, on both backends ──────────────────────────────────────────


def test_put_then_read_back(backend):
    backend.put("artifacts/1/a.csv", b"x,y\n1,2\n")
    assert backend.exists("artifacts/1/a.csv")
    assert backend.size("artifacts/1/a.csv") == 8
    with backend.open("artifacts/1/a.csv") as fh:
        assert fh.read() == b"x,y\n1,2\n"


def test_put_from_a_stream(backend):
    backend.put("b.bin", io.BytesIO(b"\x00\x01" * 1000))
    assert backend.size("b.bin") == 2000


def test_missing_key(backend):
    assert not backend.exists("nope.csv")
    with pytest.raises(FileNotFoundError):
        backend.open("nope.csv")
    with pytest.raises(FileNotFoundError):
        backend.size("nope.csv")


def test_delete(backend):
    backend.put("gone.txt", b"bye")
    backend.delete("gone.txt")
    assert not backend.exists("gone.txt")
    backend.delete("gone.txt")  # deleting twice is fine


def test_keys_lists_everything_under_a_prefix(backend):
    for key in ("artifacts/1/a.csv", "artifacts/1/sub/b.csv", "artifacts/2/c.csv"):
        backend.put(key, b"1")
    assert sorted(backend.keys("artifacts/1/")) == ["artifacts/1/a.csv", "artifacts/1/sub/b.csv"]
    assert len(list(backend.keys())) == 3


@pytest.mark.parametrize("bad", ["../etc/passwd", "/abs/path", "a/../../b", "", "a\\b"])
def test_keys_cannot_escape(backend, bad):
    with pytest.raises(ValueError):
        backend.put(bad, b"x")


def test_url(local, s3):
    assert local.url("a.csv") is None  # local files are served by the API
    s3.put("a.csv", b"1")
    assert "a.csv" in s3.url("a.csv", expires_in=60)


def test_s3_prefix_keeps_deployments_apart(s3):
    s3.put("a.csv", b"1")
    listed = s3.client.list_objects_v2(Bucket=s3.bucket)["Contents"]
    assert [o["Key"] for o in listed] == ["runs/a.csv"]


# ── Choosing the backend ────────────────────────────────────────────────────


def test_default_backend_is_local_under_the_storage_root(tmp_path):
    s = Settings(_env_file=None, artifact_storage_root=str(tmp_path / "files"))
    backend = storage.from_settings(s)
    assert isinstance(backend, storage.LocalStorage)
    assert backend.root == (tmp_path / "files").resolve()


def test_s3_backend_needs_a_bucket():
    with pytest.raises(ValueError, match="S3_BUCKET_NAME"):
        storage.from_settings(Settings(_env_file=None, storage_backend="s3"))


def test_production_s3_needs_a_bucket():
    s = Settings(
        _env_file=None,
        environment="production",
        jwt_secret="s" * 32,
        cors_origins="https://jobs.example.org",
        storage_backend="s3",
    )
    assert any("S3_BUCKET_NAME" in p for p in s.production_problems())


# ── Artifacts go through the configured storage ─────────────────────────────


@pytest.fixture
def db():
    session = _SessionLocal()
    yield session
    session.close()


_n = iter(range(10_000))


def _job(db, status="succeeded", finished_days_ago: float | None = None) -> Job:
    n = next(_n)
    tool = Tool(slug=f"store-{n}", name="S", runtime_type="python", install_mode="pypi")
    db.add(tool)
    db.flush()
    finished = None
    if finished_days_ago is not None:
        finished = datetime.now(UTC) - timedelta(days=finished_days_ago)
    job = Job(tool_id=tool.id, status=status, public_id=f"s{n:07d}", finished_at=finished)
    db.add(job)
    db.commit()
    return job


@pytest.fixture(params=["local", "s3"])
def configured(request, tmp_path, monkeypatch):
    """The app's storage set to a fresh local folder or a moto bucket."""
    monkeypatch.setattr(settings, "artifact_storage_root", str(tmp_path / "root"))
    if request.param == "s3":
        moto = pytest.importorskip("moto")
        import boto3

        mock = moto.mock_aws()
        mock.start()
        boto3.client("s3", region_name="us-east-1").create_bucket(Bucket="runbase-app")
        monkeypatch.setattr(settings, "storage_backend", "s3")
        monkeypatch.setattr(settings, "s3_bucket_name", "runbase-app")
        monkeypatch.setattr(settings, "s3_region", "us-east-1")
        request.addfinalizer(mock.stop)
    storage.get_storage.cache_clear()
    yield storage.get_storage()
    storage.get_storage.cache_clear()


def test_artifacts_are_stored_downloaded_and_deleted(configured, client, db, tmp_path):
    job = _job(db)
    src = tmp_path / "result.csv"
    src.write_text("a,b\n1,2\n")
    art = artifact_service.register_artifact(db, job.id, src, "output", "result.csv")
    assert art.storage_backend == settings.storage_backend
    assert configured.exists(art.storage_key) and art.size_bytes == 8

    r = client.get(f"/artifacts/{art.id}/download")
    assert r.status_code == 200 and r.content == b"a,b\n1,2\n"
    assert r.headers["content-type"].startswith("text/csv")
    assert "result.csv" in r.headers["content-disposition"]

    assert client.delete(f"/artifacts/{art.id}").status_code == 200
    assert not configured.exists(art.storage_key)


def test_a_missing_stored_file_is_404(configured, client, db, tmp_path):
    job = _job(db)
    src = tmp_path / "x.txt"
    src.write_text("x")
    art = artifact_service.register_artifact(db, job.id, src, "output", "x.txt")
    configured.delete(art.storage_key)
    assert client.get(f"/artifacts/{art.id}/download").status_code == 404


# ── Retention and the cleanup command ───────────────────────────────────────


def _with_files(db, configured, tmp_path, days_ago: float):
    job = _job(db, finished_days_ago=days_ago)
    workdir = tmp_path / "root" / "workdirs" / job.id
    workdir.mkdir(parents=True)
    (workdir / "scratch.txt").write_text("s")
    job.working_directory = str(workdir)
    db.commit()
    src = tmp_path / f"{job.id}.txt"
    src.write_text("out")
    art = artifact_service.register_artifact(db, job.id, src, "output", src.name)
    return job, workdir, art


def test_retention_is_off_by_default(configured, db, tmp_path):
    from app.cleanup import cleanup

    assert settings.retention_workdir_days == 0 and settings.retention_artifact_days == 0
    _, workdir, art = _with_files(db, configured, tmp_path, days_ago=10_000)
    report = cleanup(db, apply=True)
    assert report.workdirs == [] and report.artifacts == []
    assert workdir.exists() and configured.exists(art.storage_key)


def test_cleanup_is_a_dry_run_unless_applied(configured, db, tmp_path, monkeypatch):
    from app.cleanup import cleanup

    monkeypatch.setattr(settings, "retention_workdir_days", 30)
    monkeypatch.setattr(settings, "retention_artifact_days", 90)
    old, old_dir, old_art = _with_files(db, configured, tmp_path, days_ago=100)
    mid, mid_dir, mid_art = _with_files(db, configured, tmp_path, days_ago=50)
    new, new_dir, new_art = _with_files(db, configured, tmp_path, days_ago=1)

    report = cleanup(db)  # dry run; other tests' old jobs may be listed too
    dirs, arts = set(report.workdirs), {a.id for a in report.artifacts}
    assert old_dir in dirs and mid_dir in dirs and new_dir not in dirs
    assert old_art.id in arts and mid_art.id not in arts and new_art.id not in arts
    assert old_dir.exists() and configured.exists(old_art.storage_key)

    cleanup(db, apply=True)
    assert not old_dir.exists() and not mid_dir.exists() and new_dir.exists()
    assert not configured.exists(old_art.storage_key)
    assert configured.exists(mid_art.storage_key) and configured.exists(new_art.storage_key)
    db.expire_all()
    assert db.get(Artifact, old_art.id) is None
    # One event per deletion: the working folder and the artifact.
    events = db.query(JobEvent).filter_by(job_id=old.id, event_type="retention.cleanup")
    assert events.count() == 2


def test_cleanup_never_touches_unfinished_jobs(configured, db, tmp_path, monkeypatch):
    from app.cleanup import cleanup

    monkeypatch.setattr(settings, "retention_workdir_days", 1)
    job, workdir, _ = _with_files(db, configured, tmp_path, days_ago=100)
    job.status = "running"
    db.commit()
    cleanup(db, apply=True)
    assert workdir.exists()


def test_cleanup_command_line(configured, tmp_path, monkeypatch, capsys):
    from app import cleanup as module

    monkeypatch.setattr(settings, "retention_workdir_days", 30)
    db = _SessionLocal()
    _, workdir, _ = _with_files(db, configured, tmp_path, days_ago=100)
    db.close()
    monkeypatch.setattr(module, "SessionLocal", _SessionLocal)
    assert module.main([]) == 0
    out = capsys.readouterr().out
    assert "would delete" in out and str(workdir) in out and "--apply" in out
    assert workdir.exists()
    assert module.main(["--apply"]) == 0
    assert not workdir.exists()
