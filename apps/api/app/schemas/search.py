"""Pydantic schemas for search."""

from __future__ import annotations

from pydantic import BaseModel


class SearchRequest(BaseModel):
    query: str = ""
    entity_type: str | None = None   # study | protein | job | feature …
    modality: str | None = None
    condition: str | None = None
    study_id: str | None = None
    status: str | None = None
    page: int = 1
    page_size: int = 20


class SearchResultItem(BaseModel):
    id: str
    entity_type: str
    title: str
    subtitle: str | None = None
    url: str | None = None


class SearchResponse(BaseModel):
    items: list[SearchResultItem]
    total: int
    page: int
    page_size: int
