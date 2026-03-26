"""User repository — data-access layer for User and UserPreference."""

from __future__ import annotations

from typing import Any

from app.models.settings import UserPreference
from app.models.user import User

from .base import BaseRepository


class UserRepository(BaseRepository):
    def get_by_id(self, user_id: str) -> User | None:
        return self.db.query(User).filter(User.id == user_id).first()

    def get_by_email(self, email: str) -> User | None:
        return self.db.query(User).filter(User.email == email).first()

    def create(self, **kwargs: Any) -> User:
        user = User(**kwargs)
        self.db.add(user)
        return self._commit_and_refresh(user)

    def get_preference(self, user_id: str) -> UserPreference | None:
        return (
            self.db.query(UserPreference)
            .filter(UserPreference.user_id == user_id)
            .first()
        )

    def upsert_preference(self, user_id: str, **fields: Any) -> UserPreference:
        pref = self.get_preference(user_id)
        if pref is None:
            pref = UserPreference(user_id=user_id, **fields)
            self.db.add(pref)
        else:
            for k, v in fields.items():
                setattr(pref, k, v)
        return self._commit_and_refresh(pref)
