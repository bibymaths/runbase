"""The env-script runner: a script inside a pixi or uv environment (#31).

uv runs for real on tools/examples/python-env-script (skipped without uv);
pixi is a fake on PATH that records its arguments and runs the script with
this Python.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import create_engine_for
from app.models.artifact import Artifact
from app.models.base import Base
from app.models.job import Job, JobEvent, JobInput
from app.models.tool import Tool
from app.runners.env_script import EnvScriptError, EnvScriptRunner
from app.runners.registry import get_runner, runner_for
from app.schemas.tool import ToolCreate
from app.services import job_service, tool_service

EXAMPLE = Path(__file__).resolve().parents[3] / "tools" / "examples" / "python-env-script"


def _tool(source: Path, entrypoint="summarise.py", template=None, env=None) -> Tool:
    return Tool(
        slug="t",
        name="T",
        runtime_type="python",
        install_mode="env-script",
        source_reference=str(source),
        entrypoint=entrypoint,
        package_name=env,
        default_command_template=template,
    )


def _input(values: dict) -> JobInput:
    return JobInput(input_json=values)


@pytest.fixture
def uv_project(tmp_path) -> Path:
    project = tmp_path / "uvproj"
    shutil.copytree(EXAMPLE, project, ignore=shutil.ignore_patterns(".venv", "*.json"))
    return project


@pytest.fixture
def pixi_project(tmp_path) -> Path:
    project = tmp_path / "pixiproj"
    project.mkdir()
    (project / "pixi.toml").write_text('[workspace]\nname = "p"\nchannels = []\nplatforms = []\n')
    (project / "pixi.lock").write_text("version: 6\n")
    shutil.copy(EXAMPLE / "summarise.py", project / "summarise.py")
    return project


# ── The command ─────────────────────────────────────────────────────────────


def test_uv_project_command(uv_project, tmp_path):
    cmd = EnvScriptRunner().render_command(
        _tool(uv_project), _input({"values": "1,2", "label": "x"}), tmp_path
    )
    assert cmd[:6] == ["uv", "run", "--project", str(uv_project), "--frozen", "python"]
    assert cmd[6] == str(uv_project / "summarise.py")
    assert cmd[7:] == ["--values", "1,2", "--label", "x"]


def test_pixi_project_command_with_its_environment(pixi_project, tmp_path):
    cmd = EnvScriptRunner().render_command(
        _tool(pixi_project, env="analysis"), _input({"values": "1"}), tmp_path
    )
    assert cmd == [
        "pixi",
        "run",
        "--manifest-path",
        str(pixi_project / "pixi.toml"),
        "--frozen",
        "-e",
        "analysis",
        "python",
        str(pixi_project / "summarise.py"),
        "--values",
        "1",
    ]


def test_pixi_environment_defaults_to_default(pixi_project, tmp_path):
    cmd = EnvScriptRunner().render_command(_tool(pixi_project), _input({}), tmp_path)
    assert cmd[cmd.index("-e") + 1] == "default"


def test_a_template_gives_the_arguments(uv_project, tmp_path):
    tool = _tool(uv_project, template="--values ${values} --label ${workdir}/x")
    cmd = EnvScriptRunner().render_command(tool, _input({"values": "3,4"}), tmp_path)
    assert cmd[7:] == ["--values", "3,4", "--label", f"{tmp_path}/x"]


@pytest.mark.parametrize(
    ("value", "args"),
    [
        (True, ["--flag"]),
        (False, []),
        (None, []),
        (3, ["--flag", "3"]),
        ([1, 2], ["--flag", "1", "--flag", "2"]),
    ],
)
def test_inputs_become_options(uv_project, tmp_path, value, args):
    cmd = EnvScriptRunner().render_command(_tool(uv_project), _input({"flag": value}), tmp_path)
    assert cmd[7:] == args


@pytest.mark.parametrize(
    ("problem", "message"),
    [
        ("no_dir", "does not exist"),
        ("no_env", "pixi.toml or a pyproject.toml"),
        ("no_lock", "lock file"),
        ("no_script", "summarise.py"),
        ("escape", "inside the project"),
    ],
)
def test_bad_projects_are_refused_with_a_reason(uv_project, tmp_path, problem, message):
    tool = _tool(uv_project)
    if problem == "no_dir":
        tool.source_reference = str(tmp_path / "missing")
    elif problem == "no_env":
        (uv_project / "pyproject.toml").unlink()
    elif problem == "no_lock":
        (uv_project / "uv.lock").unlink()
    elif problem == "no_script":
        (uv_project / "summarise.py").unlink()
    elif problem == "escape":
        tool.entrypoint = "../../etc/passwd"
    with pytest.raises(EnvScriptError, match=message):
        EnvScriptRunner().render_command(tool, _input({}), tmp_path)


def test_the_lock_file_is_hashed(uv_project):
    info = EnvScriptRunner.environment(_tool(uv_project))
    digest = hashlib.sha256((uv_project / "uv.lock").read_bytes()).hexdigest()
    assert info == {
        "manager": "uv",
        "interpreter": "python",
        "environment": None,
        "project": str(uv_project),
        "lock_file": "uv.lock",
        "lock_sha256": digest,
    }


# ── The worker picks it ─────────────────────────────────────────────────────


def test_the_registry_knows_it():
    assert isinstance(get_runner("python", "env-script"), EnvScriptRunner)
    assert type(runner_for(Tool(runtime_type="python", install_mode="env-script"))) is (
        EnvScriptRunner
    )


def test_unknown_combinations_fall_back_to_the_local_runner():
    from app.runners.local_runner import LocalRunner

    assert type(runner_for(Tool(runtime_type="r", install_mode="cran"))) is LocalRunner


# ── End to end, through the worker ──────────────────────────────────────────


@pytest.fixture
def worker_db(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path}/env.db"
    monkeypatch.setattr(settings, "database_url", url)
    monkeypatch.setattr(settings, "artifact_storage_root", str(tmp_path / "storage"))
    from app import storage

    storage.get_storage.cache_clear()
    engine = create_engine_for(url)
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()
    storage.get_storage.cache_clear()


def _run_job(engine, project: Path, inputs: dict, env: str | None = None) -> str:
    from app.workers import run_batch

    with Session(engine) as db:
        tool_service.create_tool(
            db,
            ToolCreate(
                slug="summarise",
                name="Summarise",
                runtime_type="python",
                install_mode="env-script",
                source_reference=str(project),
                entrypoint="summarise.py",
                package_name=env,
                artifact_rules_json={"patterns": ["*.json"]},
            ),
        )
        job_id = job_service.submit_job(db, "summarise", input_json=inputs).id
    run_batch(batch_size=1, max_workers=1)
    return job_id


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv is not installed")
def test_a_uv_job_runs_and_records_its_environment(worker_db, uv_project):
    job_id = _run_job(worker_db, uv_project, {"values": "1,2,6", "label": "demo"})
    with Session(worker_db) as db:
        job = db.get(Job, job_id)
        assert job.status == "succeeded", job.failure_reason
        logs = "".join(log.content or "" for log in job.logs)
        assert "demo: n=3 mean=3.000" in logs
        (art,) = db.query(Artifact).filter_by(job_id=job_id).all()
        assert art.file_name == "summary.json"
        event = db.query(JobEvent).filter_by(job_id=job_id, event_type="env.resolved").one()
        assert event.payload_json["manager"] == "uv"
        assert (
            event.payload_json["lock_sha256"]
            == hashlib.sha256((uv_project / "uv.lock").read_bytes()).hexdigest()
        )
        assert job.result.summary_json["environment"]["lock_file"] == "uv.lock"


def test_a_pixi_job_runs_with_its_environment(worker_db, pixi_project, tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    calls = tmp_path / "pixi-calls.json"
    (bin_dir / "pixi").write_text(
        f"#!{sys.executable}\n"
        "import json, subprocess, sys\n"
        f"open({str(calls)!r}, 'w').write(json.dumps(sys.argv[1:]))\n"
        "args = sys.argv[sys.argv.index('python') + 1:]\n"
        f"sys.exit(subprocess.run([{sys.executable!r}, *args]).returncode)\n"
    )
    (bin_dir / "pixi").chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}:/usr/bin:/bin")
    job_id = _run_job(worker_db, pixi_project, {"values": "2,4"}, env="analysis")
    with Session(worker_db) as db:
        job = db.get(Job, job_id)
        assert job.status == "succeeded", job.failure_reason
        summary = db.query(Artifact).filter_by(job_id=job_id).one()
        assert summary.file_name == "summary.json"
    args = json.loads(calls.read_text())
    assert args[:6] == [
        "run",
        "--manifest-path",
        str(pixi_project / "pixi.toml"),
        "--frozen",
        "-e",
        "analysis",
    ]


def test_a_bad_project_fails_the_job_with_the_reason(worker_db, tmp_path):
    job_id = _run_job(worker_db, tmp_path / "nowhere", {"values": "1"})
    with Session(worker_db) as db:
        job = db.get(Job, job_id)
        assert job.status == "failed"
        assert "does not exist" in job.failure_reason


def test_a_relative_project_is_found_from_the_repository_root(tmp_path):
    tool = _tool(Path("tools/examples/python-env-script"))
    cmd = EnvScriptRunner().render_command(tool, _input({"values": "1"}), tmp_path)
    assert cmd[3] == str(EXAMPLE)


def test_the_example_registration_runs_from_the_repository():
    data = json.loads((EXAMPLE / "tool.json").read_text())
    tool = _tool(Path(data["source_reference"]), entrypoint=data["entrypoint"])
    assert EnvScriptRunner.environment(tool)["lock_file"] == "uv.lock"


# ── Interpreters (#62) ──────────────────────────────────────────────────────


@pytest.mark.parametrize("interpreter", ["Rscript", "julia", "python"])
def test_pixi_runs_the_tools_interpreter(pixi_project, tmp_path, interpreter):
    tool = _tool(pixi_project, env="analysis")
    tool.interpreter = interpreter
    cmd = EnvScriptRunner().render_command(tool, _input({"values": "1"}), tmp_path)
    assert cmd[cmd.index("analysis") + 1] == interpreter
    assert EnvScriptRunner.environment(tool)["interpreter"] == interpreter


def test_uv_runs_python_only(uv_project, tmp_path):
    tool = _tool(uv_project)
    tool.interpreter = "Rscript"
    with pytest.raises(EnvScriptError, match="uv projects run python"):
        EnvScriptRunner().render_command(tool, _input({}), tmp_path)


def test_an_unknown_interpreter_is_refused_on_registration(client):
    r = client.post(
        "/tools",
        json={
            "slug": "interp-perl",
            "name": "I",
            "runtime_type": "r",
            "install_mode": "env-script",
            "interpreter": "perl",
        },
    )
    assert r.status_code == 422


def test_a_pixi_r_script_runs_through_the_worker(worker_db, pixi_project, tmp_path, monkeypatch):
    """pixi with interpreter Rscript: the fake pixi runs the R script with real R if it
    is installed, else checks the arguments only."""
    import shutil as sh

    (pixi_project / "summarise.R").write_text(
        "args <- commandArgs(trailingOnly = TRUE)\n"
        'values <- as.numeric(strsplit(args[which(args == "--values") + 1], ",")[[1]])\n'
        'writeLines(sprintf(\'{"mean": %s}\', mean(values)), "summary.json")\n'
        'cat("mean", mean(values), "\\n")\n'
    )
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    calls = tmp_path / "pixi-calls.json"
    rscript = sh.which("Rscript")
    (bin_dir / "pixi").write_text(
        f"#!{sys.executable}\n"
        "import json, subprocess, sys\n"
        f"open({str(calls)!r}, 'w').write(json.dumps(sys.argv[1:]))\n"
        "i = sys.argv.index('analysis') + 1\n"
        f"rscript = {rscript!r}\n"
        "if rscript:\n"
        "    sys.exit(subprocess.run([rscript, *sys.argv[i + 1:]]).returncode)\n"
        "open('summary.json', 'w').write('{\"mean\": 3}')\n"
    )
    (bin_dir / "pixi").chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}:/usr/bin:/bin")
    from app.workers import run_batch

    with Session(worker_db) as db:
        tool_service.create_tool(
            db,
            ToolCreate(
                slug="r-mean",
                name="R mean",
                runtime_type="r",
                install_mode="env-script",
                source_reference=str(pixi_project),
                entrypoint="summarise.R",
                package_name="analysis",
                interpreter="Rscript",
                artifact_rules_json={"patterns": ["*.json"]},
            ),
        )
        job_id = job_service.submit_job(db, "r-mean", input_json={"values": "2,4"}).id
    run_batch(batch_size=1, max_workers=1)
    with Session(worker_db) as db:
        job = db.get(Job, job_id)
        assert job.status == "succeeded", job.failure_reason
        summary = Path(job.working_directory) / "summary.json"
        assert json.loads(summary.read_text())["mean"] == 3
    assert json.loads(calls.read_text())[5:7] == ["analysis", "Rscript"]


@pytest.mark.parametrize("label", ["r", "julia", "python"])
def test_env_script_works_for_any_language_label(label):
    tool = Tool(runtime_type=label, install_mode="env-script")
    assert type(runner_for(tool)) is EnvScriptRunner
