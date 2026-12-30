"""Container tools: Apptainer, Docker and Podman images (#67)."""

from __future__ import annotations

import json
import os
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
from app.models.job import Job, JobEvent, JobInput
from app.models.tool import Tool
from app.runners.container import ContainerRunner
from app.runners.registry import runner_for
from app.schemas.tool import ToolCreate
from app.services import job_service, tool_service

_n = count()
IMAGE = "docker.io/library/alpine:latest"
DIGEST = "sha256:" + "ab" * 32


@pytest.fixture
def worker(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path}/ct.db"
    monkeypatch.setattr(settings, "database_url", url)
    monkeypatch.setattr(settings, "artifact_storage_root", str(tmp_path / "storage"))
    monkeypatch.setattr(settings, "container_engine", "auto")
    monkeypatch.setattr(settings, "container_options", "")
    from app import storage

    storage.get_storage.cache_clear()
    engine = create_engine_for(url)
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()
    storage.get_storage.cache_clear()


class Engines:
    """Fake apptainer, docker and podman commands on a PATH of their own."""

    def __init__(self, root: Path):
        self.bin = root / "fake-engines"
        self.bin.mkdir()
        self.calls = root / "engine-calls.jsonl"
        self.state = root / "engine-state"
        self.state.mkdir()

    def install(self, *names: str) -> None:
        for name in names:
            path = self.bin / name
            path.write_text(_FAKE.format(python=sys.executable, calls=str(self.calls),
                                         state=str(self.state), digest=DIGEST))  # fmt: skip
            path.chmod(0o755)

    def absent(self) -> None:
        """The image is not on the machine until it is pulled."""
        (self.state / "absent").touch()

    def fail_pull(self) -> None:
        (self.state / "pull-fails").touch()

    def slow(self) -> None:
        (self.state / "slow").touch()

    def log(self) -> list[list[str]]:
        if not self.calls.exists():
            return []
        return [json.loads(line) for line in self.calls.read_text().splitlines()]

    def runs(self) -> list[list[str]]:
        return [c for c in self.log() if c[1] in ("run", "exec")]


_FAKE = """#!{python}
import json, os, pathlib, sys, time
name = pathlib.Path(sys.argv[0]).name
args = sys.argv[1:]
open({calls!r}, "a").write(json.dumps([name, *args]) + "\\n")
state = pathlib.Path({state!r})
if args[:1] == ["--version"]:
    print(name + " version 9.9"); sys.exit(0)
if args[:2] == ["image", "inspect"]:
    if (state / "absent").exists():
        print("Error: no such image", file=sys.stderr); sys.exit(1)
    print(json.dumps({{"Id": "sha256:" + "cd" * 32, "RepoDigests": ["alpine@{digest}"]}}))
    sys.exit(0)
if args[:1] == ["pull"]:
    if (state / "pull-fails").exists():
        print("Error: manifest unknown", file=sys.stderr); sys.exit(1)
    (state / "absent").unlink(missing_ok=True); sys.exit(0)
if args[:1] == ["kill"]:
    sys.exit(0)
if args[:1] in (["run"], ["exec"]):
    if (state / "slow").exists():
        time.sleep(30)
    flag = "--bind" if name == "apptainer" else "-v"
    host = args[args.index(flag) + 1].split(":")[0]
    (pathlib.Path(host) / "out.txt").write_text(" ".join(args))
    print("ran")
    sys.exit(0)
print("unexpected: " + " ".join(args), file=sys.stderr); sys.exit(2)
"""


@pytest.fixture
def engines(tmp_path, monkeypatch) -> Engines:
    fakes = Engines(tmp_path)
    # Only the fakes: /usr/bin may hold the real podman or docker.
    monkeypatch.setenv("PATH", str(fakes.bin))
    return fakes


def _run(engine, inputs=None, timeout=None, **tool) -> str:
    from app.workers import run_batch

    slug = f"ct-{next(_n)}"
    tool.setdefault("runtime_type", "container")
    tool.setdefault("install_mode", "container")
    tool.setdefault("source_reference", IMAGE)
    tool.setdefault("artifact_rules_json", {"patterns": ["*.txt"]})
    with Session(engine) as db:
        tool_service.create_tool(db, ToolCreate(slug=slug, name="C", version="1", **tool))
        job_id = job_service.submit_job(
            db,
            slug,
            input_json=inputs if inputs is not None else {"word": "hi there"},
            timeout_seconds=timeout,
        ).id
    run_batch(batch_size=1, max_workers=1)
    return job_id


def _job(engine, job_id) -> Job:
    with Session(engine) as db:
        job = db.get(Job, job_id)
        db.expunge(job)
        return job


# ── Choosing the engine ─────────────────────────────────────────────────────


