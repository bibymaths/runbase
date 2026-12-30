"""Julia tools: julia --project with a Manifest.toml (#66)."""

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
from app.models.base import Base
from app.models.job import Job, JobEvent
from app.models.tool import Tool
from app.runners.julia import JuliaRunner
from app.runners.registry import runner_for
from app.schemas.tool import ToolCreate
from app.services import job_service, tool_service

EXAMPLE = Path(__file__).resolve().parents[3] / "tools" / "examples" / "julia-project"
_n = count()


@pytest.fixture
def worker(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path}/jl.db"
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
    path = tmp_path / "jlproj"
    shutil.copytree(EXAMPLE, path, ignore=shutil.ignore_patterns("tool.json", "README.md"))
    return path


@pytest.fixture
def fake_julia(tmp_path, monkeypatch):
    bin_dir = tmp_path / "fakebin"
    bin_dir.mkdir()
    calls = tmp_path / "julia-calls.jsonl"
    (bin_dir / "julia").write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        "if sys.argv[1:] == ['--version']:\n"
        "    print('julia version 9.9.9'); sys.exit(0)\n"
        f"open({str(calls)!r}, 'a').write(json.dumps({{'argv': sys.argv[1:], "
        "'depot': os.environ.get('JULIA_DEPOT_PATH')}) + '\\n')\n"
        f"if os.path.exists({str(tmp_path / 'fail')!r}):\n"
        "    print('ERROR: Unsatisfiable requirements detected for package Foo', file=sys.stderr)\n"
        "    sys.exit(1)\n"
        "if '-e' not in sys.argv:\n"
        "    open('stats.json', 'w').write('{\"n\": 2}')\n"
    )
    (bin_dir / "julia").chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}:/usr/bin:/bin")
    return calls


def _calls(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines()]


def _run(engine, project: Path, inputs=None, slug=None, **extra) -> str:
    from app.workers import run_batch

    slug = slug or f"jl-{next(_n)}"
    fields = {"entrypoint": "main.jl", **extra}
    with Session(engine) as db:
        if tool_service.get_tool_by_slug(db, slug) is None:
            tool_service.create_tool(
                db,
                ToolCreate(
                    slug=slug,
                    name="Julia",
                    runtime_type="julia",
                    install_mode="julia-project",
                    source_reference=str(project),
                    version="0.1.0",
                    artifact_rules_json={"patterns": ["stats.json"]},
                    **fields,
                ),
            )
        job_id = job_service.submit_job(db, slug, input_json=inputs or {"values": "2,4"}).id
    run_batch(batch_size=1, max_workers=1)
    return job_id


def test_julia_project_has_its_runner():
    tool = Tool(runtime_type="julia", install_mode="julia-project")
    assert type(runner_for(tool)) is JuliaRunner


def test_instantiate_once_per_manifest_then_run(worker, project, fake_julia):
    first = _run(worker, project, slug="jl-same")
    second = _run(worker, project, slug="jl-same")
    with Session(worker) as db:
        for job_id in (first, second):
            job = db.get(Job, job_id)
            assert job.status == "succeeded", job.failure_reason
        info = db.query(JobEvent).filter_by(job_id=first, event_type="env.resolved").one()
        info = info.payload_json
    calls = _calls(fake_julia)
    setups = [c for c in calls if "-e" in c["argv"]]
    runs = [c for c in calls if "-e" not in c["argv"]]
    assert len(setups) == 1
    assert setups[0]["argv"][:2] == [f"--project={project}", "--startup-file=no"]
    assert "Pkg.instantiate()" in setups[0]["argv"][-1]
    depot = setups[0]["depot"]
    assert depot.endswith(":")  # the bundled depots, not the user's ~/.julia
    assert Path(depot[:-1]).is_relative_to(Path(settings.artifact_storage_root) / "builds")
    assert runs[0]["argv"] == [
        f"--project={project}",
        "--startup-file=no",
        str(project / "main.jl"),
        "--values",
        "2,4",
    ]
    assert runs[0]["depot"] == depot
    assert info["manager"] == "julia"
    assert info["lock_file"] == "Manifest.toml"
    digest = hashlib.sha256((project / "Manifest.toml").read_bytes()).hexdigest()
    assert info["lock_sha256"] == digest
    assert info["julia"] == "julia version 9.9.9"


def test_a_changed_manifest_instantiates_again(worker, project, fake_julia):
    _run(worker, project, slug="jl-change")
    with (project / "Manifest.toml").open("a") as manifest:
        manifest.write("\n# changed\n")
    _run(worker, project, slug="jl-change")
    assert len([c for c in _calls(fake_julia) if "-e" in c["argv"]]) == 2


def test_a_failed_instantiate_gives_its_error_and_is_retried(worker, project, fake_julia, tmp_path):
    (tmp_path / "fail").touch()
    job_id = _run(worker, project, slug="jl-retry")
    with Session(worker) as db:
        job = db.get(Job, job_id)
        assert job.status == "failed"
        assert "Pkg.instantiate failed" in job.failure_reason
        assert "Unsatisfiable" in job.failure_reason
    (tmp_path / "fail").unlink()
    retry = _run(worker, project, slug="jl-retry")
    with Session(worker) as db:
        assert db.get(Job, retry).status == "succeeded"


@pytest.mark.parametrize(
    ("change", "words"),
    [
        (lambda p: (p / "Manifest.toml").unlink(), "Manifest.toml"),
        (lambda p: (p / "Project.toml").unlink(), "Project.toml"),
        (lambda p: (p / "main.jl").unlink(), "main.jl"),
        (lambda p: shutil.rmtree(p), "does not exist"),
    ],
)
def test_a_bad_project_fails_with_the_reason(worker, project, fake_julia, change, words):
    change(project)
    job_id = _run(worker, project)
    with Session(worker) as db:
        job = db.get(Job, job_id)
        assert job.status == "failed"
        assert words in job.failure_reason


def test_the_script_must_be_in_the_project(worker, project, fake_julia):
    job_id = _run(worker, project, entrypoint="../outside.jl")
    with Session(worker) as db:
        assert "inside the project" in db.get(Job, job_id).failure_reason


def test_without_julia_the_job_says_so(worker, project, tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    job_id = _run(worker, project)
    with Session(worker) as db:
        assert "julia was not found" in db.get(Job, job_id).failure_reason


@pytest.mark.skipif(shutil.which("julia") is None, reason="Julia is not installed")
def test_the_example_runs_with_real_julia(worker, project):
    before = sorted(p.name for p in project.iterdir())
    user_depot = Path.home() / ".julia"
    user_depot_mtime = user_depot.stat().st_mtime_ns if user_depot.exists() else None
    job_id = _run(worker, project, {"values": "1,2,3,10"})
    with Session(worker) as db:
        job = db.get(Job, job_id)
        assert job.status == "succeeded", job.failure_reason
        stats = json.loads((Path(job.working_directory) / "stats.json").read_text())
    assert stats["n"] == 4
    assert stats["mean"] == 4.0
    assert stats["median"] == 2.5
    assert sorted(p.name for p in project.iterdir()) == before
    if user_depot_mtime is not None:
        assert user_depot.stat().st_mtime_ns == user_depot_mtime
