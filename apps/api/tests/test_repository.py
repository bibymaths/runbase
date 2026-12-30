"""The repository's GitHub files: rulesets, Dependabot, CODEOWNERS, forms (#36-#42)."""

from __future__ import annotations

import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
GITHUB = REPO / ".github"


def _ci_check_names() -> set[str]:
    """The check names ci.yml produces, with the matrix expanded."""
    text = (GITHUB / "workflows" / "ci.yml").read_text()
    names = set()
    for name in re.findall(r"^    name: (.+)$", text, flags=re.M):
        if "${{ matrix.python }}" in name:
            for py in ("3.12", "3.14"):
                for db in ("sqlite", "postgres"):
                    names.add(
                        name.replace("${{ matrix.python }}", py).replace("${{ matrix.db }}", db)
                    )
        else:
            names.add(name)
    return names


def test_main_ruleset_requires_every_ci_job_but_the_template_one():
    ruleset = json.loads((GITHUB / "rulesets" / "main.json").read_text())
    (checks,) = [r for r in ruleset["rules"] if r["type"] == "required_status_checks"]
    required = {c["context"] for c in checks["parameters"]["required_status_checks"]}
    ci = _ci_check_names()
    # The template-only job ("Template – ..."), gone in a generated project.
    template_only = {n for n in ci if n.startswith("Template")}
    assert required == ci - template_only


def test_release_tags_are_protected():
    ruleset = json.loads((GITHUB / "rulesets" / "release-tags.json").read_text())
    assert ruleset["conditions"]["ref_name"]["include"] == ["refs/tags/v*"]
    assert {r["type"] for r in ruleset["rules"]} == {"deletion", "non_fast_forward", "update"}


def test_dependabot_covers_every_ecosystem():
    text = (GITHUB / "dependabot.yml").read_text()
    ecosystems = dict(re.findall(r"package-ecosystem: (\S+)\n\s+directory: (\S+)", text))
    assert ecosystems == {"uv": "/apps/api", "npm": "/", "github-actions": "/"}


def test_codeowners_names_the_owner():
    lines = [
        line
        for line in (GITHUB / "CODEOWNERS").read_text().splitlines()
        if line and not line.startswith("#")
    ]
    assert lines[0].startswith("* @")
    assert {line.split()[0] for line in lines} >= {"*", "/.github/", "/infra/"}


def test_issue_forms_and_pull_request_template():
    forms = GITHUB / "ISSUE_TEMPLATE"
    names = {p.name for p in forms.iterdir()}
    assert names >= {"bug_report.yml", "feature_request.yml", "config.yml"}
    assert "blank_issues_enabled: false" in (forms / "config.yml").read_text()
    pr = (GITHUB / "PULL_REQUEST_TEMPLATE.md").read_text()
    for part in ("Closes #", "Tests", "Not run"):
        assert part in pr, part


def test_community_standards_files():
    for name in (
        "CONTRIBUTING.md",
        "SECURITY.md",
        "SUPPORT.md",
        "CODE_OF_CONDUCT.md",
        "DISCLAIMER.md",
        "TERMS_OF_USE.md",
        "AGENTS.md",
        "LICENSE",
    ):
        text = (REPO / name).read_text()
        assert text.strip(), name
        # Adapted, not copied: nothing names the sibling template as itself.
        assert "Studybase" not in text.replace("studybase](", ""), name


def test_docs_and_release_workflows():
    docs = (GITHUB / "workflows" / "docs.yml").read_text()
    assert "zensical build --strict" in docs and "actions/deploy-pages" in docs
    release = (GITHUB / "workflows" / "release.yml").read_text()
    assert "tags:" in release and '"v*"' in release


def test_compose_runs_the_whole_stack():
    """infra/docker-compose.yml: PostgreSQL, the API, a worker and the web app (#50)."""
    compose = (REPO / "infra" / "docker-compose.yml").read_text()
    services = re.findall(r"^  ([a-z]+):$", compose.split("\nvolumes:")[0], flags=re.M)
    assert services == ["db", "api", "worker", "web"]
    # The API and the worker share the jobs' working folders and artifacts.
    assert compose.count("- storage:/data/storage") == 2
    assert "python -m app.workers" in compose.replace('", "', " ")
    assert "schema.sql" not in compose


def test_images_leave_local_files_out():
    """Local virtualenvs and node_modules never end up in an image."""
    root = (REPO / ".dockerignore").read_text().splitlines()
    api = (REPO / "apps" / "api" / ".dockerignore").read_text().splitlines()
    assert ".venv" in root and "node_modules" in root
    assert ".venv" in api  # the API image's build context is apps/api
    assert (REPO / "apps" / "api" / "Dockerfile").is_file()
    assert (REPO / "apps" / "web" / "Dockerfile").is_file()
