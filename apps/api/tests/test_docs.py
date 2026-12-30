"""The docs follow the template conventions (#26)."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
DOCS = REPO / "docs"


def _nav_pages(nav) -> list[str]:
    pages = []
    for entry in nav:
        for value in entry.values():
            pages += _nav_pages(value) if isinstance(value, list) else [value]
    return pages


def test_the_shared_pages_exist():
    for page in ("index", "architecture", "api-reference", "deployment", "new-project"):
        assert (DOCS / f"{page}.md").is_file(), page


def test_site_is_built_with_zensical_and_lists_every_page():
    config = tomllib.loads((REPO / "zensical.toml").read_text())["project"]
    nav = _nav_pages(config["nav"])
    pages = sorted(p.relative_to(DOCS).as_posix() for p in DOCS.rglob("*.md"))
    assert sorted(nav) == pages
    assert not (REPO / "mkdocs.yml").exists()


def test_new_project_guide_walks_through_every_step():
    guide = (DOCS / "new-project.md").read_text()
    for step in (
        "Use this template",
        "scripts/init_project.py",
        "infra/.env",
        "POST /tools",
        "POST /jobs",
        "python -m app.workers",
        "docker compose",
        "Without Docker",
    ):
        assert step in guide, step


def test_agent_rules_replace_the_stale_instructions():
    assert not (REPO / ".github" / "copilot-instructions.md").exists()
    rules = (REPO / "AGENTS.md").read_text()
    for rule in ("Tests first", "No Docker needed", "One schema source", "infra/.env.example"):
        assert rule in rules, rule


def test_internal_audit_is_not_published():
    assert not (DOCS / "refactor-audit.md").exists()


def test_doc_links_point_at_pages_that_exist():
    for page in DOCS.rglob("*.md"):
        for target in re.findall(r"\]\(([^)#:]+\.md)(?:#[^)]*)?\)", page.read_text()):
            assert (page.parent / target).resolve().is_file(), (page.name, target)


TEMPLATE_ONLY = {"scripts/init_project.py", "template.toml", "scripts/tests/"}


def test_conventions_page_names_paths_that_exist():
    """docs/conventions.md (#44): every row done, every path it names real."""
    page = (DOCS / "conventions.md").read_text()
    rows = [line for line in page.splitlines() if line.startswith("| ") and "---" not in line]
    body = rows[1:]  # the header row first
    assert len(body) == 14
    assert all(row.rstrip(" |").endswith("done") for row in body)
    for row in body:
        here = row.split("|")[3]  # the "Here" column: paths in this repository
        for path in re.findall(r"`([\w./-]+)`", here):
            if path in TEMPLATE_ONLY and not (REPO / "template.toml").exists():
                continue  # removed by the init script in a generated project
            if "/" in path or "." in path:
                assert (REPO / path.rstrip("/")).exists(), path