def test_container_has_its_runner_for_any_label():
    for label in ("container", "python", "fortran"):
        tool = Tool(runtime_type=label, install_mode="container")
        assert type(runner_for(tool)) is ContainerRunner


@pytest.mark.parametrize(
    ("installed", "expected"),
    [(("apptainer", "podman", "docker"), "apptainer"), (("podman", "docker"), "podman"),
     (("docker",), "docker")],
)  # fmt: skip
def test_auto_picks_the_first_engine_installed(engines, installed, expected):
    engines.install(*installed)
    assert ContainerRunner.engine(Tool(install_mode="container")) == expected


def test_the_setting_and_the_tool_choose_the_engine(engines, monkeypatch):
    engines.install("apptainer", "podman", "docker")
    monkeypatch.setattr(settings, "container_engine", "docker")
    assert ContainerRunner.engine(Tool(install_mode="container")) == "docker"
    tool = Tool(install_mode="container", resource_defaults_json={"container_engine": "podman"})
    assert ContainerRunner.engine(tool) == "podman"


def test_no_engine_says_so(worker, engines):
    job = _job(worker, _run(worker))
    assert job.status == "failed"
    assert "No container engine" in job.failure_reason


def test_an_unknown_engine_is_refused(worker, engines):
    engines.install("docker")
    job = _job(worker, _run(worker, resource_defaults_json={"container_engine": "lxc"}))
    assert job.status == "failed"
    assert "lxc" in job.failure_reason


# ── The commands ────────────────────────────────────────────────────────────


def _command(tool: Tool, inputs: dict, workdir: Path) -> list[str]:
    return ContainerRunner().render_command(tool, JobInput(input_json=inputs), workdir)


def test_the_docker_command(engines, tmp_path, monkeypatch):
    engines.install("docker")
    monkeypatch.setattr(settings, "job_memory_limit_mb", 2048)
    workdir = tmp_path / "wd-1"
    template = "sh -c 'echo ${word} > ${workdir}/out.txt' ${word}"
    tool = Tool(install_mode="container", source_reference=IMAGE,
                default_command_template=template)  # fmt: skip
    cmd = _command(tool, {"word": "hi there"}, workdir)
    assert cmd == [
        str(engines.bin / "docker"), "run", "--rm", "--name", "job-wd-1",
        "--network", "none", "--user", f"{os.getuid()}:{os.getgid()}", "--memory", "2048m",
        "-v", f"{workdir}:/work:Z", "-w", "/work", "-e", "TMPDIR=/work/tmp",
        IMAGE, "sh", "-c", "echo hi there > /work/out.txt", "hi there",
    ]  # fmt: skip


def test_the_podman_command_keeps_the_users_id(engines, tmp_path):
    engines.install("podman")
    tool = Tool(install_mode="container", source_reference=IMAGE,
                resource_defaults_json={"memory_mb": 512, "network": True})  # fmt: skip
    cmd = _command(tool, {"n": 3}, tmp_path / "wd-2")
    assert cmd[:4] == [str(engines.bin / "podman"), "run", "--rm", "--name"]
    assert "--network" not in cmd  # the tool asked for the network
    assert ("--userns=keep-id" in cmd) == (os.geteuid() != 0)
    assert cmd[cmd.index("--memory") + 1] == "512m"
    assert cmd[-3:] == [IMAGE, "--n", "3"]  # no template: the inputs as options


def test_the_apptainer_command(engines, tmp_path):
    engines.install("apptainer")
    sif = tmp_path / "tool.sif"
    sif.write_bytes(b"SIF")
    tool = Tool(install_mode="container", source_reference=str(sif),
                default_command_template="/opt/tool --in ${word}")  # fmt: skip
    cmd = _command(tool, {"word": "a b"}, tmp_path / "wd-3")
    assert cmd == [
        str(engines.bin / "apptainer"), "exec", "--containall", "--net", "--network", "none",
        "--bind", f"{tmp_path / 'wd-3'}:/work", "--pwd", "/work", "--env", "TMPDIR=/work/tmp",
        str(sif), "/opt/tool", "--in", "a b",
    ]  # fmt: skip


def test_container_options_are_added(engines, tmp_path, monkeypatch):
    engines.install("docker")
    monkeypatch.setattr(settings, "container_options", "--cpus 2 --security-opt no-new-privileges")
    cmd = _command(Tool(install_mode="container", source_reference=IMAGE), {}, tmp_path / "w")
    assert cmd[cmd.index(IMAGE) - 4 : cmd.index(IMAGE)] == [
        "--cpus",
        "2",
        "--security-opt",
        "no-new-privileges",
    ]


# ── Through the worker ──────────────────────────────────────────────────────


