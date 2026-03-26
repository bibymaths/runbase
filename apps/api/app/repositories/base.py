"""Base repository class with shared query helpers."""

from __future__ import annotations

from typing import TypeVar

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.base import Base

M = TypeVar("M", bound=Base)


class BaseRepository:
    """Minimal base providing a session reference and common utilities."""

    def __init__(self, db: Session) -> None:
        self.db = db

    # -- helpers -----------------------------------------------------------

    def _count(self, model: type[M], *filters) -> int:  # noqa: ANN002
        q = select(func.count()).select_from(model)
        for f in filters:
            q = q.where(f)
        return self.db.execute(q).scalar_one()

    def _commit_and_refresh(self, instance: M) -> M:
        self.db.commit()
        self.db.refresh(instance)
        return instance
