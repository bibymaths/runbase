"""Tool management service — CRUD for tools and tool versions."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.models.tool import Tool, ToolVersion
from app.schemas.tool import ToolCreate, ToolUpdate
from app.services.validation import check_schema


def create_tool(db: Session, data: ToolCreate) -> Tool:
    """Register a new tool. Raises ConflictError if slug already exists."""
    existing = db.query(Tool).filter(Tool.slug == data.slug).first()
    if existing:
        raise ConflictError(f"Tool slug '{data.slug}' already exists.")
    check_schema(data.input_schema_json)

    tool = Tool(**data.model_dump())
    db.add(tool)
    db.commit()
    db.refresh(tool)
    return tool


def get_tool_by_slug(db: Session, slug: str) -> Tool | None:
    """Fetch a tool by its unique slug, or return None."""
    return db.query(Tool).filter(Tool.slug == slug).first()


def list_tools(db: Session, active_only: bool = True) -> list[Tool]:
    """Return all tools, optionally filtered to active tools only."""
    q = db.query(Tool)
    if active_only:
        q = q.filter(Tool.is_active.is_(True))
    return q.order_by(Tool.name).all()


def update_tool(db: Session, slug: str, data: ToolUpdate) -> Tool:
    """Apply partial updates to an existing tool."""
    tool = get_tool_by_slug(db, slug)
    if tool is None:
        raise NotFoundError(f"Tool '{slug}' not found.")

    update_fields = data.model_dump(exclude_unset=True)
    if "input_schema_json" in update_fields:
        check_schema(update_fields["input_schema_json"])
    for field, value in update_fields.items():
        setattr(tool, field, value)

    db.commit()
    db.refresh(tool)
    return tool


def delete_tool(db: Session, slug: str) -> None:
    """Soft-delete a tool by marking it inactive, or raise NotFoundError.

    Tools with associated jobs cannot be hard-deleted; they are deactivated
    so historical records remain intact.
    """
    tool = get_tool_by_slug(db, slug)
    if tool is None:
        raise NotFoundError(f"Tool '{slug}' not found.")
    tool.is_active = False
    db.commit()


def create_tool_version(db: Session, tool_id: str, data: dict) -> ToolVersion:
    """Add a new version record for the given tool.

    ``data`` must include at least ``version_label``.
    """
    tool = db.query(Tool).filter(Tool.id == tool_id).first()
    if tool is None:
        raise NotFoundError("Tool not found.")

    version = ToolVersion(tool_id=tool_id, **data)
    db.add(version)
    db.commit()
    db.refresh(version)
    return version
