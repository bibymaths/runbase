"""Tests for scripts/init_project.py on a small throwaway repository."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "init_project.py"

TEMPLATE_TOML = """\
# Template variables: the values scripts/init_project.py replaces.
[project]
name = "Runbase"
slug = "runbase"
python_package = "runbase-api"
npm_scope = "@runbase"
database_name = "runbase_db"
author = "Abhinav Mishra"
licence_holder = "Abhinav Mishra"
repository = "bibymaths/runbase"
docs_url = "https://bibymaths.github.io/runbase/"
contact_email = ""
accent_color = "turquoise"

[template]
remove = ["scripts/init_project.py", "TEMPLATE_ONLY.md"]
"""

FILES = {
    "README.md": "# Runbase\n\nClone https://github.com/bibymaths/runbase and read "
    "https://bibymaths.github.io/runbase/. Maintained by Abhinav Mishra.\n",
    "apps/api/pyproject.toml": '[project]\nname = "runbase-api"\n',
    "apps/web/package.json": '{"name": "runbase-web", "dependencies": {"@runbase/ui": "0.1.0"}}\n',
    "infra/docker-compose.yml": (
        "POSTGRES_USER: runbase_db\nPOSTGRES_DB: runbase_db\n"
        "url: postgresql+psycopg://runbase_db:runbase_db@db:5432/runbase_db\n"
    ),
    "LICENSE": "MIT License\n\nCopyright (c) 2026 Abhinav Mishra\n",
    "infra/.env.example": (
        "# Project\nPROJECT_NAME=Runbase\nCONTACT_EMAIL=\n"
        "# The web app's default accent\nACCENT_COLOR=turquoise\n"
    ),
    "apps/api/app/core/config.py": (
        "class Settings:\n"
        '    project_name: str = "Runbase"\n'
        '    contact_email: str = ""\n'
        '    accent_color: Accent = "turquoise"\n'
    ),
    # A list of colours that happens to contain the default: left alone.
    "apps/web/lib/accents.ts": 'export const accents = ["turquoise", "violet"];\n',
    ".github/workflows/ci.yml": (
        "jobs:\n  test:\n    run: pytest\n"
        "  # >>> template-only\n  template:\n    run: python scripts/init_project.py\n"
        "  # <<< template-only\n"
    ),
    "TEMPLATE_ONLY.md": "only in the template\n",
    ".github/CODEOWNERS": "* @bibymaths\n",
    "docs/conventions.md": (
        "Shared with [studybase](https://github.com/bibymaths/studybase), the sibling of Runbase.\n"
    ),
}


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=repo, check=True, capture_output=True, text=True
    ).stdout


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    for rel, text in FILES.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    (root / "template.toml").write_text(TEMPLATE_TOML)
    (root / "scripts").mkdir(exist_ok=True)
    shutil.copy(SCRIPT, root / "scripts" / "init_project.py")
    _git(root, "init", "-q")
    _git(root, "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A")
    _git(root, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "template")
    return root


ARGS = [
    "--name",
    "Acme Jobs",
    "--slug",
    "acme-jobs",
    "--author",
    "Ada Lovelace",
    "--email",
    "ada@acme.example",
    "--repository",
    "acme/acme-jobs",
]


def run(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "scripts/init_project.py", *args],
        cwd=repo,
        capture_output=True,
        text=True,
    )


def read(repo: Path, rel: str) -> str:
    return (repo / rel).read_text()


def test_replaces_every_variable(repo):
    proc = run(repo, *ARGS)
    assert proc.returncode == 0, proc.stderr
    readme = read(repo, "README.md")
    assert readme.startswith("# Acme Jobs")
    assert "https://github.com/acme/acme-jobs" in readme
    assert "https://acme.github.io/acme-jobs/" in readme
    assert "Ada Lovelace" in readme
    assert 'name = "acme-jobs-api"' in read(repo, "apps/api/pyproject.toml")
    pkg = read(repo, "apps/web/package.json")
    assert '"name": "acme-jobs-web"' in pkg and '"@acme-jobs/ui"' in pkg
    compose = read(repo, "infra/docker-compose.yml")
    assert "POSTGRES_DB: acme_jobs" in compose and "POSTGRES_USER: acme_jobs" in compose
    assert "acme_jobs:acme_jobs@db:5432/acme_jobs" in compose
    assert "Copyright (c) 2026 Ada Lovelace" in read(repo, "LICENSE")


def test_prints_every_file_it_changes(repo):
    proc = run(repo, *ARGS)
    for rel in ("README.md", "LICENSE", "infra/.env.example", "apps/api/pyproject.toml"):
        assert f"changed: {rel}" in proc.stdout


def test_nothing_of_the_old_names_is_left(repo):
    assert run(repo, *ARGS).returncode == 0
    for path in repo.rglob("*"):
        if path.is_file() and ".git" not in path.parts:
            text = path.read_text()
            for old in ("Runbase", "runbase", "Abhinav"):
                assert old not in text, (path, old)
            # Links to the sibling template stay.
            assert "bibymaths" not in text.replace("bibymaths/studybase", ""), path


def test_contact_email_and_accent_are_set(repo):
    assert run(repo, *ARGS, "--accent-color", "violet").returncode == 0
    env = read(repo, "infra/.env.example")
    assert "CONTACT_EMAIL=ada@acme.example" in env and "ACCENT_COLOR=violet" in env
    cfg = read(repo, "apps/api/app/core/config.py")
    assert 'contact_email: str = "ada@acme.example"' in cfg
    assert 'accent_color: Accent = "violet"' in cfg
    # Only the defaults change, not every mention of the colour.
    assert read(repo, "apps/web/lib/accents.ts") == FILES["apps/web/lib/accents.ts"]


def test_unknown_accent_is_refused(repo):
    proc = run(repo, *ARGS, "--accent-color", "chartreuse")
    assert proc.returncode != 0
    assert "chartreuse" in proc.stderr
    assert _git(repo, "status", "--porcelain") == ""


def test_template_only_parts_are_removed(repo):
    assert run(repo, *ARGS).returncode == 0
    assert not (repo / "TEMPLATE_ONLY.md").exists()
    assert not (repo / "scripts/init_project.py").exists()
    ci = read(repo, ".github/workflows/ci.yml")
    assert "template" not in ci and "run: pytest" in ci
    assert not (repo / "template.toml").exists()


def test_keep_template_reruns_as_a_no_op(repo):
    assert run(repo, *ARGS, "--keep-template").returncode == 0
    toml = read(repo, "template.toml")
    assert 'slug = "acme-jobs"' in toml and 'database_name = "acme_jobs"' in toml
    assert 'contact_email = "ada@acme.example"' in toml
    assert "TEMPLATE_ONLY.md" in toml  # the remove list survives
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", "init")
    proc = run(repo, *ARGS, "--keep-template")
    assert proc.returncode == 0
    assert "nothing to change" in proc.stdout
    assert _git(repo, "status", "--porcelain") == ""


def test_new_values_containing_old_ones_do_not_cascade(repo):
    proc = run(repo, "--name", "Runbase Lab", "--slug", "runbase-lab", "--keep-template")
    assert proc.returncode == 0, proc.stderr
    assert 'name = "runbase-lab-api"' in read(repo, "apps/api/pyproject.toml")
    assert "POSTGRES_DB: runbase_lab" in read(repo, "infra/docker-compose.yml")
    assert read(repo, "README.md").startswith("# Runbase Lab\n")


def test_refuses_a_dirty_tree(repo):
    (repo / "README.md").write_text("edited\n")
    proc = run(repo, *ARGS)
    assert proc.returncode != 0
    assert "uncommitted" in proc.stderr
    assert read(repo, "README.md") == "edited\n"


def test_dry_run_changes_nothing(repo):
    proc = run(repo, *ARGS, "--dry-run")
    assert proc.returncode == 0
    assert "would change: README.md" in proc.stdout
    assert "would remove: TEMPLATE_ONLY.md" in proc.stdout
    assert _git(repo, "status", "--porcelain") == ""


@pytest.mark.parametrize(
    "bad",
    [
        ["--slug", "Acme Jobs"],
        ["--slug", "acme", "--database", "acme-db"],
        ["--slug", "acme", "--npm-scope", "acme"],
        ["--slug", "acme", "--email", "not-an-email"],
    ],
)
def test_invalid_values_are_refused(repo, bad):
    proc = run(repo, "--name", "Acme", *bad)
    assert proc.returncode != 0
    assert _git(repo, "status", "--porcelain") == ""


def test_owner_handle_follows_the_repository(repo):
    assert run(repo, *ARGS).returncode == 0
    assert read(repo, ".github/CODEOWNERS") == "* @acme\n"
