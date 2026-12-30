"""User Pydantic schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

# The same minimum as app.auth.MIN_PASSWORD_LENGTH.
MIN_PASSWORD_LENGTH = 12


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    display_name: str | None = None
    role: str = "user"
    is_active: bool = True
    created_at: datetime | None = None
    updated_at: datetime | None = None


class UserCreate(BaseModel):
    """A new user; the password is hashed before it is stored."""

    email: str = Field(..., min_length=3, max_length=320)
    password: str = Field(..., min_length=MIN_PASSWORD_LENGTH)
    display_name: str | None = Field(None, max_length=200)
    role: Literal["user", "admin"] = "user"


class UserUpdate(BaseModel):
    display_name: str | None = Field(None, max_length=200)
    role: Literal["user", "admin"] | None = None
    is_active: bool | None = None
    password: str | None = Field(None, min_length=MIN_PASSWORD_LENGTH)


class LoginRequest(BaseModel):
    """``username`` is the user's email (or ADMIN_USERNAME); ``email`` is accepted too."""

    username: str | None = None
    email: str | None = None
    password: str

    @model_validator(mode="after")
    def _one_name(self) -> LoginRequest:
        if not (self.username or self.email):
            raise ValueError("username (or email) is required")
        return self

    @property
    def login(self) -> str:
        return (self.username or self.email or "").strip()


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class MeRead(BaseModel):
    id: str
    email: str
    display_name: str | None = None
    role: str
    auth_mode: str
