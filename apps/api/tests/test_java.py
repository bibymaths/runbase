"""Java / JVM tools: a jar, or one built with Maven or Gradle (#64), and the
job memory limit the JVM has to fit in."""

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
from app.models.artifact import Artifact
from app.models.base import Base
from app.models.job import Job, JobEvent, JobInput
from app.models.tool import Tool
from app.runners.jar import JarRunner
from app.runners.registry import runner_for
from app.schemas.tool import ToolCreate
from app.services import job_service, tool_service

EXAMPLE = Path(__file__).resolve().parents[3] / "tools" / "examples" / "java-jar"
_n = count()
needs_jdk = pytest.mark.skipif(
    shutil.which("javac") is None or shutil.which("jar") is None, reason="no JDK installed"
)


@pytest.fixture
def worker(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path}/java.db"
    monkeypatch.setattr(settings, "database_url", url)
    monkeypatch.setattr(settings, "artifact_storage_root", str(tmp_path / "storage"))
    from app import storage

    storage.get_storage.cache_clear()
    engine = create_engine_for(url)
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()
    storage.get_storage.cache_clear()


def _run(engine, inputs=None, **tool) -> str:
    from app.workers import run_batch

    slug = f"jv-{next(_n)}"
    tool.setdefault("runtime_type", "java")
    tool.setdefault("install_mode", "jar")
    tool.setdefault("artifact_rules_json", {"patterns": ["*.json", "*.txt"]})
    with Session(engine) as db:
        tool_service.create_tool(db, ToolCreate(slug=slug, name="J", version="0.1.0", **tool))
        job_id = job_service.submit_job(db, slug, input_json=inputs or {"text": "a bb"}).id
    run_batch(batch_size=1, max_workers=1)
    return job_id


@pytest.fixture
def jar(tmp_path) -> Path:
    """The example's WordCount, compiled with javac into a runnable jar."""
    if shutil.which("javac") is None or shutil.which("jar") is None:
        pytest.skip("no JDK installed")
    classes = tmp_path / "classes"
    sources = sorted(str(p) for p in (EXAMPLE / "src" / "main" / "java").rglob("*.java"))
    subprocess.run(["javac", "--release", "17", "-d", str(classes), *sources], check=True)
    out = tmp_path / "word-count.jar"
    subprocess.run(
        ["jar", "--create", "--file", str(out), "--main-class", "example.WordCount",
         "-C", str(classes), "."],
        check=True,
    )  # fmt: skip
    return out


@pytest.fixture
def fake_java(tmp_path, monkeypatch):
    """A java stand-in that records its arguments and writes stats.json."""
    bin_dir = tmp_path / "fakebin"
    bin_dir.mkdir()
    calls = tmp_path / "java-calls.json"
    (bin_dir / "java").write_text(
        f"#!{sys.executable}\n"
        "import json, sys\n"
        "if sys.argv[1:] == ['-version']:\n"
        "    print('openjdk version \"99\" 2026-01-01', file=sys.stderr); sys.exit(0)\n"
        f"open({str(calls)!r}, 'w').write(json.dumps(sys.argv[1:]))\n"
        "open('stats.json', 'w').write('{}')\n"
    )
    (bin_dir / "java").chmod(0o755)
    monkeypatch.delenv("JAVA_HOME", raising=False)
    monkeypatch.setenv("PATH", f"{bin_dir}:/usr/bin:/bin")
    return bin_dir, calls


# ── A prebuilt jar ──────────────────────────────────────────────────────────


def test_jar_has_its_runner_for_any_jvm_language():
    for label in ("java", "kotlin", "scala", "clojure"):
        assert type(runner_for(Tool(runtime_type=label, install_mode="jar"))) is JarRunner


@needs_jdk
def test_a_jar_runs_with_real_java(worker, jar):
    job_id = _run(worker, {"text": "to be or not"}, source_reference=str(jar))
    with Session(worker) as db:
        job = db.get(Job, job_id)
        assert job.status == "succeeded", job.failure_reason
        stats = json.loads((Path(job.working_directory) / "stats.json").read_text())
        assert stats == {"words": 4, "characters": 12}
        info = db.query(JobEvent).filter_by(job_id=job_id, event_type="env.resolved").one()
        assert info.payload_json["jar_sha256"] == hashlib.sha256(jar.read_bytes()).hexdigest()
        assert "version" in info.payload_json["java"]


