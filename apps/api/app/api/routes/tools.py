"""Tool routes."""

from __future__ import annotations

import math

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.tool import Tool, ToolVersion
from app.schemas.common import Page, PageMeta
from app.schemas.tool import ToolCreate, ToolRead, ToolSummary, ToolVersionRead

router = APIRouter(prefix="/tools", tags=["tools"])


@router.get("", response_model=Page[ToolSummary])
def list_tools(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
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
    tool = db.query(Tool).filter(Tool.slug == slug).first()
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found.")
    return ToolRead.model_validate(tool)


@router.get("/{slug}/versions", response_model=list[ToolVersionRead])
def list_tool_versions(slug: str, db: Session = Depends(get_db)) -> list[ToolVersionRead]:
    tool = db.query(Tool).filter(Tool.slug == slug).first()
    if not tool:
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
    existing = db.query(Tool).filter(Tool.slug == body.slug).first()
    if existing:
        raise HTTPException(status_code=409, detail="Tool slug already exists.")
    tool = Tool(**body.model_dump())
    db.add(tool)
    db.commit()
    db.refresh(tool)
    return ToolRead.model_validate(tool)
