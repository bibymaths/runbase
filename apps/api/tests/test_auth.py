"""Authentication, roles and the audit log (#27).

AUTH_MODE: jwt (default: users and passwords, login issues a JWT),
single-user (one admin from .env) or none (local requests only).
Roles: user (submits jobs) < admin.  Every write needs a role and records an
audit row with the user.
"""

from __future__ import annotations

import time
from itertools import count

import jwt as pyjwt
import pytest
from fastapi.testclient import TestClient

from app import auth
from app.core.config import Settings, settings
from app.main import app
from app.models.audit import AuditLog
from app.models.job import Job
from app.models.tool import Tool
from tests.conftest import TEST_JWT_SECRET, _SessionLocal

PASSWORD = "correct horse battery"
_n = count()


@pytest.fixture
def anon() -> TestClient:
    """A client with no token (the shared ``client`` logs in as an admin)."""
    return TestClient(app)


@pytest.fixture
def db():
    session = _SessionLocal()
    yield session
    session.close()


@pytest.fixture
def make_user(db):
    def make(role: str = "user", password: str = PASSWORD, active: bool = True):
        user = auth.create_user(db, f"{role}{next(_n)}@example.org", password, role)
        user.is_active = active
        db.commit()
        return user

    return make


def _login(c: TestClient, username: str, password: str = PASSWORD):
    return c.post("/auth/login", json={"username": username, "password": password})


def _headers(c: TestClient, user) -> dict[str, str]:
    resp = _login(c, user.email)
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


# ── Passwords and tokens ────────────────────────────────────────────────────


def test_password_hashes_are_salted_and_verifiable():
    a, b = auth.hash_password("pw-123456789"), auth.hash_password("pw-123456789")
    assert a != b and a.startswith("scrypt$")
    assert auth.verify_password("pw-123456789", a)
    assert not auth.verify_password("wrong", a)
    assert not auth.verify_password("pw-123456789", "not-a-hash")
    assert "pw-123456789" not in a


def test_login_and_me(anon, make_user):
    user = make_user("user")
    me = anon.get("/auth/me", headers=_headers(anon, user))
    assert me.status_code == 200
    body = me.json()
    assert body["email"] == user.email and body["role"] == "user"
    assert body["auth_mode"] == "jwt"


def test_login_accepts_email_as_the_field_name(anon, make_user):
    user = make_user()
    resp = anon.post("/auth/login", json={"email": user.email, "password": PASSWORD})
    assert resp.status_code == 200
    assert resp.json()["expires_in"] == settings.jwt_expire_minutes * 60


@pytest.mark.parametrize("case", ["wrong_password", "unknown_user", "inactive"])
def test_login_refusals_are_401(anon, make_user, case):
    user = make_user(active=case != "inactive")
    name = "nobody@example.org" if case == "unknown_user" else user.email
    password = "nope" if case == "wrong_password" else PASSWORD
    assert _login(anon, name, password).status_code == 401


def test_no_token_is_401(anon):
    resp = anon.get("/jobs")
    assert resp.status_code == 401
    assert resp.headers["www-authenticate"] == "Bearer"


def test_expired_token_is_401(anon, make_user):
    user = make_user()
    token = pyjwt.encode(
        {"sub": user.email, "exp": int(time.time()) - 10}, TEST_JWT_SECRET, algorithm="HS256"
    )
    resp = anon.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401
    assert "expired" in resp.json()["detail"]


