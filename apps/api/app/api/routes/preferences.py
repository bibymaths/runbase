"""User preference routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.settings import UserPreference
from app.schemas.settings import UserPreferenceRead, UserPreferenceUpdate

router = APIRouter(prefix="/preferences", tags=["preferences"])

# TODO: Replace with real user extraction from auth token before production.
_STUB_USER_ID = "00000000-0000-0000-0000-000000000000"


@router.get("", response_model=UserPreferenceRead | None)
def get_preferences(db: Session = Depends(get_db)) -> UserPreferenceRead | None:
    pref = db.query(UserPreference).filter(UserPreference.user_id == _STUB_USER_ID).first()
    if not pref:
        return None
    return UserPreferenceRead.model_validate(pref)


@router.put("", response_model=UserPreferenceRead)
def update_preferences(
    body: UserPreferenceUpdate,
    db: Session = Depends(get_db),
) -> UserPreferenceRead:
    pref = db.query(UserPreference).filter(UserPreference.user_id == _STUB_USER_ID).first()
    if not pref:
        pref = UserPreference(user_id=_STUB_USER_ID)
        db.add(pref)

    update_data = body.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(pref, field, value)

    db.commit()
    db.refresh(pref)
    return UserPreferenceRead.model_validate(pref)
