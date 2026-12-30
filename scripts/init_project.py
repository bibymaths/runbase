#!/usr/bin/env python3
"""
Turn a copy of the template into a project of your own.

    python scripts/init_project.py --name "Acme Jobs" --slug acme-jobs \\
        --author "Ada Lovelace" --email ada@acme.example --repository acme/acme-jobs

It replaces the template variables (template.toml) in every tracked text
file: the project name, slug, Python package, npm scope, database name,
author, licence holder, repository (and the owner's @handle) and docs URL.
It sets the contact email (CONTACT_EMAIL) and the default accent colour
(ACCENT_COLOR) in infra/.env.example and apps/api/app/core/config.py.

* It refuses to run on a tree with uncommitted changes (--allow-dirty).
* --dry-run prints what would change and changes nothing.
* It prints every file it changes.
* When done it removes the template-only parts: the files listed under
  [template] remove in template.toml (this script among them), template.toml
  itself, and every region between "# >>> template-only" and
  "# <<< template-only" lines.  --keep-template keeps them, and the script
  can then be run again: with the same values it changes nothing.

Standard library only (Python 3.11+), so it runs before anything is installed.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_FILE = ROOT / "template.toml"
ENV_EXAMPLE = "infra/.env.example"
API_CONFIG = "apps/api/app/core/config.py"
REGION = re.compile(r"^[ \t]*# >>> template-only\n.*?^[ \t]*# <<< template-only\n", re.S | re.M)

# The accent colours the web app knows (apps/web/components/ui/accent-picker.tsx).
ACCENTS = ("turquoise", "violet", "rose", "amber", "sky", "emerald")
VARIABLES = (
    "name",
    "slug",
    "python_package",
    "npm_scope",
    "database_name",
    "author",
    "licence_holder",
    "repository",
    "docs_url",
    "contact_email",
    "accent_color",
)

SLUG_RE = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")
DB_RE = re.compile(r"^[a-z_][a-z0-9_]*$")
SCOPE_RE = re.compile(r"^@[a-z0-9][a-z0-9-]*$")
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def fail(message: str) -> None:
    print(f"init_project: {message}", file=sys.stderr)
    raise SystemExit(2)


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout


def parse_args(current: dict) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Turn a copy of the template into your own project.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--name", required=True, help="Project name, e.g. 'Acme Jobs'")
    parser.add_argument("--slug", help="Lower-case slug, e.g. acme-jobs (default: from name)")
    parser.add_argument("--python-package", help="Default: <slug>-api")
    parser.add_argument("--npm-scope", help="Default: @<slug>")
    parser.add_argument("--database", help="Database name. Default: <slug> with _ for -")
    parser.add_argument("--author", default=current["author"], help="Maintainer's name")
    parser.add_argument("--licence-holder", help="Default: the author")
    parser.add_argument("--email", default=current["contact_email"], help="Contact email")
    parser.add_argument("--repository", help="owner/name on GitHub. Default: keep the owner")
    parser.add_argument("--docs-url", help="Default: https://<owner>.github.io/<name>/")
    parser.add_argument(
        "--accent-color",
        default=current["accent_color"],
        help=f"Default accent of the web app: {', '.join(ACCENTS)}",
    )
    parser.add_argument("--dry-run", action="store_true", help="Show changes, change nothing")
    parser.add_argument("--allow-dirty", action="store_true", help="Run with uncommitted changes")
    parser.add_argument(
        "--keep-template", action="store_true", help="Keep the template-only files and regions"
    )
    return parser.parse_args()


def new_values(args: argparse.Namespace, current: dict) -> dict:
    slug = args.slug or re.sub(r"[^a-z0-9]+", "-", args.name.lower()).strip("-")
    owner = current["repository"].split("/")[0]
    repository = args.repository or f"{owner}/{slug}"
    values = {
        "name": args.name.strip(),
        "slug": slug,
        "python_package": args.python_package or f"{slug}-api",
        "npm_scope": args.npm_scope or f"@{slug}",
        "database_name": args.database or slug.replace("-", "_"),
        "author": args.author.strip(),
        "licence_holder": (args.licence_holder or args.author).strip(),
        "repository": repository,
        "docs_url": args.docs_url
        or "https://{}.github.io/{}/".format(*repository.lower().split("/")),
        "contact_email": args.email.strip(),
        "accent_color": args.accent_color.strip(),
    }
    checks = [
        (values["name"], bool(values["name"]), "--name must not be empty"),
        (slug, SLUG_RE.match(slug), "--slug: lower-case letters, digits and single hyphens"),
        (values["python_package"], SLUG_RE.match(values["python_package"]), "--python-package"),
        (values["npm_scope"], SCOPE_RE.match(values["npm_scope"]), "--npm-scope: like @acme"),
        (values["database_name"], DB_RE.match(values["database_name"]), "--database: a-z 0-9 _"),
        (repository, REPO_RE.match(repository), "--repository: owner/name"),
        (
            values["accent_color"],
            values["accent_color"] in ACCENTS,
            f"--accent-color: one of {', '.join(ACCENTS)}",
        ),
    ]
    for value, ok, message in checks:
        if not ok:
            fail(f"invalid value {value!r}: {message}")
    if values["contact_email"] and not EMAIL_RE.match(values["contact_email"]):
        fail(f"invalid --email {values['contact_email']!r}")
    return values


def replacements(current: dict, new: dict) -> list[tuple[str, str]]:
    """(old, new) text pairs, most specific first."""
    order = [
        "docs_url",
        "repository",
        "database_name",
        "python_package",
        "npm_scope",
        "name",
        "slug",
        "author",
    ]
    pairs = [(current[k], new[k]) for k in order]
    # The owner's GitHub handle (CODEOWNERS, the code of conduct's contact).
    old_owner = current["repository"].split("/")[0]
    new_owner = new["repository"].split("/")[0]
    pairs.append((f"@{old_owner}", f"@{new_owner}"))
    return [(old, value) for old, value in pairs if old]


def substitute(text: str, pairs: list[tuple[str, str]]) -> str:
    """Replace every old value at once, so a new value is never replaced again.

    Links to the sibling template (bibymaths/studybase) are kept as they are.
    """
    if not pairs:
        return text
    keep = "bibymaths/studybase"
    pattern = re.compile("|".join([re.escape(keep), *(re.escape(old) for old, _ in pairs)]))
    lookup = dict(pairs)
    return pattern.sub(lambda m: m.group(0) if m.group(0) == keep else lookup[m.group(0)], text)


def edit_licence(text: str, current: dict, new: dict) -> str:
    return re.sub(
        r"^(Copyright \(c\) \d{4}(?:-\d{4})? )" + re.escape(current["licence_holder"]) + r"$",
        lambda m: m.group(1) + new["licence_holder"],
        text,
        flags=re.M,
    )


def edit_settings(path: str, text: str, new: dict) -> str:
    """Set the contact email and default accent, only where they are defined."""
    if path == ENV_EXAMPLE:
        for key in ("contact_email", "accent_color"):
            name = key.upper()
            text = re.sub(rf"^{name}=.*$", f"{name}={new[key]}", text, flags=re.M)
    elif path == API_CONFIG:
        for key in ("contact_email", "accent_color"):
            text = re.sub(rf'^(\s+{key}: str = )"[^"]*"', rf'\g<1>"{new[key]}"', text, flags=re.M)
    return text


def render_template_toml(new: dict, remove: list[str]) -> str:
    lines = ["# Template variables: the values scripts/init_project.py replaces.", "[project]"]
    lines += [f'{key} = "{new[key]}"' for key in VARIABLES]
    lines += [
        "",
        "[template]",
        "# Removed after initialisation (unless --keep-template).",
        "remove = [" + ", ".join(f'"{r}"' for r in remove) + "]",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    if not TEMPLATE_FILE.exists():
        fail("template.toml not found: run this in a copy of the template")
    config = tomllib.loads(TEMPLATE_FILE.read_text())
    current = config["project"]
    missing = [key for key in VARIABLES if key not in current]
    if missing:
        fail(f"template.toml lacks {', '.join(missing)}")
    remove = config.get("template", {}).get("remove", [])
    args = parse_args(current)
    new = new_values(args, current)

    if not args.allow_dirty and git("status", "--porcelain").strip():
        fail("the working tree has uncommitted changes; commit them or use --allow-dirty")

    pairs = replacements(current, new)
    pairs = [(old, value) for old, value in pairs if old != value]
    skip = {"template.toml", "scripts/init_project.py"}
    changes: dict[str, str] = {}
    for rel in git("ls-files", "-z").split("\0"):
        if not rel or rel in skip:
            continue
        path = ROOT / rel
        if not path.is_file() or path.is_symlink():
            continue
        try:
            text = path.read_text()
        except UnicodeDecodeError:
            continue
        updated = substitute(text, pairs)
        if rel == "LICENSE":
            updated = edit_licence(updated, current, new)
        updated = edit_settings(rel, updated, new)
        if not args.keep_template:
            updated = REGION.sub("", updated)
        if updated != text:
            changes[rel] = updated

    removals = []
    if not args.keep_template:
        removals = [r for r in [*remove, "template.toml"] if (ROOT / r).exists()]
    toml_text = render_template_toml(new, remove)
    toml_changes = args.keep_template and toml_text != TEMPLATE_FILE.read_text()

    if not changes and not removals and not toml_changes:
        print("nothing to change")
        return 0
    verb = "would change" if args.dry_run else "changed"
    for rel in sorted(changes):
        print(f"{verb}: {rel}")
    if toml_changes:
        print(f"{verb}: template.toml")
    for rel in removals:
        print(f"{'would remove' if args.dry_run else 'removed'}: {rel}")
    if args.dry_run:
        return 0
    for rel, text in changes.items():
        (ROOT / rel).write_text(text)
    if toml_changes:
        TEMPLATE_FILE.write_text(toml_text)
    for rel in removals:
        (ROOT / rel).unlink()
    print(f"\n{new['name']} is ready. Review the changes (git diff), then commit them.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
