"""Generic runtimes: any language's label, and a language-agnostic executable runner (#61)."""

from __future__ import annotations

import stat
from itertools import count

import pytest
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import create_engine_for
from app.models.artifact import Artifact
from app.models.base import Base
from app.models.job import Job
from app.models.tool import Tool
from app.runners.executable import ExecutableRunner
from app.runners.registry import runner_for
from app.schemas.tool import ToolCreate
from app.services import job_service, tool_service

_n = count()


# ── Labels ──────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("label", ["rust", "go", "java", "r", "julia", "fortran", "c++", "shell"])
def test_any_language_label_is_accepted(client, label):
    slug = f"lang-{next(_n)}"
    r = client.post(
        "/tools",
        json={
            "slug": slug,
            "name": label,
            "runtime_type": label,
            "install_mode": "executable",
            "executable_path": "/bin/true",
        },
    )
    assert r.status_code == 201, r.text
    assert r.json()["runtime_type"] == label


@pytest.mark.parametrize("label", ["", "Rust Lang", "RUST", "a" * 21, "rust;rm"])
def test_bad_labels_are_refused(client, label):
    r = client.post(
        "/tools",
        json={
            "slug": f"bad-{next(_n)}",
            "name": "x",
            "runtime_type": label,
            "install_mode": "executable",
        },
    )
    assert r.status_code == 422


def test_python_and_cpp_keep_their_runners():
    from app.runners.cpp_binary import CppBinaryRunner
    from app.runners.python_pypi import PythonPypiRunner

    assert type(runner_for(Tool(runtime_type="python", install_mode="pypi"))) is PythonPypiRunner
    assert type(runner_for(Tool(runtime_type="cpp", install_mode="binary"))) is CppBinaryRunner


@pytest.mark.parametrize("label", ["rust", "go", "java", "python"])
def test_executable_works_for_every_language(label):
    assert type(runner_for(Tool(runtime_type=label, install_mode="executable"))) is (
        ExecutableRunner
    )


# ── Through the worker ──────────────────────────────────────────────────────


@pytest.fixture
def worker(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path}/rt.db"
    monkeypatch.setattr(settings, "database_url", url)
    monkeypatch.setattr(settings, "artifact_storage_root", str(tmp_path / "storage"))
    from app import storage

    storage.get_storage.cache_clear()
    engine = create_engine_for(url)
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()
    storage.get_storage.cache_clear()


def _program(tmp_path, name="greet") -> str:
    """A stand-in for a compiled binary in any language."""
    path = tmp_path / "bin" / name
    path.parent.mkdir(exist_ok=True)
    path.write_text('#!/bin/sh\necho "hello $1" > out.txt\necho "said hello to $1"\n')
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return str(path)


def _run(engine, **tool) -> str:
    from app.workers import run_batch

    slug = f"rt-{next(_n)}"
    with Session(engine) as db:
        tool_service.create_tool(
            db,
            ToolCreate(slug=slug, name="RT", artifact_rules_json={"patterns": ["*.txt"]}, **tool),
        )
        job_id = job_service.submit_job(db, slug, input_json={"who": "world"}).id
    run_batch(batch_size=1, max_workers=1)
    return job_id


def test_a_go_binary_runs_as_itself(worker, tmp_path):
    job_id = _run(
        worker,
        runtime_type="go",
        install_mode="executable",
        executable_path=_program(tmp_path),
        default_command_template="${executable} ${who}",
    )
    with Session(worker) as db:
        job = db.get(Job, job_id)
        assert job.status == "succeeded", job.failure_reason
        assert [a.file_name for a in db.query(Artifact).filter_by(job_id=job_id)] == ["out.txt"]


def test_an_executable_found_on_path(worker, tmp_path, monkeypatch):
    _program(tmp_path, "greet-on-path")
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}:/usr/bin:/bin")
    job_id = _run(
        worker,
        runtime_type="rust",
        install_mode="executable",
        executable_path="greet-on-path",
        default_command_template="${executable} ${who}",
    )
    with Session(worker) as db:
        assert db.get(Job, job_id).status == "succeeded"


def test_without_a_template_the_inputs_become_options(tmp_path):
    from app.models.job import JobInput

    tool = Tool(runtime_type="go", install_mode="executable", executable_path=_program(tmp_path))
    cmd = ExecutableRunner().render_command(
        tool, JobInput(input_json={"who": "x", "loud": True}), tmp_path
    )
    assert cmd == [tool.executable_path, "--who", "x", "--loud"]


@pytest.mark.parametrize(
    ("tool", "words"),
    [
        (
            {
                "runtime_type": "rust",
                "install_mode": "executable",
                "executable_path": "/nonexistent/tool",
            },
            "not found",
        ),
        (
            {
                "runtime_type": "rust",
                "install_mode": "executable",
                "executable_path": "no-such-program-xyz",
            },
            "not found",
        ),
        ({"runtime_type": "rust", "install_mode": "executable"}, "executable_path"),
        # An older runner's set-up error, now with its reason too.
        (
            {"runtime_type": "cpp", "install_mode": "binary", "executable_path": "/nonexistent/wc"},
            "Executable not found",
        ),
    ],
)
def test_set_up_failures_give_their_reason(worker, tool, words):
    job_id = _run(worker, **tool)
    with Session(worker) as db:
        job = db.get(Job, job_id)
        assert job.status == "failed"
        assert words in job.failure_reason
        assert "Unexpected runner error" not in job.failure_reason


def test_get_runner_knows_the_any_language_modes():
    from app.runners.registry import get_runner

    assert isinstance(get_runner("fortran", "executable"), ExecutableRunner)


def test_a_relative_program_is_found_from_the_repository_root(tmp_path):
    from app.runners.executable import resolve
    from tests.test_env_script import EXAMPLE

    program = EXAMPLE.parent / "executable" / "count.sh"
    assert resolve("tools/examples/executable/count.sh") == str(program)
