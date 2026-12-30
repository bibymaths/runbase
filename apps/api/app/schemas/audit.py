"""Audit log schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class AuditLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime | None = None
    user_email: str
    user_role: str
    action: str
    entity_type: str | None = None
    entity_id: str | None = None
    detail_json: dict[str, Any] | None = None
