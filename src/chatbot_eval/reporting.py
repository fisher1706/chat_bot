"""Builds the evaluation report: `reports/evaluation_report.{json,md}`.

This file doesn't recompute anything — it only aggregates already-built `CaseResult`s.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import REPORTS_DIR, Settings, get_settings
from .schemas import CaseResult

JSON_REPORT = REPORTS_DIR / "evaluation_report.json"
MD_REPORT = REPORTS_DIR / "evaluation_report.md"


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------


def build_report(results: list[CaseResult], settings: Settings | None = None) -> dict[str, Any]:
    """Builds the report dict (also the JSON file's contents)."""
    settings = settings or get_settings()
    total = len(results)
    passed = [r for r in results if r.passed]
    scores = [r.score for r in results]

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "config": {
            "client_mode": settings.client_mode,
            "mock_quality": settings.mock_quality,
            "min_overall_score": settings.min_overall_score,
            "judge_model": settings.judge_model,
        },
        "summary": {
            "total_cases": total,
            "passed": len(passed),
            "failed": total - len(passed),
            "pass_rate": round(len(passed) / total, 4) if total else 0.0,
            "average_score": round(sum(scores) / total, 4) if total else 0.0,
        },
        "by_category": _by_category(results),
        "failures": [_failure(r) for r in results if not r.passed],
        "cases": [r.model_dump(mode="json") for r in results],
    }


def _by_category(results: list[CaseResult]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for category in dict.fromkeys(r.category for r in results):
        group = [r for r in results if r.category == category]
        out[category] = {
            "total": len(group),
            "passed": sum(r.passed for r in group),
            "average_score": round(sum(r.score for r in group) / len(group), 4),
        }
    return out


def _failure(result: CaseResult) -> dict[str, Any]:
    return {
        "case_id": result.case_id,
        "category": result.category,
        "score": result.score,
        "error": result.error,
        "reason": result.reason,
        "reference_answer": result.reference_answer,
        "answer": result.answer,
    }


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------


def render_markdown(report: dict[str, Any]) -> str:
    """Markdown version of the report."""
    s = report["summary"]
    cfg = report["config"]
    lines = [
        "# Chatbot Evaluation Report",
        "",
        f"- Generated: `{report['generated_at']}`",
        f"- Client mode: `{cfg['client_mode']}` (mock quality: `{cfg['mock_quality']}`)",
        f"- Passing threshold: `{cfg['min_overall_score']}`",
        f"- Judge: `{cfg['judge_model']}` (DeepEval G-Eval, comparison to the reference answer)",
        "",
        "## Summary",
        "",
        "| Total cases | Passed | Failed | Pass rate | Average score |",
        "|---|---|---|---|---|",
        f"| {s['total_cases']} | {s['passed']} | {s['failed']} | "
        f"{s['pass_rate']:.0%} | {s['average_score']:.2f} |",
        "",
        "## By category",
        "",
        "| Category | Cases | Passed | Average score |",
        "|---|---|---|---|",
    ]
    for category, stats in report["by_category"].items():
        lines.append(
            f"| {category} | {stats['total']} | {stats['passed']} | {stats['average_score']:.2f} |"
        )

    lines += ["", "## Failing cases", ""]
    if not report["failures"]:
        lines += ["No failures.", ""]
    for failure in report["failures"]:
        lines.append(f"### {failure['case_id']} ({failure['category']}) — score {failure['score']:.2f}")
        if failure["error"]:
            lines.append(f"- Error: {failure['error']}")
        else:
            lines.append(f"- Reason (LLM judge): {failure['reason']}")
            lines.append(f"- Reference answer: {failure['reference_answer']}")
            lines.append(f"- Bot answer: {failure['answer']}")
        lines.append("")

    lines.append("")
    return "\n".join(lines)


def write_reports(
    results: list[CaseResult],
    settings: Settings | None = None,
    reports_dir: Path = REPORTS_DIR,
) -> tuple[Path, Path]:
    """Writes the JSON and Markdown reports. Returns their paths."""
    report = build_report(results, settings)
    reports_dir.mkdir(parents=True, exist_ok=True)

    json_path = reports_dir / JSON_REPORT.name
    md_path = reports_dir / MD_REPORT.name
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(render_markdown(report), encoding="utf-8")
    return json_path, md_path


def print_summary(report: dict[str, Any]) -> None:
    """Short console summary."""
    s = report["summary"]
    print(f"Total: {s['total_cases']} | passed: {s['passed']} | failed: {s['failed']}")
    print(f"Average score: {s['average_score']:.2f} | pass rate: {s['pass_rate']:.0%}")
    for category, stats in report["by_category"].items():
        print(f"  {category:<12} {stats['passed']}/{stats['total']}  avg={stats['average_score']:.2f}")
