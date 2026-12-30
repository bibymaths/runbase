"""Create a user (AUTH_MODE=jwt), for example the first admin.

    cd apps/api
    uv run python scripts/create_user.py --email ada@example.org --role admin

The password is asked for (or read from standard input with
--password-stdin); it needs at least 12 characters. The database is
DATABASE_URL, migrated first.
"""

from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from app import auth  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.db.migrate import upgrade_head  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--email", required=True, help="The login name")
    parser.add_argument("--role", choices=auth.ROLES, default="user")
    parser.add_argument("--display-name")
    parser.add_argument("--password-stdin", action="store_true", help="Read the password")
    args = parser.parse_args(argv)

    if args.password_stdin:
        password = sys.stdin.readline().rstrip("\n")
    else:
        password = getpass.getpass("Password: ")
        if getpass.getpass("Again: ") != password:
            print("The passwords differ.", file=sys.stderr)
            return 2
    if len(password) < auth.MIN_PASSWORD_LENGTH:
        print(f"The password needs {auth.MIN_PASSWORD_LENGTH}+ characters.", file=sys.stderr)
        return 2

    upgrade_head(settings.database_url)
    db = SessionLocal()
    try:
        if auth.get_user_by_email(db, args.email) is not None:
            print(f"{args.email} already exists.", file=sys.stderr)
            return 1
        auth.create_user(db, args.email, password, args.role, args.display_name)
        db.commit()
    finally:
        db.close()
    print(f"Created {args.role} {args.email}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
