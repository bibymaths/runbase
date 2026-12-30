"""The SLURM scheduler submits, polls and cancels jobs (#28).

No cluster is needed: fake sbatch, squeue, sacct and scancel commands
(tests/fake_slurm/_fake.py) go first on PATH. The fake sbatch really runs the
batch script, so the script itself is tested too.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from app.core.config import settings
from app.models.artifact import Artifact
from app.models.job import Job, JobEvent, JobLog
from app.models.tool import Tool
from app.schedulers.slurm_adapter import SlurmAdapter, map_state
from app.services import job_service
from tests.conftest import _SessionLocal

FAKE = Path(__file__).parent / "fake_slurm" / "_fake.py"


@pytest.fixture
def slurm(tmp_path, monkeypatch):
    """Fake SLURM commands on PATH; returns a helper to read and set their state."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for cmd in ("sbatch", "squeue", "sacct", "scancel"):
        path = bin_dir / cmd
        path.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{FAKE}" {cmd} "$@"\n')
        path.chmod(0o755)
    state_dir = tmp_path / "slurm"
    state_dir.mkdir()
    monkeypatch.setenv("PATH", f"{bin_dir}:/usr/bin:/bin")
    monkeypatch.setenv("FAKE_SLURM_DIR", str(state_dir))
    monkeypatch.setenv("FAKE_SLURM_MODE", "run")
    monkeypatch.setattr(settings, "artifact_storage_root", str(tmp_path / "storage"))
    for key in ("partition", "account", "qos", "time", "mem", "cpus_per_task"):
        monkeypatch.setattr(settings, f"slurm_{key}", "")
    # The adapter submits every pending job and follows every SLURM job: set
    # aside other tests' leftovers. (Each test's fake starts its ids at 1001,
    # so earlier tests' jobs would share them; a real cluster's ids are unique.)
    db = _SessionLocal()
    db.query(Job).filter(Job.status == "pending").update({"status": "cancelled"})
    db.query(Job).filter(Job.scheduler_name == "slurm").update(
        {"scheduler_name": "slurm-earlier-test"}
    )
    db.commit()
    db.close()

    class Fake:
        dir = state_dir

        def mode(self, mode: str) -> None:
            monkeypatch.setenv("FAKE_SLURM_MODE", mode)

        def calls(self) -> list[str]:
            log = state_dir / "calls.log"
            return log.read_text().splitlines() if log.exists() else []

        def set_state(self, job_id: str, state: str, exit_code: str = "0:0") -> None:
            path = state_dir / "state.json"
            data = json.loads(path.read_text())
            data[job_id] = {"state": state, "exit": exit_code}
            path.write_text(json.dumps(data))

    return Fake()


@pytest.fixture
def db():
    session = _SessionLocal()
    yield session
    session.close()


@pytest.fixture
def adapter():
    return SlurmAdapter(session_factory=_SessionLocal)


_n = iter(range(10_000))


def _job(db, command: str, resources: dict | None = None, timeout: int | None = None) -> Job:
    n = next(_n)
    tool = Tool(
        slug=f"slurm-tool-{n}",
        name="S",
        runtime_type="python",
        install_mode="pypi",
        default_command_template=command,
        artifact_rules_json={"patterns": ["*.txt"]},
        resource_defaults_json=resources,
    )
    db.add(tool)
    db.commit()
    return job_service.submit_job(
        db, tool.slug, input_json={"name": "slurm"}, timeout_seconds=timeout
    )


def _reload(db, job: Job) -> Job:
    db.expire_all()
    return db.get(Job, job.id)