def test_forged_token_is_403(anon, make_user):
    user = make_user()
    forged = pyjwt.encode(
        {"sub": user.email, "exp": int(time.time()) + 60}, "another-secret-" * 3, algorithm="HS256"
    )
    assert anon.get("/auth/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 403


def test_role_comes_from_the_database_not_the_token(anon, make_user, db):
    user = make_user("admin")
    headers = _headers(anon, user)
    user.role = "user"
    db.commit()
    assert anon.get("/auth/me", headers=headers).json()["role"] == "user"
    user.is_active = False
    db.commit()
    assert anon.get("/auth/me", headers=headers).status_code == 403


# ── Each role on each write endpoint ────────────────────────────────────────


def _records(db, owner_id: str) -> dict[str, str]:
    """A tool, a failed job of ``owner_id`` and an artifact, fresh for each case."""
    from app.models.artifact import Artifact
    from app.models.settings import AppSetting
    from app.models.sweep import Sweep

    n = next(_n)
    tool = Tool(slug=f"auth-tool-{n}", name="T", runtime_type="python", install_mode="pypi")
    db.add(tool)
    db.flush()
    job = Job(tool_id=tool.id, user_id=owner_id, status="failed", public_id=f"a{n:07d}")
    db.add(job)
    db.flush()
    sweep = Sweep(public_id=f"sw{n:07d}", tool_id=tool.id, user_id=owner_id)
    db.add(sweep)
    db.flush()
    db.add(
        Job(
            tool_id=tool.id,
            user_id=owner_id,
            status="failed",
            public_id=f"b{n:07d}",
            sweep_id=sweep.id,
        )
    )
    art = Artifact(job_id=job.id, file_name="x.txt")
    setting = AppSetting(key=f"del{n}", value_json={"a": 1})
    target = auth.create_user(db, f"target{n}@example.org", PASSWORD, "user")
    db.add_all([art, setting])
    db.commit()
    return {
        "tool": tool.slug,
        "job": job.public_id,
        "artifact": art.id,
        "target": target.id,
        "sweep": sweep.public_id,
        "n": str(n),
    }


TOOL = {"name": "T", "runtime_type": "python", "install_mode": "pypi"}
WRITES = [
    # (method, path, body, lowest role allowed, audit action)
    ("POST", "/tools", {"slug": "w-{n}", **TOOL}, "admin", "tool.create"),
    ("PATCH", "/tools/{tool}", {"name": "Renamed"}, "admin", "tool.update"),
    ("DELETE", "/tools/{tool}", None, "admin", "tool.deactivate"),
    ("POST", "/tools/{tool}/versions", {"version_label": "1.0"}, "admin", "tool.version.create"),
    ("POST", "/jobs", {"tool_slug": "{tool}"}, "user", "job.submit"),
    ("POST", "/jobs/{job}/retry", None, "user", "job.retry"),
    ("POST", "/sweeps", {"tool_slug": "{tool}", "grid": {"x": [1, 2]}}, "user", "sweep.submit"),
    ("POST", "/sweeps/{sweep}/cancel", None, "user", "sweep.cancel"),
    (
        "POST",
        "/pipelines",
        {
            "steps": [
                {"name": "a", "tool_slug": "{tool}"},
                {"name": "b", "tool_slug": "{tool}", "after": ["a"]},
            ]
        },
        "user",
        "pipeline.submit",
    ),
    ("POST", "/sweeps/{sweep}/retry", None, "user", "sweep.retry"),
    ("DELETE", "/artifacts/{artifact}", None, "admin", "artifact.delete"),
    ("PUT", "/preferences", {"theme": "dark"}, "user", "preferences.update"),
    ("DELETE", "/preferences", None, "user", "preferences.reset"),
    ("POST", "/admin/requeue-failed", None, "admin", "jobs.requeue_failed"),
    ("PUT", "/admin/settings/k{n}", {"value_json": {"a": 1}}, "admin", "setting.upsert"),
    ("DELETE", "/admin/settings/del{n}", None, "admin", "setting.delete"),
    ("PATCH", "/admin/users/{target}", {"display_name": "T"}, "admin", "user.update"),
    (
        "POST",
        "/admin/users",
        {"email": "new{n}@example.org", "password": "a long password 1", "role": "user"},
        "admin",
        "user.create",
    ),
]
RANK = {"user": 0, "admin": 1}
OK = {200, 201}


def _fill(value, ids):
    if isinstance(value, str):
        return value.format(**ids)
    if isinstance(value, dict):
        return {k: _fill(v, ids) for k, v in value.items()}
    if isinstance(value, list):
        return [_fill(v, ids) for v in value]
    return value


@pytest.mark.parametrize("role", ["anonymous", "user", "admin"])
@pytest.mark.parametrize(
    ("method", "path", "body", "needs", "action"), WRITES, ids=[f"{w[0]} {w[1]}" for w in WRITES]
)
def test_role_matrix(anon, make_user, db, role, method, path, body, needs, action):
    caller = make_user("user" if role == "anonymous" else role)
    ids = _records(db, owner_id=caller.id)
    headers = {} if role == "anonymous" else _headers(anon, caller)
    resp = anon.request(method, _fill(path, ids), json=_fill(body, ids), headers=headers)
    if role == "anonymous":
        assert resp.status_code == 401
    elif RANK[role] < RANK[needs]:
        assert resp.status_code == 403, resp.text
    else:
        assert resp.status_code in OK, resp.text
        db.expire_all()
        # Each case has a fresh caller, so their row is the one this request wrote.
        row = (
            db.query(AuditLog)
            .filter(AuditLog.action == action, AuditLog.user_email == caller.email)
            .first()
        )
        assert row is not None, action
        assert row.user_role == role


def test_cancel_needs_a_user_and_is_audited(anon, make_user, db):
    owner = make_user()
    ids = _records(db, owner_id=owner.id)
    job = db.query(Job).filter(Job.public_id == ids["job"]).one()
    job.status = "pending"
    db.commit()
    assert anon.post(f"/jobs/{ids['job']}/cancel").status_code == 401
    assert anon.post(f"/jobs/{ids['job']}/cancel", headers=_headers(anon, owner)).status_code == 200
    row = (
        db.query(AuditLog)
        .filter(AuditLog.action == "job.cancel", AuditLog.user_email == owner.email)
        .one()
    )
    assert row.entity_id == ids["job"]


def test_a_user_cannot_touch_another_users_job(anon, make_user, db):
    owner, other, admin = make_user(), make_user(), make_user("admin")
    ids = _records(db, owner_id=owner.id)
    assert anon.post(f"/jobs/{ids['job']}/retry", headers=_headers(anon, other)).status_code == 403
    assert anon.post(f"/jobs/{ids['job']}/retry", headers=_headers(anon, admin)).status_code == 201


def test_submitted_jobs_belong_to_their_user(anon, make_user, db):
    user = make_user()
    ids = _records(db, owner_id=user.id)
    resp = anon.post("/jobs", json={"tool_slug": ids["tool"]}, headers=_headers(anon, user))
    assert resp.json()["user_id"] == user.id


def test_admin_reads_need_the_admin_role(anon, make_user):
    headers = _headers(anon, make_user())
    for path in ("/admin/stats", "/admin/settings", "/admin/users", "/admin/audit-logs"):
        assert anon.get(path, headers=headers).status_code == 403, path


def test_reads_need_a_login_but_health_does_not(anon, make_user):
    assert anon.get("/health").status_code == 200
    assert anon.get("/health/db").status_code == 200
    for path in ("/tools", "/jobs", "/preferences"):
        assert anon.get(path).status_code == 401, path
        assert anon.get(path, headers=_headers(anon, make_user())).status_code == 200, path


def test_files_are_not_served_without_a_login(anon):
    assert anon.get("/files/").status_code == 404


# ── User management ─────────────────────────────────────────────────────────


def test_admin_manages_users(anon, make_user):
    headers = _headers(anon, make_user("admin"))
    created = anon.post(
        "/admin/users",
        json={"email": "managed@example.org", "password": "a long password 1", "role": "user"},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    assert "password" not in created.text
    uid = created.json()["id"]
    dup = anon.post(
        "/admin/users",
        json={"email": "managed@example.org", "password": "a long password 1"},
        headers=headers,
    )
    assert dup.status_code == 409
    assert (
        anon.patch(f"/admin/users/{uid}", json={"role": "admin"}, headers=headers).json()["role"]
        == "admin"
    )
    off = anon.patch(f"/admin/users/{uid}", json={"is_active": False}, headers=headers)
    assert off.json()["is_active"] is False
    assert _login(anon, "managed@example.org", "a long password 1").status_code == 401
    emails = [u["email"] for u in anon.get("/admin/users", headers=headers).json()]
    assert "managed@example.org" in emails


def test_short_passwords_and_unknown_roles_are_refused(anon, make_user):
    headers = _headers(anon, make_user("admin"))
    short = {"email": "s@example.org", "password": "short"}
    assert anon.post("/admin/users", json=short, headers=headers).status_code == 422
    viewer = {"email": "v@example.org", "password": "a long password 1", "role": "viewer"}
    assert anon.post("/admin/users", json=viewer, headers=headers).status_code == 422


# ── single-user and none modes ──────────────────────────────────────────────


@pytest.fixture
def mode(monkeypatch):
    def apply(**values):
        for key, value in values.items():
            monkeypatch.setattr(settings, key, value)

    return apply


def test_single_user_mode(anon, mode):
    mode(auth_mode="single-user", admin_username="boss", admin_password="a very long pw")
    assert _login(anon, "boss", "wrong").status_code == 401
    resp = _login(anon, "boss", "a very long pw")
    assert resp.status_code == 200
    headers = {"Authorization": f"Bearer {resp.json()['access_token']}"}
    me = anon.get("/auth/me", headers=headers).json()
    assert me["email"] == "boss" and me["role"] == "admin" and me["auth_mode"] == "single-user"
    # The admin owns jobs and preferences like any user.
    assert anon.put("/preferences", json={"theme": "dark"}, headers=headers).status_code == 200


def test_single_user_mode_has_no_user_management(anon, mode):
    mode(auth_mode="single-user", admin_username="boss", admin_password="a very long pw")
    resp = _login(anon, "boss", "a very long pw")
    headers = {"Authorization": f"Bearer {resp.json()['access_token']}"}
    assert anon.get("/admin/users", headers=headers).status_code == 409


@pytest.mark.parametrize(("host", "status"), [("127.0.0.1", 200), ("203.0.113.9", 403)])
def test_none_mode_trusts_local_requests_only(mode, host, status):
    mode(auth_mode="none")
    c = TestClient(app, client=(host, 1234))
    assert c.get("/admin/stats").status_code == status
    if status == 200:
        assert c.get("/auth/me").json()["role"] == "admin"


# ── Settings, production checks and bootstrap ───────────────────────────────


def _settings(**values) -> Settings:
    return Settings(_env_file=None, **values)


def test_default_mode_is_jwt():
    assert _settings().auth_mode == "jwt"


def test_production_jwt_needs_a_long_secret():
    base = {"environment": "production", "cors_origins": "https://jobs.example.org"}
    problems = _settings(**base, jwt_secret="short").production_problems()
    assert any("JWT_SECRET" in p for p in problems)
    assert _settings(**base, jwt_secret="s" * 32).production_problems() == []


def test_production_refuses_auth_mode_none():
    problems = _settings(environment="production", auth_mode="none").production_problems()
    assert any("AUTH_MODE" in p for p in problems)


def test_production_single_user_needs_credentials():
    problems = _settings(
        environment="production", auth_mode="single-user", jwt_secret="s" * 32
    ).production_problems()
    assert any("ADMIN_PASSWORD" in p for p in problems)


def test_bootstrap_creates_the_first_admin_once(db, mode):
    mode(admin_username="first@example.org", admin_password="first admin password")
    assert auth.ensure_admin(db, settings) is True
    assert auth.ensure_admin(db, settings) is False
    user = auth.get_user_by_email(db, "first@example.org")
    assert user.role == "admin"
    assert auth.verify_password("first admin password", user.hashed_password)


def test_create_user_script(tmp_path):
    import os
    import sqlite3
    import subprocess
    import sys
    from pathlib import Path

    api_dir = Path(__file__).resolve().parents[1]
    db_file = tmp_path / "users.db"
    env = {**os.environ, "ENV_FILE": "", "DATABASE_URL": f"sqlite:///{db_file}"}

    script = str(api_dir / "scripts" / "create_user.py")

    def run(*args, pw="a long enough password"):
        return subprocess.run(
            [sys.executable, script, *args, "--password-stdin"],
            input=pw + "\n",
            env=env,
            cwd=api_dir,
            capture_output=True,
            text=True,
            timeout=120,
        )

    ok = run("--email", "ada@example.org", "--role", "admin")
    assert ok.returncode == 0, ok.stderr
    row = sqlite3.connect(db_file).execute("select role, hashed_password from users").fetchone()
    assert row[0] == "admin" and row[1].startswith("scrypt$")
    assert run("--email", "ada@example.org", "--role", "admin").returncode != 0
    assert run("--email", "bob@example.org", pw="short").returncode != 0


def test_a_user_cannot_touch_another_users_sweep(anon, make_user, db):
    owner, other, admin = make_user(), make_user(), make_user("admin")
    ids = _records(db, owner_id=owner.id)
    url = f"/sweeps/{ids['sweep']}"
    assert anon.post(f"{url}/cancel", headers=_headers(anon, other)).status_code == 403
    assert anon.post(f"{url}/retry", headers=_headers(anon, other)).status_code == 403
    assert anon.post(f"{url}/retry", headers=_headers(anon, admin)).status_code == 200
