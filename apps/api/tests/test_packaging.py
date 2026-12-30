"""The repository is a usable template: licence, package metadata, README (#24)."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

API_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = API_DIR.parent.parent


def test_licence_is_mit():
    licence = (REPO_DIR / "LICENSE").read_text()
    assert licence.startswith("MIT License\n")
    assert "Copyright (c) 2026 " in licence


def test_packages_declare_the_licence():
    project = tomllib.loads((API_DIR / "pyproject.toml").read_text())["project"]
    assert project["license"] == "MIT"
    web = json.loads((REPO_DIR / "apps" / "web" / "package.json").read_text())
    assert web["license"] == "MIT"


def test_readme_explains_how_to_use_the_template():
    readme = (REPO_DIR / "README.md").read_text()
    assert "## Use this template" in readme
    assert "scripts/init_project.py" in readme
    assert "(LICENSE)" in readme


def test_lock_file_is_committed():
    assert (API_DIR / "uv.lock").is_file()


def test_postgres_driver_is_optional():
    project = tomllib.loads((API_DIR / "pyproject.toml").read_text())["project"]
    assert not any(d.startswith("psycopg") for d in project["dependencies"])
    assert any(d.startswith("psycopg") for d in project["optional-dependencies"]["postgres"])