# ── States ──────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("slurm_state", "status"),
    [
        ("PENDING", "queued"),
        ("CONFIGURING", "queued"),
        ("REQUEUED", "queued"),
        ("RUNNING", "running"),
        ("COMPLETING", "running"),
        ("COMPLETED", "succeeded"),
        ("FAILED", "failed"),
        ("OUT_OF_MEMORY", "failed"),
        ("NODE_FAIL", "failed"),
        ("TIMEOUT", "timed_out"),
        ("CANCELLED", "cancelled"),
        ("CANCELLED by 1000", "cancelled"),
        ("SOMETHING_NEW", None),
    ],
)
def test_slurm_states_map_to_job_states(slurm_state, status):
    assert map_state(slurm_state) == status


# ── Submit ──────────────────────────────────────────────────────────────────


def test_submit_writes_the_batch_script_and_stores_the_slurm_id(slurm, adapter, db, monkeypatch):
    slurm.mode("pending")
    monkeypatch.setattr(settings, "slurm_account", "proj42")
    monkeypatch.setattr(settings, "slurm_partition", "short")
    job = _job(
        db,
        "python3 -c \"print('hi ${name}')\"",
        resources={"memory_mb": 2048, "cpu": 4, "qos": "fast"},
        timeout=600,
    )
    adapter.poll()
    job = _reload(db, job)
    assert job.status == "queued"
    assert job.scheduler_name == "slurm" and job.scheduler_job_id == "1001"
    assert any(c.startswith("sbatch --parsable ") for c in slurm.calls())
    script = (Path(job.working_directory) / ".slurm" / "job.sbatch").read_text()
    assert script.startswith("#!/bin/bash\n")
    for line in (
        f"#SBATCH --job-name=runbase-{job.public_id}",
        f"#SBATCH --chdir={job.working_directory}",
        "#SBATCH --account=proj42",  # from the settings
        "#SBATCH --partition=short",
        "#SBATCH --qos=fast",  # from the tool
        "#SBATCH --mem=2048M",
        "#SBATCH --cpus-per-task=4",
        "#SBATCH --time=10",  # the job's timeout, in minutes
    ):
        assert line in script, line
    assert "python3 -c 'print('\"'\"'hi slurm'\"'\"')'" in script


def test_options_left_empty_are_left_to_the_cluster(slurm, adapter, db):
    slurm.mode("pending")
    job = _job(db, "true")
    adapter.poll()
    script = (Path(_reload(db, job).working_directory) / ".slurm" / "job.sbatch").read_text()
    for option in ("--account", "--partition", "--qos", "--mem", "--cpus-per-task"):
        assert option not in script, option
    # The job's timeout always bounds the run: DEFAULT_JOB_TIMEOUT here.
    assert f"#SBATCH --time={settings.default_job_timeout // 60}" in script


# ── Poll ────────────────────────────────────────────────────────────────────


def test_a_job_runs_to_success_with_logs_and_artifacts(slurm, adapter, db):
    job = _job(db, "python3 -c \"print('hello ${name}'); open('out.txt', 'w').write('x')\"")
    adapter.poll()  # submits; the fake sbatch runs it at once
    adapter.poll()  # sacct: COMPLETED
    job = _reload(db, job)
    assert job.status == "succeeded", job.failure_reason
    assert job.exit_code == 0
    logs = "".join(log.content or "" for log in db.query(JobLog).filter_by(job_id=job.id))
    assert "hello slurm" in logs
    names = {a.file_name for a in db.query(Artifact).filter_by(job_id=job.id)}
    assert names == {"out.txt"}  # not the batch script or SLURM's own files
    assert job.result.completed_successfully is True


def test_a_failing_job_keeps_its_exit_code(slurm, adapter, db):
    job = _job(db, "python3 -c \"import sys; print('oops', file=sys.stderr); sys.exit(3)\"")
    adapter.poll()
    adapter.poll()
    job = _reload(db, job)
    assert job.status == "failed" and job.exit_code == 3
    stderr = [
        log.content for log in db.query(JobLog).filter_by(job_id=job.id, stream_type="stderr")
    ]
    assert "oops" in "".join(stderr)


