"""Tool routes — delegates to tool_service for business logic."""

from __future__ import annotations

import math

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import Principal, require_admin, require_user
from app.core.errors import AppError
from app.db.session import get_db
from app.models.tool import Tool, ToolVersion
from app.schemas.common import Page, PageMeta, SuccessResponse
from app.schemas.tool import (
    ToolCreate,
    ToolRead,
    ToolSummary,
    ToolUpdate,
    ToolVersionCreate,
    ToolVersionRead,
)
from app.services import audit_service, tool_service

# Reading needs a login; registering and changing tools needs an admin.
router = APIRouter(prefix="/tools", tags=["tools"], dependencies=[Depends(require_user)])


@router.get(
    "",
    response_model=Page[ToolSummary],
    summary="List tools",
    description="Return a paginated, optionally filtered list of registered tools.",
)
def list_tools(
    page: int = Query(1, ge=1, description="Page number (1-based)."),
    per_page: int = Query(20, ge=1, le=100, description="Items per page."),
    active_only: bool = Query(True, description="When true, exclude inactive/deleted tools."),
    db: Session = Depends(get_db),
) -> Page[ToolSummary]:
    """List all registered tools with optional active-only filtering."""
    q = db.query(Tool)
    if active_only:
        q = q.filter(Tool.is_active.is_(True))
    total = q.with_entities(func.count(Tool.id)).scalar() or 0
    rows = q.order_by(Tool.name).offset((page - 1) * per_page).limit(per_page).all()
    return Page(
        items=[ToolSummary.model_validate(r) for r in rows],
        meta=PageMeta(
            page=page,
            per_page=per_page,
            total=total,
            total_pages=max(1, math.ceil(total / per_page)),
        ),
    )


@router.get(
    "/{slug}",
    response_model=ToolRead,
    summary="Get tool by slug",
    responses={404: {"description": "Tool not found"}},
)
def get_tool(slug: str, db: Session = Depends(get_db)) -> ToolRead:
    """Fetch the full detail record for a single tool."""
    tool = tool_service.get_tool_by_slug(db, slug)
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found.")
    return ToolRead.model_validate(tool)


@router.get(
    "/{slug}/versions",
    response_model=list[ToolVersionRead],
    summary="List tool versions",
    responses={404: {"description": "Tool not found"}},
)
def list_tool_versions(slug: str, db: Session = Depends(get_db)) -> list[ToolVersionRead]:
    """Return all registered versions for a tool, newest first."""
    tool = tool_service.get_tool_by_slug(db, slug)
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found.")
    versions = (
        db.query(ToolVersion)
        .filter(ToolVersion.tool_id == tool.id)
        .order_by(ToolVersion.created_at.desc())
        .all()
    )
    return [ToolVersionRead.model_validate(v) for v in versions]


@router.post(
    "",
    response_model=ToolRead,
    status_code=201,
    summary="Register a tool",
    responses={409: {"description": "Slug already exists"}},
)
def create_tool(
    body: ToolCreate, db: Session = Depends(get_db), user: Principal = Depends(require_admin)
) -> ToolRead:
    """Register a new tool. The slug must be globally unique."""
    try:
        tool = tool_service.create_tool(db, body)
    except AppError:
        raise
    audit_service.record(db, user, "tool.create", "tool", tool.slug)
    return ToolRead.model_validate(tool)


@router.patch(
    "/{slug}",
    response_model=ToolRead,
    summary="Update a tool",
    responses={404: {"description": "Tool not found"}},
)
def update_tool(
    slug: str,
    body: ToolUpdate,
    db: Session = Depends(get_db),
    user: Principal = Depends(require_admin),
) -> ToolRead:
    """Apply partial updates to an existing tool record."""
    try:
        tool = tool_service.update_tool(db, slug, body)
    except AppError:
        raise
    audit_service.record(
        db, user, "tool.update", "tool", slug, {"fields": sorted(body.model_fields_set)}
    )
    return ToolRead.model_validate(tool)


@router.delete(
    "/{slug}",
    response_model=SuccessResponse,
    summary="Deactivate a tool",
    responses={404: {"description": "Tool not found"}},
)
def delete_tool(
    slug: str, db: Session = Depends(get_db), user: Principal = Depends(require_admin)
) -> SuccessResponse:
    """Soft-delete a tool by marking it inactive.

    The tool record is retained for historical job references.
    Use ``PATCH /{slug}`` with ``is_active=true`` to re-enable.
    """
    try:
        tool_service.delete_tool(db, slug)
    except AppError:
        raise
    audit_service.record(db, user, "tool.deactivate", "tool", slug)
    return SuccessResponse(message=f"Tool '{slug}' deactivated.")


@router.post(
    "/{slug}/versions",
    response_model=ToolVersionRead,
    status_code=201,
    summary="Add a tool version",
    responses={404: {"description": "Tool not found"}},
)
def create_tool_version(
    slug: str,
    body: ToolVersionCreate,
    db: Session = Depends(get_db),
    user: Principal = Depends(require_admin),
) -> ToolVersionRead:
    """Register a new version entry for an existing tool."""
    tool = tool_service.get_tool_by_slug(db, slug)
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found.")
    try:
        version = tool_service.create_tool_version(db, tool.id, body.model_dump())
    except AppError:
        raise
    audit_service.record(
        db, user, "tool.version.create", "tool", slug, {"version": body.version_label}
    )
    return ToolVersionRead.model_validate(version)