def test_the_command_and_its_defaults(fake_java, tmp_path):
    jar = tmp_path / "t.jar"
    jar.write_bytes(b"PK")
    tool = Tool(runtime_type="java", install_mode="jar", source_reference=str(jar))
    cmd = JarRunner().render_command(tool, JobInput(input_json={"text": "x", "n": 2}), tmp_path)
    assert cmd == [str(fake_java[0] / "java"), "-Xmx1g", "-jar", str(jar), "--text", "x",
                   "--n", "2"]  # fmt: skip


def test_java_options_main_class_and_template(fake_java, tmp_path):
    jar = tmp_path / "t.jar"
    jar.write_bytes(b"PK")
    tool = Tool(
        runtime_type="kotlin", install_mode="jar", source_reference=str(jar),
        package_name="example.Main",
        resource_defaults_json={"java_options": ["-Xmx512m", "-Dfile.encoding=UTF-8"]},
        default_command_template="count ${text} --out ${workdir}/r.txt",
    )  # fmt: skip
    cmd = JarRunner().render_command(tool, JobInput(input_json={"text": "a b"}), tmp_path)
    java = str(fake_java[0] / "java")
    assert cmd == [java, "-Xmx512m", "-Dfile.encoding=UTF-8", "-cp", str(jar), "example.Main",
                   "count", "a b", "--out", f"{tmp_path}/r.txt"]  # fmt: skip


def test_java_home_wins_over_path(fake_java, tmp_path, monkeypatch):
    home = tmp_path / "jdk"
    (home / "bin").mkdir(parents=True)
    shutil.copy(fake_java[0] / "java", home / "bin" / "java")
    monkeypatch.setenv("JAVA_HOME", str(home))
    assert JarRunner.java() == str(home / "bin" / "java")


@pytest.mark.parametrize(
    ("tool", "words"),
    [
        ({"source_reference": "/nonexistent/x.jar"}, "does not exist"),
        ({}, "source_reference"),
    ],
)
def test_bad_tools_fail_with_the_reason(worker, fake_java, tool, words):
    job_id = _run(worker, **tool)
    with Session(worker) as db:
        job = db.get(Job, job_id)
        assert job.status == "failed"
        assert words in job.failure_reason


def test_without_java_the_job_says_so(worker, tmp_path, monkeypatch):
    jar = tmp_path / "t.jar"
    jar.write_bytes(b"PK")
    monkeypatch.delenv("JAVA_HOME", raising=False)
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    job_id = _run(worker, source_reference=str(jar))
    with Session(worker) as db:
        assert "java was not found" in db.get(Job, job_id).failure_reason


# ── Built with Maven or Gradle ──────────────────────────────────────────────


def _fake_build_tool(bin_dir: Path, name: str, out_dir: str, calls: Path) -> Path:
    path = bin_dir / name
    path.write_text(
        f"#!{sys.executable}\n"
        "import json, os, pathlib, sys\n"
        f"open({str(calls)!r}, 'a').write(json.dumps([os.getcwd(), *sys.argv]) + '\\n')\n"
        f"out = pathlib.Path({out_dir!r}); out.mkdir(parents=True, exist_ok=True)\n"
        "(out / 'tool-0.1.0.jar').write_bytes(b'PK built')\n"
        "(out / 'tool-0.1.0-sources.jar').write_bytes(b'PK sources')\n"
    )
    path.chmod(0o755)
    return path


