"""Record the API's writes in the audit log (#27)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.auth import Principal
from app.models.audit import AuditLog


def record(
    db: Session,
    user: Principal,
    action: str,
    entity_type: str | None = None,
    entity_id: str | None = None,
    detail: dict[str, Any] | None = None,
) -> AuditLog:
    """Add and commit one audit row for a write by ``user``."""
    row = AuditLog(
        # Set here, to the microsecond: rows written in one second keep their order.
        created_at=datetime.now(UTC),
        user_email=user.email,
        user_role=user.role,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        detail_json=detail,
    )
    db.add(row)
    db.commit()
    return row
