"""Base repository class with shared query helpers."""

from __future__ import annotations

from typing import Any, TypeVar

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.base import Base

M = TypeVar("M", bound=Base)


class BaseRepository:
    """Minimal base providing a session reference and common utilities.

    Transaction boundaries (commit/rollback) are the responsibility of the
    service layer or caller.  Repositories only flush and refresh to make
    in-memory state consistent without prematurely committing.
    """

    def __init__(self, db: Session) -> None:
        self.db = db

    # -- helpers -----------------------------------------------------------

    def _count(self, model: type[M], *filters: Any) -> int:
        q = select(func.count()).select_from(model)
        for f in filters:
            q = q.where(f)
        return self.db.execute(q).scalar_one()

    def _flush_and_refresh(self, instance: M) -> M:
        """Flush pending changes and refresh the instance from the DB.

        Does **not** commit.  Callers are responsible for calling
        ``db.commit()`` (or ``db.rollback()``) to finalize the transaction.
        """
        self.db.flush()
        self.db.refresh(instance)
        return instance
