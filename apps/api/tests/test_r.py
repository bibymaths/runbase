"""R tools: Rscript with an renv lock file (#65)."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from itertools import count
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import create_engine_for
from app.models.base import Base
from app.models.job import Job, JobEvent
from app.models.tool import Tool
from app.runners.r_script import RScriptRunner
from app.runners.registry import runner_for
from app.schemas.tool import ToolCreate
from app.services import job_service, tool_service

EXAMPLE = Path(__file__).resolve().parents[3] / "tools" / "examples" / "r-script"
_n = count()


def _has_renv() -> bool:
    if shutil.which("Rscript") is None:
        return False
    found = subprocess.run(
        ["Rscript", "-e", "quit(status = !requireNamespace('renv', quietly = TRUE))"],
        capture_output=True,
        check=False,
    )
    return found.returncode == 0


@pytest.fixture
def worker(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path}/r.db"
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
def project(tmp_path) -> Path:
    path = tmp_path / "rproj"
    shutil.copytree(EXAMPLE, path, ignore=shutil.ignore_patterns("tool.json"))
    return path


@pytest.fixture
def fake_r(tmp_path, monkeypatch):
    """An Rscript stand-in: records each call with R_LIBS, 'restores' by
    making the library folder, and runs the script by writing summary.json."""
    bin_dir = tmp_path / "fakebin"
    bin_dir.mkdir()
    calls = tmp_path / "r-calls.jsonl"
    (bin_dir / "Rscript").write_text(
        f"#!{sys.executable}\n"
        "import json, os, pathlib, re, sys\n"
        "if sys.argv[1:] == ['--version']:\n"
        "    print('Rscript (R) version 9.9.9 (fake)', file=sys.stderr); sys.exit(0)\n"
        f"open({str(calls)!r}, 'a').write(json.dumps({{'argv': sys.argv[1:], "
        "'R_LIBS': os.environ.get('R_LIBS'), 'cwd': os.getcwd()}) + '\\n')\n"
        f"if os.path.exists({str(tmp_path / 'fail')!r}):\n"
        "    print(\"Error: package 'nothere' is not available\", file=sys.stderr); sys.exit(1)\n"
        "if sys.argv[1] == '-e':\n"
        '    lib = re.search(r\'library = "([^"]+)"\', sys.argv[2]).group(1)\n'
        "    pathlib.Path(lib).mkdir(parents=True, exist_ok=True)\n"
        "else:\n"
        "    open('summary.json', 'w').write('{\"n\": 2}')\n"
    )
    (bin_dir / "Rscript").chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}:/usr/bin:/bin")
    return calls


def _calls(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines()]


def _run(engine, project: Path, inputs=None, slug=None, **extra) -> str:
    """Run one job; with ``slug``, of that tool (registered on first use)."""
    from app.workers import run_batch

    slug = slug or f"r-{next(_n)}"
    fields = {"entrypoint": "summarise.R", **extra}
    with Session(engine) as db:
        if tool_service.get_tool_by_slug(db, slug) is None:
            tool_service.create_tool(
                db,
                ToolCreate(
                    slug=slug,
                    name="R",
                    runtime_type="r",
                    install_mode="r-script",
                    source_reference=str(project),
                    version="0.1.0",
                    artifact_rules_json={"patterns": ["summary.json"]},
                    **fields,
                ),
            )
        job_id = job_service.submit_job(db, slug, input_json=inputs or {"values": "2,4"}).id
    run_batch(batch_size=1, max_workers=1)
    return job_id


def test_r_script_has_its_runner():
    assert type(runner_for(Tool(runtime_type="r", install_mode="r-script"))) is RScriptRunner


def test_restore_once_per_lock_then_run_with_the_library(worker, project, fake_r):
    first = _run(worker, project, slug="r-same")
    second = _run(worker, project, slug="r-same")
    with Session(worker) as db:
        for job_id in (first, second):
            job = db.get(Job, job_id)
            assert job.status == "succeeded", job.failure_reason
        info = db.query(JobEvent).filter_by(job_id=first, event_type="env.resolved").one()
        info = info.payload_json
    calls = _calls(fake_r)
    restores = [c for c in calls if c["argv"][0] == "-e"]
    runs = [c for c in calls if c["argv"][0] != "-e"]
    assert len(restores) == 1  # the second job reuses the library
    assert "renv::restore(" in restores[0]["argv"][1]
    assert f'lockfile = "{project / "renv.lock"}"' in restores[0]["argv"][1]
    library = Path(runs[0]["R_LIBS"])
    assert library.is_relative_to(Path(settings.artifact_storage_root) / "builds")
    assert runs[0]["argv"] == [str(project / "summarise.R"), "--values", "2,4"]
    assert runs[1]["R_LIBS"] == runs[0]["R_LIBS"]
    digest = hashlib.sha256((project / "renv.lock").read_bytes()).hexdigest()
    assert info["manager"] == "renv"
    assert info["lock_sha256"] == digest
    assert info["interpreter"] == "Rscript"
    assert info["R"] == "Rscript (R) version 9.9.9 (fake)"
    assert digest[:16] in str(library)
    assert not (project / "renv" / "library").exists()  # the project stays clean


def test_a_new_lock_restores_a_new_library(worker, project, fake_r):
    _run(worker, project, slug="r-relock")
    lock = json.loads((project / "renv.lock").read_text())
    lock["R"]["Version"] = "4.6.3"
    (project / "renv.lock").write_text(json.dumps(lock))
    _run(worker, project, slug="r-relock")
    restores = [c for c in _calls(fake_r) if c["argv"][0] == "-e"]
    assert len(restores) == 2
    libraries = {c["R_LIBS"] for c in _calls(fake_r) if c["argv"][0] != "-e"}
    assert len(libraries) == 2


def test_a_failed_restore_gives_its_error(worker, project, fake_r, tmp_path):
    (tmp_path / "fail").touch()
    job_id = _run(worker, project, slug="r-retry")
    with Session(worker) as db:
        job = db.get(Job, job_id)
        assert job.status == "failed"
        assert "renv restore failed" in job.failure_reason
        assert "nothere" in job.failure_reason
    # Not marked restored: the next job tries again.
    (tmp_path / "fail").unlink()
    retry = _run(worker, project, slug="r-retry")
    with Session(worker) as db:
        assert db.get(Job, retry).status == "succeeded"


@pytest.mark.parametrize(
    ("change", "words"),
    [
        (lambda p: (p / "renv.lock").unlink(), "renv.lock"),
        (lambda p: (p / "summarise.R").unlink(), "summarise.R"),
        (lambda p: shutil.rmtree(p), "does not exist"),
    ],
)
def test_a_bad_project_fails_with_the_reason(worker, project, fake_r, change, words):
    change(project)
    job_id = _run(worker, project)
    with Session(worker) as db:
        job = db.get(Job, job_id)
        assert job.status == "failed"
        assert words in job.failure_reason


def test_the_script_must_stay_in_the_project(worker, project, fake_r):
    job_id = _run(worker, project, entrypoint=None)
    with Session(worker) as db:
        assert "entrypoint" in db.get(Job, job_id).failure_reason


def test_without_r_the_job_says_so(worker, project, tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    job_id = _run(worker, project)
    with Session(worker) as db:
        assert "Rscript was not found" in db.get(Job, job_id).failure_reason


@pytest.mark.skipif(not _has_renv(), reason="R with renv is not installed")
def test_the_example_restores_and_runs_with_real_r(worker, project, tmp_path, monkeypatch):
    monkeypatch.setenv("RENV_PATHS_ROOT", str(tmp_path / "renv-root"))  # not the user's cache
    job_id = _run(worker, project, {"values": "1,2,3,10"})
    with Session(worker) as db:
        job = db.get(Job, job_id)
        assert job.status == "succeeded", job.failure_reason
        stats = json.loads((Path(job.working_directory) / "summary.json").read_text())
    assert stats["n"] == 4
    assert stats["mean"] == 4
    assert stats["median"] == 2.5
