"""Template router — copy this file to scaffold a new domain route module.

Replace every occurrence of "widget" / "Widget" with your entity name.

Steps:
1. Copy this file to ``app/api/routes/<your_entity>.py``.
2. Define your SQLAlchemy model and Pydantic schema.
3. Replace the placeholder types and logic below.
4. Register the router in ``app/main.py``.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.db.session import get_db
from app.schemas.common import Page, PageMeta

# ---------------------------------------------------------------------------
# Replace with your entity's SQLAlchemy model and Pydantic read-schema.
# ---------------------------------------------------------------------------
# from app.models.<module> import Widget
# from app.schemas.<module> import WidgetRead

router = APIRouter(prefix="/widgets", tags=["widgets"])

# Map URL ``sort`` query-param values to ORM column expressions.
# Add or remove columns to match your entity.
_SORT_COLS: dict[str, object] = {
    # "name": Widget.name,
    # "created_at": Widget.created_at,
}


@router.get("", response_model=Page[dict])
def list_widgets(
    # Add domain-specific filters here, e.g.:
    # category: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    sort: str = Query("created_at"),
    dir: Literal["asc", "desc"] = Query("desc"),
    db: Session = Depends(get_db),
) -> Page[dict]:
    """Return a paginated list of widgets with optional filtering and sorting.

    NOTE: Replace ``Page[dict]`` with ``Page[WidgetRead]`` once your Pydantic
    schema is defined.  Using a typed schema ensures the response contract is
    enforced by FastAPI's serialization layer.
    """
    # q = select(Widget)
    # if category:
    #     q = q.where(Widget.category == category)
    # sort_col = _SORT_COLS.get(sort, Widget.created_at)
    # total = db.scalar(select(func.count()).select_from(q.order_by(None).subquery())) or 0
    # items = db.scalars(
    #     q.order_by(sort_col.desc() if dir == "desc" else sort_col.asc())
    #     .offset((page - 1) * page_size)
    #     .limit(page_size)
    # ).all()
    # return Page(
    #     items=[WidgetRead.model_validate(w) for w in items],
    #     meta=PageMeta(total=total, page=page, page_size=page_size),
    # )

    # Placeholder — remove once real model/schema are wired up.
    _ = (sort, dir, db, func.count, select, _SORT_COLS)
    total = 0
    return Page(items=[], meta=PageMeta(total=total, page=page, page_size=page_size))


@router.get("/{widget_id}", response_model=dict)
def get_widget(widget_id: str, db: Session = Depends(get_db)) -> dict:
    """Return a single widget by ID, or raise 404."""
    # widget = db.scalar(select(Widget).where(Widget.id == widget_id))
    # if widget is None:
    #     raise NotFoundError(f"Widget '{widget_id}' not found.")
    # return WidgetRead.model_validate(widget)

    # Placeholder — remove once real model/schema are wired up.
    _ = (widget_id, db, NotFoundError)
    raise NotFoundError(f"Widget '{widget_id}' not found.")
