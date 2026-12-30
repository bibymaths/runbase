"""Auth routes — stub implementations for MVP."""

from __future__ import annotations

from fastapi import APIRouter

from app.schemas.common import SuccessResponse
from app.schemas.user import LoginRequest, TokenResponse, UserRead

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest) -> TokenResponse:
    # TODO: Replace with real credential validation + JWT before production.
    # This stub exists only for local development and must not be deployed.
    return TokenResponse(access_token="stub-token-for-development")


@router.post("/logout", response_model=SuccessResponse)
def logout() -> SuccessResponse:
    return SuccessResponse(message="Logged out.")


@router.get("/me", response_model=UserRead)
def me() -> UserRead:
    # Stub: return a mock user until auth middleware is wired
    return UserRead(
        id="00000000-0000-0000-0000-000000000000",
        email="dev@example.org",
        display_name="Dev User",
        role="admin",
        is_active=True,
    )