def test_a_maven_project_is_built_outside_the_source_tree(worker, fake_java, tmp_path):
    bin_dir, java_calls = fake_java
    calls = tmp_path / "mvn-calls.json"
    _fake_build_tool(bin_dir, "mvn", "target", calls)
    project = tmp_path / "proj"
    shutil.copytree(EXAMPLE, project)
    job_id = _run(worker, source_reference=str(project))
    with Session(worker) as db:
        job = db.get(Job, job_id)
        assert job.status == "succeeded", job.failure_reason
        info = db.query(JobEvent).filter_by(job_id=job_id, event_type="env.resolved").one()
        assert info.payload_json["manager"] == "maven"
        assert info.payload_json["jar"] == "tool-0.1.0.jar"
        assert db.query(Artifact).filter_by(job_id=job_id).count() == 1
    cwd, *argv = json.loads(calls.read_text().splitlines()[0])
    assert argv[1:] == ["-B", "-q", "package", "-DskipTests"]
    assert Path(cwd).is_relative_to(Path(settings.artifact_storage_root) / "builds")
    assert not (project / "target").exists()  # the source tree stays clean
    ran = json.loads(java_calls.read_text())
    assert ran[ran.index("-jar") + 1].endswith("target/tool-0.1.0.jar")


def test_gradle_prefers_the_wrapper(worker, fake_java, tmp_path):
    bin_dir, _ = fake_java
    calls = tmp_path / "gradle-calls.json"
    project = tmp_path / "gproj"
    project.mkdir()
    (project / "build.gradle.kts").write_text("plugins { java }\n")
    _fake_build_tool(project, "gradlew", "build/libs", calls)
    _fake_build_tool(bin_dir, "gradle", "build/libs", tmp_path / "unused.json")
    job_id = _run(worker, source_reference=str(project))
    with Session(worker) as db:
        job = db.get(Job, job_id)
        assert job.status == "succeeded", job.failure_reason
    cwd, *argv = json.loads(calls.read_text().splitlines()[0])
    assert Path(argv[0]).name == "gradlew"
    assert argv[1:] == ["--no-daemon", "-q", "build", "-x", "test"]
    assert not (tmp_path / "unused.json").exists()


def test_the_jar_can_be_named(worker, fake_java, tmp_path):
    bin_dir, java_calls = fake_java
    _fake_build_tool(bin_dir, "mvn", "target", tmp_path / "c.json")
    project = tmp_path / "proj"
    shutil.copytree(EXAMPLE, project)
    job_id = _run(worker, source_reference=str(project), entrypoint="target/missing.jar")
    with Session(worker) as db:
        job = db.get(Job, job_id)
        assert job.status == "failed"
        assert "target/missing.jar" in job.failure_reason


def test_a_project_without_a_build_file_is_refused(worker, fake_java, tmp_path):
    (tmp_path / "empty-proj").mkdir()
    job_id = _run(worker, source_reference=str(tmp_path / "empty-proj"))
    with Session(worker) as db:
        assert "pom.xml" in db.get(Job, job_id).failure_reason


@pytest.mark.skipif(shutil.which("mvn") is None, reason="Maven is not installed")
def test_the_example_builds_with_real_maven(worker):
    job_id = _run(worker, {"text": "one two three"}, source_reference=str(EXAMPLE))
    with Session(worker) as db:
        job = db.get(Job, job_id)
        assert job.status == "succeeded", job.failure_reason
        stats = json.loads((Path(job.working_directory) / "stats.json").read_text())
        assert stats == {"words": 3, "characters": 13}
    assert not (EXAMPLE / "target").exists()


# ── The job memory limit ────────────────────────────────────────────────────


def _limit_program(tmp_path) -> str:
    path = tmp_path / "limit.sh"
    path.write_text("#!/bin/sh\nulimit -v > limit.txt\n")
    path.chmod(0o755)
    return str(path)


@pytest.mark.parametrize(
    ("setting", "tool_mb", "expected"),
    [(4096, None, "4194304"), (4096, 512, "524288"), (0, None, "unlimited"),
     (0, 256, "262144")],
)  # fmt: skip
def test_the_memory_limit_is_a_setting_with_a_tool_override(
    worker, tmp_path, monkeypatch, setting, tool_mb, expected
):
    monkeypatch.setattr(settings, "job_memory_limit_mb", setting)
    resources = {"memory_mb": tool_mb} if tool_mb else None
    job_id = _run(worker, {}, runtime_type="shell", install_mode="executable",
                  executable_path=_limit_program(tmp_path),
                  resource_defaults_json=resources)  # fmt: skip
    with Session(worker) as db:
        job = db.get(Job, job_id)
        assert job.status == "succeeded", job.failure_reason
        assert (Path(job.working_directory) / "limit.txt").read_text().strip() == expected