def test_pending_then_running_then_timed_out(slurm, adapter, db):
    slurm.mode("pending")
    job = _job(db, "true")
    adapter.poll()
    assert _reload(db, job).status == "queued"
    slurm.set_state("1001", "RUNNING")
    adapter.poll()
    assert _reload(db, job).status == "running"
    slurm.set_state("1001", "TIMEOUT", "0:15")
    adapter.poll()
    assert _reload(db, job).status == "timed_out"


def test_a_job_that_finished_between_polls_still_passes_through_running(slurm, adapter, db):
    slurm.mode("pending")
    job = _job(db, "true")
    adapter.poll()
    slurm.set_state("1001", "COMPLETED")
    adapter.poll()
    job = _reload(db, job)
    assert job.status == "succeeded" and job.started_at is not None


# ── Cancel ──────────────────────────────────────────────────────────────────


def test_cancelling_in_the_api_runs_scancel_once(slurm, adapter, db):
    slurm.mode("pending")
    job = _job(db, "true")
    adapter.poll()
    job_service.cancel_job(db, job.public_id, reason="not needed")
    adapter.poll()
    adapter.poll()
    assert slurm.calls().count("scancel 1001") == 1
    assert _reload(db, job).status == "cancelled"


def test_cancel_method_runs_scancel(slurm, adapter, db):
    slurm.mode("pending")
    job = _job(db, "true")
    adapter.poll()
    adapter.cancel(job.id)
    assert "scancel 1001" in slurm.calls()


# ── Errors ──────────────────────────────────────────────────────────────────


def test_a_refused_submission_fails_the_job(slurm, adapter, db):
    slurm.mode("fail")
    job = _job(db, "true")
    adapter.poll()
    job = _reload(db, job)
    assert job.status == "failed"
    assert "Invalid account" in job.failure_reason


def test_an_unreachable_controller_leaves_jobs_alone(slurm, adapter, db):
    slurm.mode("pending")
    queued = _job(db, "true")
    adapter.poll()
    slurm.mode("down")
    waiting = _job(db, "true")
    adapter.poll()  # must not raise
    assert _reload(db, queued).status == "queued"
    assert _reload(db, waiting).status == "pending"  # submitted on a later poll
    events = db.query(JobEvent).filter_by(job_id=waiting.id, event_type="slurm.unreachable")
    assert events.count() == 1
    slurm.mode("pending")
    adapter.poll()
    assert _reload(db, waiting).status == "queued"


def test_no_slurm_commands_leaves_jobs_pending(slurm, adapter, db, monkeypatch):
    monkeypatch.setenv("PATH", "/nonexistent")
    job = _job(db, "true")
    adapter.poll()
    assert _reload(db, job).status == "pending"


# ── The worker ──────────────────────────────────────────────────────────────


def test_the_worker_uses_slurm_when_configured(monkeypatch):
    from app.schedulers.local_scheduler import LocalScheduler
    from app.workers import build_scheduler

    monkeypatch.setattr(settings, "scheduler", "slurm")
    assert isinstance(build_scheduler("sqlite://", max_workers=1), SlurmAdapter)
    monkeypatch.setattr(settings, "scheduler", "local")
    local = build_scheduler("sqlite://", max_workers=1)
    assert isinstance(local, LocalScheduler)
    local.shutdown(wait=False)


def test_heartbeat_reports_the_scheduler(adapter):
    assert adapter.heartbeat()["scheduler"] == "slurm"


def test_a_finished_slurm_job_calls_the_after_job_hooks(slurm, adapter, db, monkeypatch):
    from tests import test_hooks

    monkeypatch.setattr(settings, "after_job_hooks", "tests.test_hooks:record")
    test_hooks.CALLS.clear()
    job = _job(db, "python3 -c \"open('out.txt', 'w').write('x')\"")
    adapter.poll()
    adapter.poll()
    (ctx,) = test_hooks.CALLS
    assert ctx.job["id"] == job.id and ctx.job["scheduler"] == "slurm"
    assert [a["file_name"] for a in ctx.artifacts] == ["out.txt"]
    adapter.poll()  # once per job
    assert len(test_hooks.CALLS) == 1


