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


def test_npm_workspaces_with_one_lock_file():
    """packages/ui is a workspace the web app uses, with one root lock (#30)."""
    root = json.loads((REPO_DIR / "package.json").read_text())
    assert root["workspaces"] == ["packages/ui", "apps/web"]
    assert root["engines"]["node"] == ">=20"
    assert (REPO_DIR / "package-lock.json").is_file()
    assert not (REPO_DIR / "apps" / "web" / "package-lock.json").exists()
    ui = json.loads((REPO_DIR / "packages" / "ui" / "package.json").read_text())
    web = json.loads((REPO_DIR / "apps" / "web" / "package.json").read_text())
    assert ui["name"] in web["dependencies"]


def test_the_web_app_imports_the_shared_ui_package():
    ui_name = json.loads((REPO_DIR / "packages" / "ui" / "package.json").read_text())["name"]
    sources = (REPO_DIR / "apps" / "web").rglob("*.tsx")
    users = [
        p for p in sources if "node_modules" not in p.parts and f'from "{ui_name}"' in p.read_text()
    ]
    assert users, f"nothing in apps/web imports {ui_name}"