def test_a_job_runs_and_records_the_image_digest(worker, engines):
    engines.install("docker")
    job_id = _run(worker, default_command_template="echo ${word}")
    job = _job(worker, job_id)
    assert job.status == "succeeded", job.failure_reason
    assert (Path(job.working_directory) / "out.txt").exists()
    with Session(worker) as db:
        env = db.query(JobEvent).filter_by(job_id=job_id, event_type="env.resolved").one()
    assert env.payload_json["manager"] == "docker"
    assert env.payload_json["image"] == IMAGE
    assert env.payload_json["image_digest"] == DIGEST
    assert env.payload_json["image_id"] == "sha256:" + "cd" * 32


def test_a_missing_image_is_pulled_first(worker, engines):
    engines.install("podman")
    engines.absent()
    job = _job(worker, _run(worker))
    assert job.status == "succeeded", job.failure_reason
    assert ["podman", "pull", IMAGE] in engines.log()


def test_a_failed_pull_gives_its_error(worker, engines):
    engines.install("docker")
    engines.absent()
    engines.fail_pull()
    job = _job(worker, _run(worker))
    assert job.status == "failed"
    assert "pull" in job.failure_reason and "manifest unknown" in job.failure_reason
    assert engines.runs() == []


def test_a_missing_sif_file_says_so(worker, engines, tmp_path):
    engines.install("apptainer")
    job = _job(worker, _run(worker, source_reference=str(tmp_path / "missing.sif")))
    assert job.status == "failed"
    assert "missing.sif" in job.failure_reason


def test_apptainer_records_the_sif_files_hash(worker, engines, tmp_path):
    import hashlib

    engines.install("apptainer")
    sif = tmp_path / "tool.sif"
    sif.write_bytes(b"SIF image")
    job_id = _run(worker, source_reference=str(sif))
    assert _job(worker, job_id).status == "succeeded"
    with Session(worker) as db:
        env = db.query(JobEvent).filter_by(job_id=job_id, event_type="env.resolved").one()
    assert env.payload_json["image_digest"] == "sha256:" + hashlib.sha256(b"SIF image").hexdigest()


def test_a_timed_out_job_kills_its_container(worker, engines):
    engines.install("docker")
    engines.slow()
    job_id = _run(worker, timeout=2)
    job = _job(worker, job_id)
    assert job.status == "timed_out"
    assert ["docker", "kill", f"job-{job.id}"] in engines.log()


def test_the_ro_crate_names_the_image(worker, engines):
    from app.services import ro_crate

    engines.install("docker")
    job_id = _run(worker)
    import zipfile

    with Session(worker) as db:
        crate = zipfile.ZipFile(ro_crate.build(db, db.get(Job, job_id)))
    graph = json.loads(crate.read("ro-crate-metadata.json"))["@graph"]
    environment = next(e for e in graph if e["@id"] == "#environment")
    assert environment["identifier"] == DIGEST
    assert IMAGE in environment["name"]


# ── Real engines ────────────────────────────────────────────────────────────


def _image_present(engine: str) -> bool:
    if shutil.which(engine) is None:
        return False
    probe = subprocess.run([engine, "image", "inspect", IMAGE], capture_output=True, check=False)
    return probe.returncode == 0 or bool(os.environ.get("CI"))


@pytest.mark.parametrize("engine", ["docker", "podman"])
def test_a_real_container_writes_into_the_job_folder(worker, engine):
    if not _image_present(engine):
        pytest.skip(f"{engine} with {IMAGE} is not available")
    job_id = _run(
        worker, {"word": "hello world"},
        default_command_template="sh -c 'echo ${word} > out.txt; id -u >> out.txt'",
        resource_defaults_json={"container_engine": engine},
    )  # fmt: skip
    job = _job(worker, job_id)
    assert job.status == "succeeded", job.failure_reason
    out = Path(job.working_directory) / "out.txt"
    assert out.read_text().splitlines()[0] == "hello world"
    assert out.stat().st_uid == os.getuid()  # written as the worker's user


@pytest.mark.parametrize("engine", ["docker", "podman"])
def test_a_real_timed_out_container_is_killed(worker, engine):
    if not _image_present(engine):
        pytest.skip(f"{engine} with {IMAGE} is not available")
    job_id = _run(
        worker, {}, timeout=3, default_command_template="sleep 60",
        resource_defaults_json={"container_engine": engine},
    )  # fmt: skip
    job = _job(worker, job_id)
    assert job.status == "timed_out"
    # --rm removes the killed container shortly after the kill.
    import time

    for _ in range(30):
        listed = subprocess.run(
            [engine, "ps", "-a", "--filter", f"name=job-{job.id}", "--format", "{{.Names}}"],
            capture_output=True, text=True, check=True,
        ).stdout.strip()  # fmt: skip
        if not listed:
            break
        time.sleep(0.5)
    assert listed == ""
