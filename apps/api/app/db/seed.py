"""Start-up data: the first admin (ADMIN_USERNAME / ADMIN_PASSWORD, jwt mode)."""

from sqlalchemy.orm import Session

from app.auth import ensure_admin
from app.core.config import settings


def seed(db: Session) -> None:
    ensure_admin(db, settings)
