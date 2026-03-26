"""Shared Pydantic schemas — pagination, enums, generic wrappers."""

from __future__ import annotations

from enum import Enum
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


# ── Enums ───────────────────────────────────────────────────────────────────


class JobStatus(str, Enum):
    pending = "pending"
    queued = "queued"
    running = "running"
    succeeded = "succeeded"
    failed = "failed"
    cancelled = "cancelled"
    timed_out = "timed_out"


class RuntimeType(str, Enum):
    python = "python"
    cpp = "cpp"


class InstallMode(str, Enum):
    submodule = "submodule"
    pypi = "pypi"
    binary = "binary"


# ── Pagination ──────────────────────────────────────────────────────────────


class PageMeta(BaseModel):
    page: int
    per_page: int
    total: int
    total_pages: int


class Page(BaseModel, Generic[T]):
    items: list[T]
    meta: PageMeta


# ── Standard responses ──────────────────────────────────────────────────────


class ErrorResponse(BaseModel):
    detail: str


class SuccessResponse(BaseModel):
    ok: bool = True
    message: str = ""


class HealthResponse(BaseModel):
    status: str
    database: str | None = None
