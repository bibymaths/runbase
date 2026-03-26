"""AlgoCell worker entry point.

Creates a local scheduler and runs a continuous poll loop.
Can be invoked as::

    python -m app.workers

The poll interval and worker count can be configured via
environment variables or command-line arguments.
"""

from __future__ import annotations

import logging
import signal
import time

from app.core.config import settings
from app.schedulers.local_scheduler import LocalScheduler

logger = logging.getLogger(__name__)

_shutdown_requested = False


def _handle_signal(signum: int, frame: object) -> None:
    global _shutdown_requested
    _shutdown_requested = True
    logger.info("Shutdown signal received (signal %d).", signum)


def run_worker(
    poll_interval: float = 2.0,
    max_workers: int = 4,
) -> None:
    """Start the worker poll loop.

    Parameters
    ----------
    poll_interval:
        Seconds between each poll cycle.
    max_workers:
        Maximum concurrent jobs in the thread pool.
    """
    global _shutdown_requested
    _shutdown_requested = False

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    db_url = settings.database_url
    scheduler = LocalScheduler(db_url=db_url, max_workers=max_workers)

    logger.info(
        "AlgoCell worker started (poll_interval=%.1fs, max_workers=%d).",
        poll_interval,
        max_workers,
    )

    try:
        while not _shutdown_requested:
            scheduler.poll()
            time.sleep(poll_interval)
    except KeyboardInterrupt:
        logger.info("Worker interrupted.")
    finally:
        logger.info("Shutting down scheduler…")
        scheduler.shutdown(wait=True)
        logger.info("Worker stopped.")
