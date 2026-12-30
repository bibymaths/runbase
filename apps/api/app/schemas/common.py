"""Shared Pydantic schemas — pagination, enums, generic wrappers."""

from __future__ import annotations

from pydantic import BaseModel

from app.core.enums import InstallMode, JobStatus, RuntimeType

# Re-export enums so existing imports from schemas.common keep working.
__all__ = [
    "JobStatus",
    "RuntimeType",
    "InstallMode",
    "PageMeta",
    "Page",
    "ErrorResponse",
    "SuccessResponse",
    "HealthResponse",
]


# ── Pagination ──────────────────────────────────────────────────────────────


class PageMeta(BaseModel):
    page: int
    per_page: int
    total: int
    total_pages: int


class Page[T](BaseModel):
    items: list[T]
    meta: PageMeta


# ── Standard responses ──────────────────────────────────────────────────────


class ErrorResponse(BaseModel):
    code: str
    detail: str


class SuccessResponse(BaseModel):
    ok: bool = True
    message: str = ""


class HealthResponse(BaseModel):
    status: str
    database: str | None = None
