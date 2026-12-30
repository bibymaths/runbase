"""Rust tools built with cargo (#63)."""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from itertools import count
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import create_engine_for
from app.models.artifact import Artifact
from app.models.base import Base
from app.models.job import Job, JobEvent
from app.models.tool import Tool
from app.runners.cargo import CargoRunner
from app.runners.registry import runner_for
from app.schemas.tool import ToolCreate
from app.services import job_service, tool_service

EXAMPLE = Path(__file__).resolve().parents[3] / "tools" / "examples" / "rust-cargo"
_n = count()


@pytest.fixture
def worker(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path}/cargo.db"
    monkeypatch.setattr(settings, "database_url", url)
    monkeypatch.setattr(settings, "artifact_storage_root", str(tmp_path / "storage"))
    from app import storage

    storage.get_storage.cache_clear()
    engine = create_engine_for(url)
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()
    storage.get_storage.cache_clear()


@pytest.fixture
def crate(tmp_path) -> Path:
    project = tmp_path / "crate"
    shutil.copytree(EXAMPLE, project, ignore=shutil.ignore_patterns("target", "tool.json"))
    return project


@pytest.fixture
def fake_cargo(tmp_path, monkeypatch):
    """cargo and rustc stand-ins: the build 'compiles' a shell program."""
    bin_dir = tmp_path / "fakebin"
    bin_dir.mkdir()
    calls = tmp_path / "cargo-calls.json"
    (bin_dir / "cargo").write_text(
        f"#!{sys.executable}\n"
        "import json, os, pathlib, sys\n"
        f"open({str(calls)!r}, 'a').write(json.dumps(sys.argv[1:]) + '\\n')\n"
        f"if os.path.exists({str(tmp_path / 'fail')!r}):\n"
        "    print('error[E0425]: cannot find value `x` in this scope', file=sys.stderr)\n"
        "    sys.exit(101)\n"
        "target = pathlib.Path(sys.argv[sys.argv.index('--target-dir') + 1]) / 'release'\n"
        "target.mkdir(parents=True, exist_ok=True)\n"
        f"if not os.path.exists({str(tmp_path / 'no-binary')!r}):\n"
        "    exe = target / 'word-stats'\n"
        '    exe.write_text(\'#!/bin/sh\\necho "{\\\\"words\\\\": 2}" > stats.json\\n\')\n'
        "    exe.chmod(0o755)\n"
    )
    (bin_dir / "rustc").write_text("#!/bin/sh\necho 'rustc 1.99.0 (fake 2026-01-01)'\n")
    for f in bin_dir.iterdir():
        f.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}:/usr/bin:/bin")
    return calls


def _run(engine, crate: Path, **extra) -> str:
    from app.workers import run_batch

    slug = f"rs-{next(_n)}"
    with Session(engine) as db:
        tool_service.create_tool(
            db,
            ToolCreate(
                slug=slug,
                name="Rust",
                runtime_type="rust",
                install_mode="cargo",
                source_reference=str(crate),
                version="0.1.0",
                artifact_rules_json={"patterns": ["stats.json"]},
                **extra,
            ),
        )
        job_id = job_service.submit_job(db, slug, input_json={"text": "hello world"}).id
    run_batch(batch_size=1, max_workers=1)
    return job_id


def test_cargo_has_its_runner_for_any_label():
    assert type(runner_for(Tool(runtime_type="rust", install_mode="cargo"))) is CargoRunner


def test_the_build_is_locked_release_and_cached_per_tool(worker, crate, fake_cargo):
    job_id = _run(worker, crate)
    with Session(worker) as db:
        job = db.get(Job, job_id)
        assert job.status == "succeeded", job.failure_reason
        assert [a.file_name for a in db.query(Artifact).filter_by(job_id=job_id)] == ["stats.json"]
        env = db.query(JobEvent).filter_by(job_id=job_id, event_type="env.resolved").one()
        info = env.payload_json
    build = json.loads(fake_cargo.read_text().splitlines()[0])
    assert build[:2] == ["build", "--release"]
    assert "--locked" in build
    assert build[build.index("--manifest-path") + 1] == str(crate / "Cargo.toml")
    target = Path(build[build.index("--target-dir") + 1])
    assert target.parent.parent == Path(settings.artifact_storage_root) / "builds"
    assert info["manager"] == "cargo"
    assert info["binary"] == "word-stats"
    assert info["lock_sha256"] == hashlib.sha256((crate / "Cargo.lock").read_bytes()).hexdigest()
    assert info["toolchain"] == "rustc 1.99.0 (fake 2026-01-01)"
    assert len(info["binary_sha256"]) == 64


def test_the_binary_name_comes_from_package_name(worker, crate, fake_cargo):
    job_id = _run(worker, crate, package_name="other-name")
    with Session(worker) as db:
        job = db.get(Job, job_id)
        assert job.status == "failed"
        assert "no binary named other-name" in job.failure_reason


def test_no_binary_built_says_so(worker, crate, fake_cargo, tmp_path):
    (tmp_path / "no-binary").touch()
    job_id = _run(worker, crate)
    with Session(worker) as db:
        assert "no binary named word-stats" in db.get(Job, job_id).failure_reason


def test_a_failed_build_gives_its_error(worker, crate, fake_cargo, tmp_path):
    (tmp_path / "fail").touch()
    job_id = _run(worker, crate)
    with Session(worker) as db:
        job = db.get(Job, job_id)
        assert job.status == "failed"
        assert "cargo build failed" in job.failure_reason
        assert "cannot find value" in job.failure_reason


@pytest.mark.parametrize(
    ("change", "words"),
    [
        (lambda c: (c / "Cargo.lock").unlink(), "Cargo.lock"),
        (lambda c: (c / "Cargo.toml").unlink(), "Cargo.toml"),
        (lambda c: shutil.rmtree(c), "does not exist"),
    ],
)
def test_a_bad_crate_fails_with_the_reason(worker, crate, fake_cargo, change, words):
    change(crate)
    job_id = _run(worker, crate)
    with Session(worker) as db:
        job = db.get(Job, job_id)
        assert job.status == "failed"
        assert words in job.failure_reason


def test_without_cargo_the_job_says_so(worker, crate, monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    job_id = _run(worker, crate)
    with Session(worker) as db:
        assert "cargo was not found" in db.get(Job, job_id).failure_reason


@pytest.mark.skipif(shutil.which("cargo") is None, reason="cargo is not installed")
def test_the_example_builds_and_runs_with_real_cargo(worker, crate):
    job_id = _run(worker, crate)
    with Session(worker) as db:
        job = db.get(Job, job_id)
        assert job.status == "succeeded", job.failure_reason
        stats = json.loads((Path(job.working_directory) / "stats.json").read_text())
        assert stats == {"words": 2, "characters": 11, "longest": "hello"}
    # The second job reuses the build.
    second = _run(worker, crate)
    with Session(worker) as db:
        assert db.get(Job, second).status == "succeeded"
