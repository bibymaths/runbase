"""Shared route dependencies: the caller and the role checks (see app.auth)."""

from app.auth import Principal, current_user, require_admin, require_role, require_user

__all__ = ["Principal", "current_user", "require_admin", "require_role", "require_user"]
