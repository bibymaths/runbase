"""User preference routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import Principal, require_user
from app.core.config import settings
from app.db.session import get_db
from app.models.settings import UserPreference
from app.schemas.common import SuccessResponse
from app.schemas.settings import UserPreferenceRead, UserPreferenceUpdate
from app.services import audit_service

# The caller's own preferences.
router = APIRouter(prefix="/preferences", tags=["preferences"])


@router.get(
    "",
    response_model=UserPreferenceRead,
    summary="Get current user preferences",
    description=(
        "Return the preferences of the authenticated user; the defaults (with a null id) "
        "when none are saved."
    ),
)
def get_preferences(
    db: Session = Depends(get_db), user: Principal = Depends(require_user)
) -> UserPreferenceRead:
    """Fetch the current user's display preferences."""
    pref = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    if not pref:
        # The schema's defaults, in memory; nothing is written until a PUT.
        return UserPreferenceRead(user_id=user.id, accent_color=settings.accent_color)
    return UserPreferenceRead.model_validate(pref)


@router.put(
    "",
    response_model=UserPreferenceRead,
    summary="Update current user preferences",
    description="Create or update display preferences for the authenticated user.",
)
def update_preferences(
    body: UserPreferenceUpdate,
    db: Session = Depends(get_db),
    user: Principal = Depends(require_user),
) -> UserPreferenceRead:
    """Upsert the current user's display preferences."""
    pref = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    if not pref:
        pref = UserPreference(user_id=user.id)
        db.add(pref)

    # A null field means "leave as is": the columns are NOT NULL.
    update_data = body.model_dump(exclude_unset=True, exclude_none=True)
    for field, value in update_data.items():
        setattr(pref, field, value)

    db.commit()
    audit_service.record(db, user, "preferences.update", "user", user.id, update_data)
    db.refresh(pref)
    return UserPreferenceRead.model_validate(pref)


@router.delete(
    "",
    response_model=SuccessResponse,
    summary="Reset current user preferences",
    description="Delete the preference record for the authenticated user, restoring all defaults.",
)
def reset_preferences(
    db: Session = Depends(get_db), user: Principal = Depends(require_user)
) -> SuccessResponse:
    """Delete the current user's preference record."""
    pref = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    if pref:
        db.delete(pref)
        db.commit()
    audit_service.record(db, user, "preferences.reset", "user", user.id)
    return SuccessResponse(message="Preferences reset to defaults.")
