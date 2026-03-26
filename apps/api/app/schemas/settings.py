"""Settings / preferences Pydantic schemas."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict


class UserPreferenceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    theme: str = "system"
    accent_color: str = "turquoise"
    particles_enabled: bool = True
    created_at: str | None = None
    updated_at: str | None = None


class UserPreferenceUpdate(BaseModel):
    theme: str | None = None
    accent_color: str | None = None
    particles_enabled: bool | None = None


class AppSettingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    key: str
    value_json: dict[str, Any] | None = None
    updated_at: str | None = None
