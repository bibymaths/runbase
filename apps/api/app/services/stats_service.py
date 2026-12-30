"""Job statistics for the dashboard (#53): counts in SQL, run times from a sample."""

from __future__ import annotations

import statistics
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.job import Job
from app.models.tool import Tool

FINISHED = ("succeeded", "failed", "timed_out")
QUEUE = ("pending", "queued", "running")
#: Run times come from at most this many of the latest finished jobs.
RUN_TIME_SAMPLE = 5000


def _day(db: Session, column):
    """The UTC calendar day of a timestamp column, on SQLite and PostgreSQL."""
    if db.get_bind().dialect.name == "postgresql":
        return func.date(func.timezone("UTC", column))
    return func.date(column)  # SQLite keeps timestamps as naive UTC


def job_stats(db: Session, days: int = 14, tool_slug: str | None = None) -> dict[str, Any]:
    today = datetime.now(UTC).date()
    first = today - timedelta(days=days - 1)
    since = datetime.combine(first, datetime.min.time(), tzinfo=UTC)

    def scoped(query):
        if tool_slug:
            query = query.join(Tool, Tool.id == Job.tool_id).filter(Tool.slug == tool_slug)
        return query

    # Jobs per day by status (created that day), every day of the window.
    day = _day(db, Job.created_at)
    rows = scoped(db.query(day, Job.status, func.count()).filter(Job.created_at >= since)).group_by(
        day, Job.status
    )
    per_day: dict[str, dict[str, int]] = {str(first + timedelta(days=i)): {} for i in range(days)}
    for d, status, n in rows:
        key = d if isinstance(d, str) else (d.isoformat() if isinstance(d, date) else str(d))
        if key in per_day:
            per_day[key][status] = n

    finished_counts = dict(
        scoped(db.query(Job.status, func.count()))
        .filter(Job.created_at >= since, Job.status.in_(FINISHED))
        .group_by(Job.status)
        .all()
    )
    finished = sum(finished_counts.values())

    # Run times by tool, from the latest finished jobs of the window.
    sample_query = (
        db.query(Tool.slug, Tool.name, Job.status, Job.started_at, Job.finished_at)
        .join(Tool, Tool.id == Job.tool_id)
        .filter(Job.created_at >= since, Job.status.in_(FINISHED))
    )
    if tool_slug:
        sample_query = sample_query.filter(Tool.slug == tool_slug)
    sample = sample_query.order_by(Job.finished_at.desc()).limit(RUN_TIME_SAMPLE).all()
    by_tool: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"jobs": 0, "succeeded": 0, "seconds": []}
    )
    names = {}
    for slug, name, status, started, ended in sample:
        entry = by_tool[slug]
        names[slug] = name
        entry["jobs"] += 1
        entry["succeeded"] += status == "succeeded"
        if started and ended:
            entry["seconds"].append((ended - started).total_seconds())
    tools = []
    for slug, entry in sorted(by_tool.items(), key=lambda kv: -kv[1]["jobs"]):
        secs = entry.pop("seconds")
        tools.append(
            {
                "slug": slug,
                "name": names[slug],
                **entry,
                "median_seconds": statistics.median(secs) if secs else None,
                "mean_seconds": statistics.fmean(secs) if secs else None,
                "max_seconds": max(secs) if secs else None,
            }
        )

    queue = dict.fromkeys(QUEUE, 0)
    for status, n in (
        scoped(db.query(Job.status, func.count()))
        .filter(Job.status.in_(QUEUE))
        .group_by(Job.status)
    ):
        queue[status] = n

    return {
        "days": days,
        "per_day": [{"date": d, "counts": c} for d, c in per_day.items()],
        "finished": finished,
        "success_rate": finished_counts.get("succeeded", 0) / finished if finished else None,
        "by_tool": tools,
        "queue": queue,
    }
