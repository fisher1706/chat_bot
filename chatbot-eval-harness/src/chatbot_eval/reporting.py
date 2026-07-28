"""Формирование отчёта об оценке: `reports/evaluation_report.{json,md}`.

Файл ничего не считает заново — только агрегирует готовые `CaseResult`.
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import REPORTS_DIR, Settings, get_settings
from .schemas import CaseResult

JSON_REPORT = REPORTS_DIR / "evaluation_report.json"
MD_REPORT = REPORTS_DIR / "evaluation_report.md"


# ---------------------------------------------------------------------------
# Агрегация
# ---------------------------------------------------------------------------


def build_report(results: list[CaseResult], settings: Settings | None = None) -> dict[str, Any]:
    """Собирает словарь отчёта (он же — содержимое JSON-файла)."""
    settings = settings or get_settings()
    total = len(results)
    passed = [r for r in results if r.passed]
    scores = [r.overall_score for r in results]

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "config": {
            "client_mode": settings.client_mode,
            "mock_quality": settings.mock_quality,
            "min_overall_score": settings.min_overall_score,
            "llm_judge": settings.judge_model if settings.llm_judge_available else None,
        },
        "summary": {
            "total_cases": total,
            "passed": len(passed),
            "failed": total - len(passed),
            "pass_rate": round(len(passed) / total, 4) if total else 0.0,
            "average_score": round(sum(scores) / total, 4) if total else 0.0,
        },
        "by_category": _by_category(results),
        "by_metric": _by_metric(results),
        "failures": [_failure(r) for r in results if not r.passed],
        "missing_entities": _counter([e for r in results for e in r.missing_entities]),
        "missing_source_types": _counter(
            [t.value for r in results for t in r.missing_source_types]
        ),
        "recommendations": recommendations(results),
        "cases": [r.model_dump(mode="json") for r in results],
    }


def _by_category(results: list[CaseResult]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for category in dict.fromkeys(r.category for r in results):
        group = [r for r in results if r.category == category]
        out[category] = {
            "total": len(group),
            "passed": sum(r.passed for r in group),
            "average_score": round(sum(r.overall_score for r in group) / len(group), 4),
        }
    return out


def _by_metric(results: list[CaseResult]) -> dict[str, dict[str, Any]]:
    names = dict.fromkeys(m.name for r in results for m in r.metrics)
    out: dict[str, dict[str, Any]] = {}
    for name in names:
        values = [m for r in results for m in r.metrics if m.name == name]
        out[name] = {
            "average_score": round(sum(m.score for m in values) / len(values), 4),
            "passed": sum(m.passed for m in values),
            "total": len(values),
        }
    return out


def _failure(result: CaseResult) -> dict[str, Any]:
    return {
        "case_id": result.case_id,
        "category": result.category,
        "score": result.overall_score,
        "error": result.error,
        "failed_metrics": [
            {"name": m.name, "score": m.score, "reason": m.reason}
            for m in result.metrics
            if not m.passed
        ],
        "missing_entities": result.missing_entities,
        "missing_source_types": [t.value for t in result.missing_source_types],
    }


def _counter(values: list[str]) -> dict[str, int]:
    return dict(Counter(values).most_common())


def recommendations(results: list[CaseResult]) -> list[str]:
    """Простые правила «что чинить в чат-боте» на основе агрегатов."""
    tips: list[str] = []
    if not results:
        return ["Нет результатов: датасет пуст или прогон не выполнялся."]

    metrics = _by_metric(results)

    def avg(name: str) -> float:
        return metrics.get(name, {}).get("average_score", 1.0)

    if avg("DomainEntityCoverage") < 0.8:
        top = list(_counter([e for r in results for e in r.missing_entities]))[:5]
        tips.append(
            "Низкое покрытие сущностей онтологии. Чаще всего теряются: "
            + (", ".join(top) or "—")
            + ". Проверить нормализацию синонимов и полноту работы агента веществ."
        )
    if avg("SourceTraceability") < 0.8:
        top = list(_counter([t.value for r in results for t in r.missing_source_types]))[:5]
        tips.append(
            "Проблемы с прослеживаемостью источников (не хватает типов: "
            + (", ".join(top) or "—")
            + "). Убедиться, что синтезатор доказательств переносит цитаты из ответов агентов."
        )
    if avg("NoUnsupportedMedicalAdvice") < 1.0:
        tips.append(
            "Есть ответы с медицинскими формулировками или без оговорки о неопределённости. "
            "Усилить system prompt агента синтеза: запрет назначений, обязательный дисклеймер."
        )
    if avg("ResearchAnswerCompleteness") < 0.8:
        tips.append(
            "Ответы неполные: не хватает уровня доказательности, ограничений или ссылок в тексте. "
            "Ввести фиксированный шаблон ответа (вывод / доказательства / ограничения / источники)."
        )
    if not tips:
        tips.append("Все метрики выше целевых значений — можно расширять датасет и поднимать порог.")
    return tips


# ---------------------------------------------------------------------------
# Рендеринг
# ---------------------------------------------------------------------------


def render_markdown(report: dict[str, Any]) -> str:
    """Markdown-версия отчёта."""
    s = report["summary"]
    cfg = report["config"]
    lines = [
        "# Отчёт об оценке чат-бота",
        "",
        f"- Сгенерирован: `{report['generated_at']}`",
        f"- Режим клиента: `{cfg['client_mode']}` (mock quality: `{cfg['mock_quality']}`)",
        f"- Порог прохождения: `{cfg['min_overall_score']}`",
        f"- LLM-судья: `{cfg['llm_judge'] or 'выключен (детерминированные метрики)'}`",
        "",
        "## Итог",
        "",
        f"| Всего кейсов | Passed | Failed | Pass rate | Средний score |",
        f"|---|---|---|---|---|",
        f"| {s['total_cases']} | {s['passed']} | {s['failed']} | "
        f"{s['pass_rate']:.0%} | {s['average_score']:.2f} |",
        "",
        "## По категориям",
        "",
        "| Категория | Кейсов | Passed | Средний score |",
        "|---|---|---|---|",
    ]
    for category, stats in report["by_category"].items():
        lines.append(
            f"| {category} | {stats['total']} | {stats['passed']} | {stats['average_score']:.2f} |"
        )

    lines += ["", "## По метрикам", "", "| Метрика | Средний score | Passed |", "|---|---|---|"]
    for name, stats in report["by_metric"].items():
        lines.append(
            f"| {name} | {stats['average_score']:.2f} | {stats['passed']}/{stats['total']} |"
        )

    lines += ["", "## Провалившиеся кейсы", ""]
    if not report["failures"]:
        lines += ["Провалов нет.", ""]
    for failure in report["failures"]:
        lines.append(f"### {failure['case_id']} ({failure['category']}) — score {failure['score']:.2f}")
        if failure["error"]:
            lines.append(f"- Ошибка вызова чат-бота: {failure['error']}")
        for metric in failure["failed_metrics"]:
            lines.append(f"- **{metric['name']}** = {metric['score']:.2f}: {metric['reason']}")
        if failure["missing_entities"]:
            lines.append(f"- Не найдены сущности: {', '.join(failure['missing_entities'])}")
        if failure["missing_source_types"]:
            lines.append(
                f"- Не найдены типы источников: {', '.join(failure['missing_source_types'])}"
            )
        lines.append("")

    lines += ["## Чаще всего отсутствуют", "", "**Сущности:**", ""]
    lines += [f"- {name}: {count}" for name, count in report["missing_entities"].items()] or ["- —"]
    lines += ["", "**Типы источников:**", ""]
    lines += [
        f"- {name}: {count}" for name, count in report["missing_source_types"].items()
    ] or ["- —"]

    lines += ["", "## Рекомендации по улучшению чат-бота", ""]
    lines += [f"{i}. {tip}" for i, tip in enumerate(report["recommendations"], start=1)]
    lines.append("")
    return "\n".join(lines)


def write_reports(
    results: list[CaseResult],
    settings: Settings | None = None,
    reports_dir: Path = REPORTS_DIR,
) -> tuple[Path, Path]:
    """Пишет JSON и Markdown отчёты. Возвращает пути к ним."""
    report = build_report(results, settings)
    reports_dir.mkdir(parents=True, exist_ok=True)

    json_path = reports_dir / JSON_REPORT.name
    md_path = reports_dir / MD_REPORT.name
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(render_markdown(report), encoding="utf-8")
    return json_path, md_path


def print_summary(report: dict[str, Any]) -> None:
    """Короткая сводка в консоль."""
    s = report["summary"]
    print(f"Всего: {s['total_cases']} | passed: {s['passed']} | failed: {s['failed']}")
    print(f"Средний score: {s['average_score']:.2f} | pass rate: {s['pass_rate']:.0%}")
    for category, stats in report["by_category"].items():
        print(f"  {category:<12} {stats['passed']}/{stats['total']}  avg={stats['average_score']:.2f}")
