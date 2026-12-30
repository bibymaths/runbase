"""Auth routes: log in, log out, who am I."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import auth
from app.api.deps import Principal, current_user
from app.core.config import settings
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import SuccessResponse
from app.schemas.user import LoginRequest, MeRead, TokenResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Log in",
    responses={401: {"description": "Wrong username or password, or an inactive user"}},
)
def login(body: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Check the password and issue a token (``Authorization: Bearer <token>``)."""
    if settings.auth_mode == "none":
        raise HTTPException(status_code=409, detail="AUTH_MODE=none needs no login.")
    principal = auth.authenticate(db, body.login, body.password, settings)
    if principal is None:
        raise HTTPException(status_code=401, detail="Wrong username or password.")
    token, lifetime = auth.issue_token(principal.email, settings)
    return TokenResponse(access_token=token, expires_in=lifetime)


@router.post("/logout", response_model=SuccessResponse, summary="Log out")
def logout() -> SuccessResponse:
    """Tokens are not stored: the client forgets its token, which then expires."""
    return SuccessResponse(message="Logged out.")


@router.get("/me", response_model=MeRead, summary="The logged-in user")
def me(user: Principal = Depends(current_user), db: Session = Depends(get_db)) -> MeRead:
    row = db.get(User, user.id)
    return MeRead(
        id=user.id,
        email=user.email,
        display_name=row.display_name if row else None,
        role=user.role,
        auth_mode=settings.auth_mode,
    )
