"""python -m app.tools register: tools from tool.json files (#55)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app import tools as cli
from app.models.audit import AuditLog
from app.models.tool import Tool
from tests.conftest import _SessionLocal

EXAMPLES = Path(__file__).resolve().parents[3] / "tools" / "examples"


@pytest.fixture(autouse=True)
def test_db(monkeypatch):
    monkeypatch.setattr(cli, "SessionLocal", _SessionLocal)


def _tool(slug: str):
    db = _SessionLocal()
    try:
        return db.query(Tool).filter(Tool.slug == slug).first()
    finally:
        db.close()


def _write(tmp_path, **fields) -> Path:
    data = {
        "slug": "cli-tool",
        "name": "CLI tool",
        "runtime_type": "python",
        "install_mode": "pypi",
        **fields,
    }
    path = tmp_path / "tool.json"
    path.write_text(json.dumps(data))
    return path


def test_register_creates_then_updates_then_leaves_alone(tmp_path, capsys):
    path = _write(tmp_path, slug="cli-1")
    assert cli.main(["register", str(path)]) == 0
    assert "created: cli-1" in capsys.readouterr().out
    assert _tool("cli-1").name == "CLI tool"

    _write(tmp_path, slug="cli-1", name="Renamed", version="2.0")
    assert cli.main(["register", str(path)]) == 0
    out = capsys.readouterr().out
    assert "updated: cli-1 (name, version)" in out
    assert _tool("cli-1").name == "Renamed"

    assert cli.main(["register", str(tmp_path)]) == 0  # a folder with a tool.json
    assert "unchanged: cli-1" in capsys.readouterr().out


def test_dry_run_changes_nothing(tmp_path, capsys):
    path = _write(tmp_path, slug="cli-dry")
    assert cli.main(["register", "--dry-run", str(path)]) == 0
    assert "would create: cli-dry" in capsys.readouterr().out
    assert _tool("cli-dry") is None


def test_writes_are_audited(tmp_path):
    cli.main(["register", str(_write(tmp_path, slug="cli-audit"))])
    db = _SessionLocal()
    row = db.query(AuditLog).filter_by(action="tool.create", entity_id="cli-audit").one()
    assert row.user_email == "cli" and row.user_role == "admin"
    db.close()


@pytest.mark.parametrize(
    ("content", "words"),
    [
        ("{not json", "not valid JSON"),
        (json.dumps({"slug": "x"}), "name"),
        (
            json.dumps(
                {"slug": "Bad Slug", "name": "n", "runtime_type": "python", "install_mode": "pypi"}
            ),
            "slug",
        ),
        (
            json.dumps(
                {
                    "slug": "s",
                    "name": "n",
                    "runtime_type": "python",
                    "install_mode": "pypi",
                    "input_schema_json": {"type": "nope"},
                }
            ),
            "input_schema_json",
        ),
    ],
)
def test_invalid_files_are_refused_and_nothing_is_written(tmp_path, capsys, content, words):
    (tmp_path / "a").mkdir()
    good = _write(tmp_path / "a", slug="cli-ok")
    bad = tmp_path / "bad.json"
    bad.write_text(content)
    assert cli.main(["register", str(good), str(bad)]) == 2
    assert words in capsys.readouterr().err
    assert _tool("cli-ok") is None  # all or nothing


def test_register_all_examples(capsys):
    assert cli.main(["register", "--all", str(EXAMPLES)]) == 0
    out = capsys.readouterr().out
    slugs = [json.loads(p.read_text())["slug"] for p in EXAMPLES.glob("*/tool.json")]
    assert len(slugs) == len(list(EXAMPLES.glob("*/tool.json")))
    for slug in slugs:
        assert f": {slug}" in out
        assert _tool(slug) is not None


def test_a_missing_path_is_an_error(tmp_path, capsys):
    assert cli.main(["register", str(tmp_path / "nope.json")]) == 2
    assert "no tool.json" in capsys.readouterr().err


def test_every_field_is_updated(tmp_path, capsys):
    path = _write(tmp_path, slug="cli-all")
    cli.main(["register", str(path)])
    _write(
        tmp_path,
        slug="cli-all",
        install_mode="env-script",
        source_reference="tools/x",
        entrypoint="run.py",
        artifact_rules_json={"patterns": ["*.csv"]},
    )
    assert cli.main(["register", str(path)]) == 0
    tool = _tool("cli-all")
    assert (tool.install_mode, tool.source_reference, tool.entrypoint) == (
        "env-script",
        "tools/x",
        "run.py",
    )
    assert tool.artifact_rules_json == {"patterns": ["*.csv"]}
