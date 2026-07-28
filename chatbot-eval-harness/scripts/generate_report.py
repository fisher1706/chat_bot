#!/usr/bin/env python
"""Пересобирает Markdown-отчёт из уже посчитанного `reports/evaluation_report.json`.

Нужен, когда прогон уже сделан (например, в CI на другой машине), а отчёт
хочется отрисовать заново — без повторных вызовов чат-бота.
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
    parser = argparse.ArgumentParser(description="Рендер Markdown-отчёта из JSON")
    parser.add_argument("--json", type=Path, default=JSON_REPORT, help="Путь к JSON-отчёту")
    parser.add_argument("--out", type=Path, default=MD_REPORT, help="Куда писать Markdown")
    args = parser.parse_args()

    if not args.json.exists():
        print(f"Не найден {args.json}. Сначала выполните: make eval")
        return 1

    report = json.loads(args.json.read_text(encoding="utf-8"))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render_markdown(report), encoding="utf-8")

    print_summary(report)
    print(f"\nОтчёт обновлён: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
