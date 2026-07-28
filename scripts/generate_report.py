#!/usr/bin/env python
"""Rebuilds the Markdown report from an already-computed `reports/evaluation_report.json`.

Useful when a run has already happened (e.g. in CI on another machine) and you
want to re-render the report without calling the chatbot again.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from chatbot_eval.reporting import (  # noqa: E402
    JSON_REPORT,
    MD_REPORT,
    print_summary,
    render_markdown,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Render a Markdown report from JSON")
    parser.add_argument("--json", type=Path, default=JSON_REPORT, help="Path to the JSON report")
    parser.add_argument("--out", type=Path, default=MD_REPORT, help="Where to write the Markdown")
    args = parser.parse_args()

    if not args.json.exists():
        print(f"{args.json} not found. Run first: python scripts/run_eval.py")
        return 1

    report = json.loads(args.json.read_text(encoding="utf-8"))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render_markdown(report), encoding="utf-8")

    print_summary(report)
    print(f"\nReport updated: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
