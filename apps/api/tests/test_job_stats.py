"""GET /jobs/stats: what the dashboard charts (#53)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from itertools import count

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.job import Job
from app.models.tool import Tool
from tests.conftest import _SessionLocal

_n = count()


@pytest.fixture
def jobs():
    """A tool with a known set of jobs; returns its slug."""
    n = next(_n)
    db = _SessionLocal()
    tool = Tool(slug=f"stats-{n}", name="Stats", runtime_type="python", install_mode="pypi")
    db.add(tool)
    db.flush()
    now = datetime.now(UTC)
    rows = [
        # (status, days ago, run seconds)
        ("succeeded", 0, 10),
        ("succeeded", 0, 30),
        ("failed", 1, 20),
        ("succeeded", 1, 40),
        ("timed_out", 2, 60),
        ("succeeded", 40, 5),  # outside a 14-day window
        ("pending", 0, None),
        ("running", 0, None),
    ]
    for i, (status, days, seconds) in enumerate(rows):
        created = now - timedelta(days=days, minutes=5)
        started = (
            created + timedelta(minutes=1) if seconds is not None or status == "running" else None
        )
        finished = started + timedelta(seconds=seconds) if seconds is not None else None
        db.add(
            Job(
                tool_id=tool.id,
                status=status,
                public_id=f"st{n:03d}{i:03d}",
                created_at=created,
                started_at=started,
                finished_at=finished,
            )
        )
    db.commit()
    slug = tool.slug
    db.close()
    return slug


def _stats(client, **params):
    r = client.get("/jobs/stats", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def test_jobs_per_day_by_status(client, jobs):
    body = _stats(client, days=14, tool=jobs)
    days = {d["date"]: d["counts"] for d in body["per_day"]}
    today = datetime.now(UTC).date()
    assert len(body["per_day"]) == 14
    assert days[str(today)]["succeeded"] == 2
    assert days[str(today - timedelta(days=1))] == {"succeeded": 1, "failed": 1}
    assert days[str(today - timedelta(days=2))] == {"timed_out": 1}
    assert str(today - timedelta(days=40)) not in days


def test_success_rate_counts_finished_jobs_in_the_window(client, jobs):
    body = _stats(client, days=14, tool=jobs)
    assert body["finished"] == 5
    assert body["success_rate"] == pytest.approx(3 / 5)


def test_run_times_by_tool(client, jobs):
    (tool,) = [t for t in _stats(client, days=14, tool=jobs)["by_tool"] if t["slug"] == jobs]
    assert tool["jobs"] == 5
    assert tool["succeeded"] == 3
    assert tool["median_seconds"] == pytest.approx(30)
    assert tool["mean_seconds"] == pytest.approx(32)
    assert tool["max_seconds"] == pytest.approx(60)


def test_the_queue_now(client, jobs):
    queue = _stats(client, tool=jobs)["queue"]
    assert queue == {"pending": 1, "queued": 0, "running": 1}


def test_days_are_bounded(client):
    assert client.get("/jobs/stats", params={"days": 0}).status_code == 422
    assert client.get("/jobs/stats", params={"days": 400}).status_code == 422


def test_stats_need_a_login():
    assert TestClient(app).get("/jobs/stats").status_code == 401
