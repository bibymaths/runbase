"""Pydantic schemas — common types and pagination."""

from __future__ import annotations

from pydantic import BaseModel


class PageMeta(BaseModel):
    total: int
    page: int
    page_size: int


class Page[T](BaseModel):
    items: list[T]
    meta: PageMeta


class HealthResponse(BaseModel):
    status: str = "ok"
