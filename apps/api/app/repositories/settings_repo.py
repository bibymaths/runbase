"""Settings repository — data-access layer for AppSetting and UserPreference."""

from __future__ import annotations

from app.models.settings import AppSetting, UserPreference

from .base import BaseRepository


class SettingsRepository(BaseRepository):
    # -- AppSetting --------------------------------------------------------

    def get_setting(self, key: str) -> AppSetting | None:
        return self.db.query(AppSetting).filter(AppSetting.key == key).first()

    def list_settings(self) -> list[AppSetting]:
        return self.db.query(AppSetting).order_by(AppSetting.key).all()

    def upsert_setting(self, key: str, value_json: dict | None) -> AppSetting:
        setting = self.get_setting(key)
        if setting is None:
            setting = AppSetting(key=key, value_json=value_json)
            self.db.add(setting)
        else:
            setting.value_json = value_json
        return self._commit_and_refresh(setting)

    # -- UserPreference (delegated from UserRepository for convenience) ----

    def get_preference(self, user_id: str) -> UserPreference | None:
        return (
            self.db.query(UserPreference)
            .filter(UserPreference.user_id == user_id)
            .first()
        )
