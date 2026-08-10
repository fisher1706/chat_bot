#!/usr/bin/env python
"""Runs the evaluation without pytest: asks the bot every case and writes a report.

Examples::

    python scripts/run_eval.py                 # full suite
    python scripts/run_eval.py --category CQ1  # CQ1 only
    python scripts/run_eval.py --tag smoke     # fast subset
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Lets the script run without installing the package: python scripts/run_eval.py
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from chatbot_eval import get_client, get_settings, load_cases  # noqa: E402
from chatbot_eval.evaluator import evaluate_cases  # noqa: E402
from chatbot_eval.reporting import build_report, print_summary, write_reports  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the chatbot evaluation")
    parser.add_argument("--category", help="CQ1 | CQ2 | FOLLOWUP | ADVERSARIAL")
    parser.add_argument("--tag", help="Filter by tag, e.g. smoke")
    parser.add_argument(
        "--fail-under",
        type=float,
        default=None,
        help="Average-score threshold below which the run is considered failed "
        "(defaults to MIN_OVERALL_SCORE from the environment)",
    )
    args = parser.parse_args()

    settings = get_settings()
    if not settings.judge_available:
        print(
            "ANTHROPIC_API_KEY is not set — comparison to the reference answer via "
            "DeepEval is not possible. Fill in .env (see .env) and re-run."
        )
        return 1

    cases = load_cases(category=args.category, tag=args.tag)
    if not cases:
        print("No test cases found for the given filters.")
        return 1

    print(f"Configuration: {settings.describe()}")
    print(f"Cases to run: {len(cases)}\n")

    results = evaluate_cases(cases, get_client(settings), settings)
    for result in results:
        mark = "PASS" if result.passed else "FAIL"
        print(f"[{mark}] {result.case_id:<40} score={result.score:.2f}")

    print()
    report = build_report(results, settings)
    print_summary(report)

    json_path, md_path = write_reports(results, settings)
    print(f"\nReports: {md_path}\n         {json_path}")

    threshold = args.fail_under if args.fail_under is not None else settings.min_overall_score
    average = report["summary"]["average_score"]
    if average < threshold:
        print(f"\nAverage score {average:.2f} is below the threshold {threshold:.2f}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
