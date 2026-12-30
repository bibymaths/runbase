"""Register tools from their tool.json files (#55).

    cd apps/api
    uv run python -m app.tools register ../../tools/examples/python-env-script
    uv run python -m app.tools register --all ../../tools/examples
    uv run python -m app.tools register --dry-run path/to/tool.json

Each path is a tool.json, or a folder that holds one; --all DIR takes every
DIR/*/tool.json. A tool that does not exist yet is created, one that exists
(by slug) is updated, and the command prints which fields changed. Every file
is checked first (JSON, the API's fields, the input schema); if one is
invalid, nothing is written. --dry-run shows what would change. Writes are
recorded in the audit log as the user "cli".
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from app.auth import Principal
from app.core.errors import AppError
from app.db.session import SessionLocal
from app.schemas.tool import ToolCreate
from app.services import audit_service, tool_service
from app.services.validation import check_schema

CLI_USER = Principal(id="", email="cli", role="admin")


def _files(paths: list[str], all_in: str | None) -> list[Path]:
    files = []
    for raw in paths:
        path = Path(raw)
        if path.is_dir():
            path = path / "tool.json"
        if not path.is_file():
            raise SystemExit(f"error: no tool.json at {raw}")
        files.append(path)
    if all_in:
        found = sorted(Path(all_in).glob("*/tool.json"))
        if not found:
            raise SystemExit(f"error: no */tool.json under {all_in}")
        files += found
    return files


def _load(path: Path) -> ToolCreate:
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: not valid JSON ({exc})") from None
    unknown = set(data) - set(ToolCreate.model_fields)
    if unknown:
        raise ValueError(f"{path}: fields the API does not know: {', '.join(sorted(unknown))}")
    try:
        tool = ToolCreate.model_validate(data)
    except ValidationError as exc:
        problems = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
        raise ValueError(f"{path}: {problems}") from None
    try:
        check_schema(tool.input_schema_json)
    except AppError as exc:
        raise ValueError(f"{path}: {exc.detail} {exc.errors}") from None
    return tool


def register(paths: list[Path], dry_run: bool = False) -> list[str]:
    """Create or update each tool; the lines that say what happened."""
    tools = [_load(p) for p in paths]  # all checked before anything is written
    lines = []
    db = SessionLocal()
    try:
        for data in tools:
            existing = tool_service.get_tool_by_slug(db, data.slug)
            if existing is None:
                lines.append(f"{'would create' if dry_run else 'created'}: {data.slug}")
                if not dry_run:
                    tool_service.create_tool(db, data)
                    audit_service.record(db, CLI_USER, "tool.create", "tool", data.slug)
                continue
            wanted = data.model_dump(exclude={"slug"})
            changed = sorted(k for k, v in wanted.items() if getattr(existing, k) != v)
            if not changed:
                lines.append(f"unchanged: {data.slug}")
                continue
            lines.append(
                f"{'would update' if dry_run else 'updated'}: {data.slug} ({', '.join(changed)})"
            )
            if not dry_run:
                # Every field of the file (ToolUpdate, the API's PATCH, has fewer).
                for key in changed:
                    setattr(existing, key, wanted[key])
                db.commit()
                audit_service.record(
                    db, CLI_USER, "tool.update", "tool", data.slug, {"fields": changed}
                )
    finally:
        db.close()
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.tools", description=__doc__.split("\n\n")[0]
    )
    sub = parser.add_subparsers(dest="command", required=True)
    reg = sub.add_parser("register", help="Create or update tools from tool.json files")
    reg.add_argument("paths", nargs="*", help="tool.json files, or folders holding one")
    reg.add_argument("--all", metavar="DIR", help="Every DIR/*/tool.json")
    reg.add_argument("--dry-run", action="store_true", help="Show what would change")
    args = parser.parse_args(argv)
    try:
        files = _files(args.paths, args.all)
        if not files:
            parser.error("give a tool.json, a folder, or --all DIR")
        lines = register(files, dry_run=args.dry_run)
    except (ValueError, SystemExit) as exc:
        print(str(exc) if str(exc).startswith("error") else f"error: {exc}", file=sys.stderr)
        return 2
    print("\n".join(lines))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
