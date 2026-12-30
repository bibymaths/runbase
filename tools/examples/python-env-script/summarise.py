"""Example env-script tool: summarise a list of numbers.

    python summarise.py --values 1,2,3.5 --label demo

Runs inside the project's environment (uv run --project ... or pixi run ...),
in the job's working folder, and writes summary.json there; the runner keeps
it as an artifact.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--values", required=True, help="Comma-separated numbers")
    parser.add_argument("--label", default="summary")
    args = parser.parse_args()
    values = [float(v) for v in args.values.split(",") if v.strip()]
    summary = {
        "label": args.label,
        "n": len(values),
        "mean": statistics.fmean(values),
        "min": min(values),
        "max": max(values),
        "python": sys.version.split()[0],
    }
    with open("summary.json", "w") as fh:
        json.dump(summary, fh, indent=2)
    print(f"{args.label}: n={summary['n']} mean={summary['mean']:.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
