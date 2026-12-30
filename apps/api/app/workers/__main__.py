"""Run the Runbase worker: python -m app.workers"""

import argparse
import logging
import sys

from app.core.config import settings


def build_parser() -> argparse.ArgumentParser:
    """The worker's options; the defaults come from the settings (.env)."""
    parser = argparse.ArgumentParser(description="Runbase worker")
    parser.add_argument("--batch", action="store_true", help="Run in batch mode")
    parser.add_argument(
        "--batch-size", type=int, default=None, help="Batch size (default: BATCH_SIZE)"
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=settings.worker_concurrency,
        help="Max concurrent jobs (default: WORKER_CONCURRENCY)",
    )
    parser.add_argument(
        "--poll-interval",
        type=float,
        default=settings.worker_poll_interval,
        help="Poll interval in seconds (default: WORKER_POLL_INTERVAL)",
    )
    return parser


def main(argv: list[str] | None = None) -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        stream=sys.stderr,
    )
    from app.workers import run_batch, run_worker

    args = build_parser().parse_args(argv)
    if args.batch:
        run_batch(batch_size=args.batch_size, max_workers=args.workers)
    else:
        run_worker(poll_interval=args.poll_interval, max_workers=args.workers)


if __name__ == "__main__":
    main()
