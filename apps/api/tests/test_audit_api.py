"""GET /admin/audit-logs: the audit log for admins (#49)."""

from __future__ import annotations

from itertools import count

from fastapi.testclient import TestClient

from app.main import app

_n = count()


def _tool(client) -> str:
    slug = f"audited-{next(_n)}"
    assert (
        client.post(
            "/tools",
            json={"slug": slug, "name": "A", "runtime_type": "python", "install_mode": "pypi"},
        ).status_code
        == 201
    )
    return slug


def test_admins_read_the_log_newest_first(client):
    first, second = _tool(client), _tool(client)
    r = client.get("/admin/audit-logs", params={"action": "tool.create", "per_page": 100})
    assert r.status_code == 200
    body = r.json()
    ids = [row["entity_id"] for row in body["items"]]
    assert ids.index(second) < ids.index(first)
    row = body["items"][ids.index(second)]
    assert row["user_email"] == "admin@example.org" and row["user_role"] == "admin"
    assert body["meta"]["total"] >= 2


def test_filters_and_pages(client):
    slug = _tool(client)
    client.patch(f"/tools/{slug}", json={"name": "B"})
    r = client.get("/admin/audit-logs", params={"entity_id": slug})
    assert [row["action"] for row in r.json()["items"]] == ["tool.update", "tool.create"]
    page = client.get("/admin/audit-logs", params={"per_page": 1, "page": 2}).json()
    assert len(page["items"]) == 1 and page["meta"]["page"] == 2
    mine = client.get("/admin/audit-logs", params={"user_email": "nobody@example.org"}).json()
    assert mine["items"] == []


def test_only_admins_read_it(client):
    assert TestClient(app).get("/admin/audit-logs").status_code == 401
    from app import auth
    from tests.conftest import _SessionLocal
    from tests.test_auth import PASSWORD

    email = f"reader{next(_n)}@example.org"
    db = _SessionLocal()
    auth.create_user(db, email, PASSWORD, "user")
    db.commit()
    db.close()
    anon = TestClient(app)
    token = anon.post("/auth/login", json={"username": email, "password": PASSWORD}).json()
    r = anon.get("/admin/audit-logs", headers={"Authorization": f"Bearer {token['access_token']}"})
    assert r.status_code == 403