# ── Runners with set-up, environments and variables (stage 6) ───────────────


def _tool_job(db, **tool) -> Job:
    n = next(_n)
    row = Tool(slug=f"slurm-rt-{n}", name="S", artifact_rules_json={"patterns": ["*.txt"]}, **tool)
    db.add(row)
    db.commit()
    return job_service.submit_job(db, row.slug, input_json={"values": "1,2"})


def test_a_failed_set_up_fails_the_job_with_the_reason(slurm, adapter, db):
    slurm.mode("pending")
    job = _tool_job(db, runtime_type="go", install_mode="executable",
                    executable_path="/nonexistent/program")  # fmt: skip
    adapter.poll()
    job = _reload(db, job)
    assert job.status == "failed"
    assert "/nonexistent/program was not found" in job.failure_reason
    assert not any(c.startswith("sbatch") for c in slurm.calls())


def test_the_runners_variables_are_exported_and_its_environment_recorded(
    slurm, adapter, db, tmp_path, monkeypatch
):
    """An R tool: the restore runs on the worker, R_LIBS goes into the script."""
    slurm.mode("pending")
    project = tmp_path / "rproj"
    project.mkdir()
    (project / "renv.lock").write_text('{"R": {"Version": "4.6.2"}, "Packages": {}}')
    (project / "run.R").write_text("cat(1)\n")
    bin_dir = tmp_path / "rbin"
    bin_dir.mkdir()
    (bin_dir / "Rscript").write_text(
        f"#!{sys.executable}\nimport sys\n"
        "if sys.argv[1:] == ['--version']: print('Rscript (R) version 4.6.2')\n"
    )
    (bin_dir / "Rscript").chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}:{__import__('os').environ['PATH']}")
    job = _tool_job(db, runtime_type="r", install_mode="r-script",
                    source_reference=str(project), entrypoint="run.R")  # fmt: skip
    adapter.poll()
    job = _reload(db, job)
    assert job.status == "queued", job.failure_reason
    script = (Path(job.working_directory) / ".slurm" / "job.sbatch").read_text()
    library = next(line for line in script.splitlines() if line.startswith("export R_LIBS="))
    assert "/builds/" in library
    assert script.index("export R_LIBS=") < script.index(str(project / "run.R"))
    env = db.query(JobEvent).filter_by(job_id=job.id, event_type="env.resolved").one()
    assert env.payload_json["manager"] == "renv"


def test_an_apptainer_image_runs_in_the_batch_job(slurm, adapter, db, tmp_path, monkeypatch):
    slurm.mode("pending")
    sif = tmp_path / "tool.sif"
    sif.write_bytes(b"SIF")
    bin_dir = tmp_path / "abin"
    bin_dir.mkdir()
    (bin_dir / "apptainer").write_text("#!/bin/sh\necho 'apptainer version 1.4.0'\n")
    (bin_dir / "apptainer").chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}:{__import__('os').environ['PATH']}")
    monkeypatch.setattr(settings, "container_engine", "apptainer")
    job = _tool_job(db, runtime_type="container", install_mode="container",
                    source_reference=str(sif),
                    default_command_template="/opt/tool --values ${values}")  # fmt: skip
    adapter.poll()
    job = _reload(db, job)
    assert job.status == "queued", job.failure_reason
    script = (Path(job.working_directory) / ".slurm" / "job.sbatch").read_text()
    command = script.strip().splitlines()[-1]
    assert command.startswith(f"{bin_dir / 'apptainer'} exec --containall")
    assert f"--bind {job.working_directory}:/work" in command
    assert command.endswith(f"{sif} /opt/tool --values 1,2")
    env = db.query(JobEvent).filter_by(job_id=job.id, event_type="env.resolved").one()
    assert env.payload_json["image_digest"].startswith("sha256:")
