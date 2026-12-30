"""
Authentication and roles, as in studybase.

* Passwords: scrypt from the standard library (``hash_password``).
* Tokens: JSON Web Tokens signed with JWT_SECRET (HS256), holding the user's
  email as ``sub``; the role is read from the database on every request, so a
  role change or a deactivation takes effect at once.
* AUTH_MODE (app.core.config.Settings): jwt, single-user or none.

Responses: no token 401; an expired token 401; an invalid token 403; too low
a role 403.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import logging
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import cache

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, settings
from app.db.session import get_db
from app.models.user import User

logger = logging.getLogger(__name__)

# Lowest first. The users table also allows "viewer", which no route uses.
ROLES = ("user", "admin")
_RANK = {role: i for i, role in enumerate(ROLES)}
MIN_PASSWORD_LENGTH = 12
#: The user that AUTH_MODE=none acts as.
LOCAL_USER = "local@localhost"
#: A stored password that matches nothing (single-user and none mode users).
NO_PASSWORD = "!"

# ── Passwords ───────────────────────────────────────────────────────────────

_SCRYPT = {"n": 2**14, "r": 8, "p": 1}


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, dklen=32, **_SCRYPT)
    b64 = base64.b64encode
    return "scrypt${n}${r}${p}${salt}${hash}".format(
        **_SCRYPT, salt=b64(salt).decode(), hash=b64(digest).decode()
    )


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
    except ValueError:
        return False
    if scheme != "scrypt":
        return False
    candidate = hashlib.scrypt(
        password.encode(), salt=base64.b64decode(salt), dklen=32, n=int(n), r=int(r), p=int(p)
    )
    return hmac.compare_digest(candidate, base64.b64decode(digest))


# ── Tokens ──────────────────────────────────────────────────────────────────


@cache
def _process_secret() -> str:
    logger.warning("JWT_SECRET is not set: using a random secret; logins end on restart.")
    return secrets.token_urlsafe(48)


def _secret(config: Settings) -> str:
    return config.jwt_secret or _process_secret()


def issue_token(email: str, config: Settings) -> tuple[str, int]:
    """A signed token for ``email`` and its lifetime in seconds."""
    lifetime = config.jwt_expire_minutes * 60
    now = datetime.now(UTC)
    claims = {"sub": email, "iat": now, "exp": now + timedelta(seconds=lifetime)}
    return jwt.encode(claims, _secret(config), algorithm="HS256"), lifetime


# ── Users ───────────────────────────────────────────────────────────────────


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.query(User).filter(User.email == email).first()


def create_user(
    db: Session, email: str, password: str, role: str = "user", display_name: str | None = None
) -> User:
    if role not in _RANK:
        raise ValueError(f"role must be one of {', '.join(ROLES)}")
    user = User(
        email=email,
        hashed_password=hash_password(password),
        role=role,
        display_name=display_name,
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user


def ensure_admin(db: Session, config: Settings) -> bool:
    """jwt mode: create ADMIN_USERNAME as an admin unless that user exists."""
    if config.auth_mode != "jwt" or not config.admin_username or not config.admin_password:
        return False
    if get_user_by_email(db, config.admin_username) is not None:
        return False
    create_user(db, config.admin_username, config.admin_password, "admin")
    db.commit()
    logger.info("Created the first admin user %r.", config.admin_username)
    return True


def _account(db: Session, email: str) -> User:
    """The users row of a single-user or none mode principal, made on first use.

    Jobs and preferences point at a user, in every mode.
    """
    user = get_user_by_email(db, email)
    if user is None:
        user = User(email=email, hashed_password=NO_PASSWORD, role="admin", is_active=True)
        db.add(user)
        db.commit()
    return user


@dataclass(frozen=True)
class Principal:
    id: str
    email: str
    role: str

    def has(self, role: str) -> bool:
        return _RANK.get(self.role, -1) >= _RANK[role]

    @property
    def is_admin(self) -> bool:
        return self.has("admin")


def _principal(user: User) -> Principal:
    return Principal(user.id, user.email, user.role)


def authenticate(db: Session, username: str, password: str, config: Settings) -> Principal | None:
    """The principal for a correct username (email) and password, else None."""
    if config.auth_mode == "single-user":
        ok = (
            config.admin_username is not None
            and config.admin_password is not None
            and hmac.compare_digest(username, config.admin_username)
            and hmac.compare_digest(password, config.admin_password)
        )
        return _principal(_account(db, username)) if ok else None
    if config.auth_mode != "jwt":
        return None
    user = get_user_by_email(db, username)
    if user is None:
        # Spend the same time as a real check, so unknown names are not revealed.
        verify_password(password, hash_password("not-a-real-password"))
        return None
    if not user.is_active or not verify_password(password, user.hashed_password):
        return None
    return _principal(user)


# ── Dependencies ────────────────────────────────────────────────────────────

_bearer = HTTPBearer(auto_error=False)


def _is_local(request: Request) -> bool:
    host = request.client.host if request.client else ""
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return host in {"localhost", "testclient"}


def current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> Principal:
    """The authenticated caller; 401 without a token, 403 with a bad one."""
    if settings.auth_mode == "none":
        if _is_local(request):
            return _principal(_account(db, LOCAL_USER))
        raise HTTPException(status_code=403, detail="AUTH_MODE=none accepts local requests only.")
    if credentials is None:
        raise HTTPException(
            status_code=401, detail="Not logged in.", headers={"WWW-Authenticate": "Bearer"}
        )
    try:
        claims = jwt.decode(credentials.credentials, _secret(settings), algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=401,
            detail="The login has expired; log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=403, detail="Invalid token.") from None
    email = claims.get("sub")
    if settings.auth_mode == "single-user":
        if not email or email != settings.admin_username:
            raise HTTPException(status_code=403, detail="Invalid token.")
        return _principal(_account(db, email))
    user = get_user_by_email(db, email) if email else None
    if user is None or not user.is_active:
        raise HTTPException(status_code=403, detail="This user no longer has access.")
    return _principal(user)


def require_role(role: str):
    """A dependency: the caller, who must have at least ``role``."""
    if role not in _RANK:
        raise ValueError(role)

    def check(user: Principal = Depends(current_user)) -> Principal:
        if not user.has(role):
            raise HTTPException(status_code=403, detail=f"This needs the {role} role.")
        return user

    check.__name__ = f"require_{role}"
    return check


require_user = require_role("user")
require_admin = require_role("admin")
