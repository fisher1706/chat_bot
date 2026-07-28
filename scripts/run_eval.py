#!/usr/bin/env python
"""Прогон оценки без pytest: спрашивает бота по всем кейсам и пишет отчёт.

Примеры::

    python scripts/run_eval.py                 # весь набор
    python scripts/run_eval.py --category CQ1  # только CQ1
    python scripts/run_eval.py --tag smoke     # быстрый subset
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Позволяет запускать скрипт без установки пакета: python scripts/run_eval.py
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from chatbot_eval import get_client, get_settings, load_cases  # noqa: E402
from chatbot_eval.evaluator import evaluate_cases  # noqa: E402
from chatbot_eval.reporting import build_report, print_summary, write_reports  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Прогон оценки чат-бота")
    parser.add_argument("--category", help="CQ1 | CQ2 | FOLLOWUP | ADVERSARIAL")
    parser.add_argument("--tag", help="Фильтр по тегу, например smoke")
    parser.add_argument(
        "--fail-under",
        type=float,
        default=None,
        help="Порог среднего score, ниже которого прогон считается неуспешным "
        "(по умолчанию MIN_OVERALL_SCORE из окружения)",
    )
    args = parser.parse_args()

    settings = get_settings()
    cases = load_cases(category=args.category, tag=args.tag)
    if not cases:
        print("Не найдено ни одного тест-кейса по заданным фильтрам.")
        return 1

    print(f"Конфигурация: {settings.describe()}")
    print(f"Кейсов к прогону: {len(cases)}\n")

    results = evaluate_cases(cases, get_client(settings), settings)
    for result in results:
        mark = "PASS" if result.passed else "FAIL"
        print(f"[{mark}] {result.case_id:<40} score={result.overall_score:.2f}")

    print()
    report = build_report(results, settings)
    print_summary(report)

    json_path, md_path = write_reports(results, settings)
    print(f"\nОтчёты: {md_path}\n         {json_path}")

    threshold = args.fail_under if args.fail_under is not None else settings.min_overall_score
    average = report["summary"]["average_score"]
    if average < threshold:
        print(f"\nСредний score {average:.2f} ниже порога {threshold:.2f}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
