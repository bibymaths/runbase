"""Tool routes — delegates to tool_service for business logic."""

from __future__ import annotations

import math

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.errors import AlgoCellError
from app.db.session import get_db
from app.models.tool import Tool, ToolVersion
from app.schemas.common import Page, PageMeta
from app.schemas.tool import ToolCreate, ToolRead, ToolSummary, ToolUpdate, ToolVersionRead
from app.services import tool_service

router = APIRouter(prefix="/tools", tags=["tools"])


@router.get("", response_model=Page[ToolSummary])
def list_tools(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    active_only: bool = Query(True),
    db: Session = Depends(get_db),
) -> Page[ToolSummary]:
    total = db.query(func.count(Tool.id)).scalar() or 0
    rows = (
        db.query(Tool)
        .order_by(Tool.name)
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return Page(
        items=[ToolSummary.model_validate(r) for r in rows],
        meta=PageMeta(
            page=page,
            per_page=per_page,
            total=total,
            total_pages=max(1, math.ceil(total / per_page)),
        ),
    )


@router.get("/{slug}", response_model=ToolRead)
def get_tool(slug: str, db: Session = Depends(get_db)) -> ToolRead:
    tool = tool_service.get_tool_by_slug(db, slug)
    if not tool:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="Tool not found.")
    return ToolRead.model_validate(tool)


@router.get("/{slug}/versions", response_model=list[ToolVersionRead])
def list_tool_versions(slug: str, db: Session = Depends(get_db)) -> list[ToolVersionRead]:
    tool = tool_service.get_tool_by_slug(db, slug)
    if not tool:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="Tool not found.")
    versions = (
        db.query(ToolVersion)
        .filter(ToolVersion.tool_id == tool.id)
        .order_by(ToolVersion.created_at.desc())
        .all()
    )
    return [ToolVersionRead.model_validate(v) for v in versions]


@router.post("", response_model=ToolRead, status_code=201)
def create_tool(body: ToolCreate, db: Session = Depends(get_db)) -> ToolRead:
    try:
        tool = tool_service.create_tool(db, body)
    except AlgoCellError:
        raise
    return ToolRead.model_validate(tool)


@router.patch("/{slug}", response_model=ToolRead)
def update_tool(slug: str, body: ToolUpdate, db: Session = Depends(get_db)) -> ToolRead:
    try:
        tool = tool_service.update_tool(db, slug, body)
    except AlgoCellError:
        raise
    return ToolRead.model_validate(tool)
