"""Tool repository — data-access layer for Tool and ToolVersion."""

from __future__ import annotations

from app.models.tool import Tool, ToolVersion

from .base import BaseRepository


class ToolRepository(BaseRepository):
    def get_by_id(self, tool_id: str) -> Tool | None:
        return self.db.query(Tool).filter(Tool.id == tool_id).first()

    def get_by_slug(self, slug: str) -> Tool | None:
        return self.db.query(Tool).filter(Tool.slug == slug).first()

    def list_all(self, *, active_only: bool = True) -> list[Tool]:
        q = self.db.query(Tool)
        if active_only:
            q = q.filter(Tool.is_active.is_(True))
        return q.order_by(Tool.name).all()

    def count(self, *, active_only: bool = False) -> int:
        filters = []
        if active_only:
            filters.append(Tool.is_active.is_(True))
        return self._count(Tool, *filters)

    def create(self, **kwargs) -> Tool:  # noqa: ANN003
        tool = Tool(**kwargs)
        self.db.add(tool)
        return self._commit_and_refresh(tool)

    def update(self, tool: Tool, **fields) -> Tool:  # noqa: ANN003
        for k, v in fields.items():
            setattr(tool, k, v)
        return self._commit_and_refresh(tool)

    def list_versions(self, tool_id: str) -> list[ToolVersion]:
        return (
            self.db.query(ToolVersion)
            .filter(ToolVersion.tool_id == tool_id)
            .order_by(ToolVersion.created_at.desc())
            .all()
        )

    def create_version(self, **kwargs) -> ToolVersion:  # noqa: ANN003
        version = ToolVersion(**kwargs)
        self.db.add(version)
        return self._commit_and_refresh(version)
