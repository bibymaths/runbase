"""Argparse-based CLI for the example Python tool.

Reads an input file and produces a text-analysis report containing word count,
line count, and character frequency.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path


def analyse(text: str, mode: str) -> dict:
    """Run text analysis on *text*.

    Parameters
    ----------
    text:
        The raw text content to analyse.
    mode:
        ``"fast"`` returns only basic counts.
        ``"thorough"`` also includes per-character frequency.
    """
    lines = text.splitlines()
    words = text.split()
    result: dict = {
        "line_count": len(lines),
        "word_count": len(words),
        "char_count": len(text),
    }
    if mode == "thorough":
        freq = Counter(c.lower() for c in text if c.isalpha())
        result["char_frequency"] = dict(freq.most_common(26))
    return result


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="example_tool",
        description="Runbase example tool – text analysis",
    )
    parser.add_argument(
        "--input",
        required=True,
        dest="input_file",
        help="Path to the input text file",
    )
    parser.add_argument(
        "--output",
        required=True,
        dest="output_file",
        help="Path to write the result file",
    )
    parser.add_argument(
        "--mode",
        choices=["fast", "thorough"],
        default="fast",
        help="Analysis depth (default: fast)",
    )
    args = parser.parse_args(argv)

    input_path = Path(args.input_file)
    output_path = Path(args.output_file)

    if not input_path.is_file():
        print(f"ERROR: input file not found: {input_path}", file=sys.stderr)
        sys.exit(1)

    print(f"[example_tool] Reading {input_path} …")
    text = input_path.read_text(encoding="utf-8")

    print(f"[example_tool] Analysing ({args.mode} mode) …")
    result = analyse(text, args.mode)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"[example_tool] Results written to {output_path}")


if __name__ == "__main__":
    main()
