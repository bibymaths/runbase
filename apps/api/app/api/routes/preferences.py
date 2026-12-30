"""User preference routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models.settings import UserPreference
from app.schemas.common import SuccessResponse
from app.schemas.settings import UserPreferenceRead, UserPreferenceUpdate

router = APIRouter(prefix="/preferences", tags=["preferences"])

# TODO: Replace with real user extraction from auth token before production.
_STUB_USER_ID = "00000000-0000-0000-0000-000000000000"


@router.get(
    "",
    response_model=UserPreferenceRead,
    summary="Get current user preferences",
    description=(
        "Return the preferences of the authenticated user; the defaults (with a null id) "
        "when none are saved."
    ),
)
def get_preferences(db: Session = Depends(get_db)) -> UserPreferenceRead:
    """Fetch the current user's display preferences."""
    pref = db.query(UserPreference).filter(UserPreference.user_id == _STUB_USER_ID).first()
    if not pref:
        # The schema's defaults, in memory; nothing is written until a PUT.
        return UserPreferenceRead(user_id=_STUB_USER_ID, accent_color=settings.accent_color)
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
) -> UserPreferenceRead:
    """Upsert the current user's display preferences."""
    pref = db.query(UserPreference).filter(UserPreference.user_id == _STUB_USER_ID).first()
    if not pref:
        pref = UserPreference(user_id=_STUB_USER_ID)
        db.add(pref)

    # A null field means "leave as is": the columns are NOT NULL.
    update_data = body.model_dump(exclude_unset=True, exclude_none=True)
    for field, value in update_data.items():
        setattr(pref, field, value)

    db.commit()
    db.refresh(pref)
    return UserPreferenceRead.model_validate(pref)


@router.delete(
    "",
    response_model=SuccessResponse,
    summary="Reset current user preferences",
    description="Delete the preference record for the authenticated user, restoring all defaults.",
)
def reset_preferences(db: Session = Depends(get_db)) -> SuccessResponse:
    """Delete the current user's preference record."""
    pref = db.query(UserPreference).filter(UserPreference.user_id == _STUB_USER_ID).first()
    if pref:
        db.delete(pref)
        db.commit()
    return SuccessResponse(message="Preferences reset to defaults.")
