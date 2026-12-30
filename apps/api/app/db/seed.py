# apps/api/app/db/seed.py
from sqlalchemy.orm import Session

from app.models.user import User

STUB_USER_ID = "00000000-0000-0000-0000-000000000000"


def seed_dev_user(db: Session) -> None:
    print("🌱 seed_dev_user called")
    exists = db.query(User).filter(User.id == STUB_USER_ID).first()
    if not exists:
        print("🌱 inserting stub user")
        db.add(
            User(
                id=STUB_USER_ID,
                email="dev@example.org",
                hashed_password="stub-not-a-real-hash",  # ← add this
                display_name="Dev User",
                role="admin",
                is_active=True,
            )
        )
        db.commit()
        print("🌱 stub user inserted ✓")
