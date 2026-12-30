"""The Python client and command line (apps/client, #59), against the app."""

from __future__ import annotations

import json
import zipfile
from itertools import count

import pytest
from fastapi.testclient import TestClient
from jobclient import APIError, Client, cli

from app.main import app
from app.models.job import Job
from app.services import artifact_service, log_service
from tests.conftest import TEST_ADMIN, TEST_PASSWORD, _SessionLocal

_n = count()


@pytest.fixture
def api() -> Client:
    c = Client("http://testserver", http=TestClient(app))
    c.login(TEST_ADMIN, TEST_PASSWORD)
    return c


@pytest.fixture
def tool(api) -> str:
    slug = f"client-tool-{next(_n)}"
    api.register_tool(
        {
            "slug": slug,
            "name": "Client tool",
            "runtime_type": "python",
            "install_mode": "pypi",
            "input_schema_json": {"type": "object", "properties": {"n": {"type": "integer"}}},
        }
    )
    return slug


def _finish(public_id: str, tmp_path, status: str = "succeeded") -> None:
    """Play the worker: finish the job with an output and some log lines."""
    db = _SessionLocal()
    job = db.query(Job).filter(Job.public_id == public_id).one()
    job.status = status
    db.commit()
    out = tmp_path / f"{public_id}.txt"
    out.write_text("result")
    artifact_service.register_artifact(db, job.id, out, "output", out.name)
    log_service.append_log(db, job.id, "stdout", "line one\n")
    log_service.append_log(db, job.id, "stdout", "line two\n")
    db.close()


def test_login_and_me(api):
    assert api.me()["email"] == TEST_ADMIN
    with pytest.raises(APIError) as err:
        Client("http://testserver", http=TestClient(app)).login(TEST_ADMIN, "wrong")
    assert err.value.status == 401


def test_submit_wait_logs_follow_fetch_and_crate(api, tool, tmp_path):
    job = api.submit(tool, {"n": 3})
    assert job["status"] == "pending"
    _finish(job["public_id"], tmp_path)
    assert api.wait(job["public_id"], timeout=5)["status"] == "succeeded"
    assert api.logs(job["public_id"]) == "line one\nline two\n"
    chunks = [c["content"] for c in api.follow(job["public_id"])]
    assert chunks == ["line one\n", "line two\n"]
    (path,) = api.fetch(job["public_id"], tmp_path / "out")
    assert path.read_text() == "result"
    crate = api.ro_crate(job["public_id"], tmp_path / "out")
    assert "ro-crate-metadata.json" in zipfile.ZipFile(crate).namelist()


def test_validation_errors_come_back_with_their_details(api, tool):
    with pytest.raises(APIError) as err:
        api.submit(tool, {"n": "three"})
    assert err.value.status == 422
    assert err.value.errors[0]["path"] == "n"
    assert "n: 'three' is not of type 'integer'" in str(err.value)


def test_sweeps_and_pipelines(api, tool):
    sweep = api.sweep(tool, grid={"n": [1, 2, 3]})
    assert api.sweep_status(sweep["public_id"])["total"] == 3
    jobs = api.pipeline(
        [{"name": "a", "tool_slug": tool}, {"name": "b", "tool_slug": tool, "after": ["a"]}]
    )
    assert set(jobs) == {"a", "b"}
    after = api.submit(tool, {"n": 1}, depends_on=[jobs["b"]])
    assert after["public_id"]


def test_wait_gives_up_after_its_timeout(api, tool):
    job = api.submit(tool)
    with pytest.raises(TimeoutError):
        api.wait(job["public_id"], timeout=0.2, every=0.1)


# ── The command line ────────────────────────────────────────────────────────


@pytest.fixture
def config(tmp_path, monkeypatch):
    path = tmp_path / "credentials.json"
    monkeypatch.setenv("JOBCLIENT_CONFIG", str(path))
    monkeypatch.delenv("JOBCLIENT_URL", raising=False)
    monkeypatch.delenv("JOBCLIENT_TOKEN", raising=False)
    return path


def _cli(*args, stdin=None, monkeypatch=None):
    if stdin is not None:
        import io

        monkeypatch.setattr("sys.stdin", io.StringIO(stdin))
    return cli.main(["--url", "http://testserver", *args], http=TestClient(app))


def test_cli_login_keeps_the_token_privately(config, monkeypatch, capsys):
    assert (
        _cli(
            "login",
            "--username",
            TEST_ADMIN,
            "--password-stdin",
            stdin=TEST_PASSWORD + "\n",
            monkeypatch=monkeypatch,
        )
        == 0
    )
    assert f"as {TEST_ADMIN}" in capsys.readouterr().out
    saved = json.loads(config.read_text())
    assert saved["default"] == "http://testserver" and saved["tokens"]["http://testserver"]
    assert oct(config.stat().st_mode & 0o777) == "0o600"


def test_cli_submit_status_logs_and_fetch(config, monkeypatch, capsys, tool, tmp_path):
    _cli(
        "login",
        "--username",
        TEST_ADMIN,
        "--password-stdin",
        stdin=TEST_PASSWORD + "\n",
        monkeypatch=monkeypatch,
    )
    capsys.readouterr()
    assert _cli("submit", tool, "--input", "n=4") == 0
    public_id = capsys.readouterr().out.strip()
    _finish(public_id, tmp_path)
    assert _cli("status", public_id) == 0
    assert capsys.readouterr().out.startswith(f"{public_id}  succeeded")
    assert _cli("logs", public_id) == 0
    assert capsys.readouterr().out == "line one\nline two\n"
    assert _cli("fetch", public_id, "--dest", str(tmp_path / "got"), "--ro-crate") == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0].endswith(f"{public_id}.txt") and out[1].endswith("-ro-crate.zip")


def test_cli_sweep_and_errors(config, monkeypatch, capsys, tool):
    _cli(
        "login",
        "--username",
        TEST_ADMIN,
        "--password-stdin",
        stdin=TEST_PASSWORD + "\n",
        monkeypatch=monkeypatch,
    )
    capsys.readouterr()
    assert _cli("sweep", tool, "--grid", "n=1,2,3,4") == 0
    assert "4 jobs" in capsys.readouterr().out
    assert _cli("submit", tool, "--input", "n=oops") == 1
    assert "is not of type 'integer'" in capsys.readouterr().err


def test_cli_without_a_login_is_refused(config, capsys, tool):
    assert _cli("tools") == 2
    assert "401" in capsys.readouterr().err


def test_inputs_are_json_when_they_parse():
    assert cli._pairs(["a=3", "b=true", "c=[1,2]", "d=hello", "e=1,2"], "--input") == {
        "a": 3,
        "b": True,
        "c": [1, 2],
        "d": "hello",
        "e": "1,2",
    }
