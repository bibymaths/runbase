"""Run AlgoCell worker: python -m app.workers"""

import argparse
import logging
import sys

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stderr,
)

from app.workers import run_batch, run_worker  # noqa: E402

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AlgoCell worker")
    parser.add_argument(
        "--batch", action="store_true", help="Run in batch mode"
    )
    parser.add_argument(
        "--batch-size", type=int, default=None, help="Batch size"
    )
    parser.add_argument(
        "--workers", type=int, default=4, help="Max concurrent workers"
    )
    parser.add_argument(
        "--poll-interval",
        type=float,
        default=2.0,
        help="Poll interval (s)",
    )
    args = parser.parse_args()

    if args.batch:
        run_batch(batch_size=args.batch_size, max_workers=args.workers)
    else:
        run_worker(
            poll_interval=args.poll_interval, max_workers=args.workers
        )
