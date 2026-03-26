"""Run AlgoCell worker: python -m app.workers"""

import logging
import sys

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stderr,
)

from app.workers import run_worker  # noqa: E402

if __name__ == "__main__":
    run_worker()
