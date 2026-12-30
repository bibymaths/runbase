"""Settings / preferences Pydantic schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.core.enums import Theme


class UserPreferenceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    # None while nothing is saved (GET returns the defaults below).
    id: UUID | None = None
    user_id: UUID
    theme: str = Field("system", description="UI theme: 'light', 'dark', or 'system'.")
    accent_color: str = Field("turquoise", description="Named accent colour for the UI.")
    particles_enabled: bool = Field(
        True, description="Whether the background particle effect is shown."
    )
    created_at: datetime | None = None
    updated_at: datetime | None = None


class UserPreferenceUpdate(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {"theme": "dark", "accent_color": "violet", "particles_enabled": False}
        }
    )

    theme: Theme | None = Field(None, description="UI theme: 'light', 'dark', or 'system'.")
    accent_color: str | None = Field(None, max_length=20, description="Named accent colour.")
    particles_enabled: bool | None = Field(None, description="Toggle background particle effect.")


class AppSettingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID  # ← was str
    key: str = Field(..., description="Dot-namespaced setting key, e.g. 'scheduler.max_workers'.")
    value_json: dict[str, Any] | None = Field(None, description="JSON value for this setting.")
    updated_at: datetime | None = None  # ← was str


class AppSettingUpsert(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {"value_json": {"max_workers": 4, "poll_interval_seconds": 5}}
        }
    )

    value_json: dict[str, Any] | None = Field(
        None, description="Arbitrary JSON value; pass null to clear."
    )
