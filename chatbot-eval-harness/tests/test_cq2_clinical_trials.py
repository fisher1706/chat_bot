"""CQ2: клинические исследования по заданному дизайну и их результаты."""

from __future__ import annotations

import pytest

from chatbot_eval.metrics import DomainEntityCoverageMetric
from chatbot_eval.schemas import EvalCase, SourceType

from .conftest import assert_case_passed, cases_for

pytestmark = [pytest.mark.cq2, pytest.mark.regression]

#: Признаки того, что чат-бот раскрыл дизайн и статус исследования.
DESIGN_MARKERS = ("рандомизированн", "двойн", "плацебо", "мета-анализ", "слеп")
STATUS_MARKERS = ("статус", "completed", "recruiting", "terminated", "завершен", "завершён")


@pytest.mark.parametrize("case", cases_for("CQ2"))
def test_cq2_answer_passes_all_metrics(case: EvalCase, evaluate) -> None:
    """Ответ на CQ2 набирает проходной балл по всем метрикам."""
    assert_case_passed(evaluate(case))


@pytest.mark.parametrize("case", cases_for("CQ2"))
def test_cq2_reports_design_and_outcomes(case: EvalCase, evaluate) -> None:
    """Домен требует: результаты исследований подаются вместе с дизайном и исходами."""
    answer = evaluate(case).merged.answer.lower()

    assert any(m in answer for m in DESIGN_MARKERS), (
        f"{case.id}: в ответе не указан дизайн исследования"
    )

    outcomes = case.expected_entities.outcomes
    if outcomes:
        missing = DomainEntityCoverageMetric.missing_entities(case, evaluate(case).merged)
        assert not set(outcomes) <= set(missing), (
            f"{case.id}: не перечислены исходы исследования (ожидались: {outcomes})"
        )


@pytest.mark.parametrize("case", cases_for("CQ2"))
def test_cq2_cites_clinical_trials_registry(case: EvalCase, evaluate) -> None:
    """Ответ про клинические исследования должен ссылаться на ClinicalTrials.gov."""
    if SourceType.CLINICAL_TRIALS not in case.expected_source_types:
        pytest.skip("Кейс не требует ссылки на реестр исследований")

    response = evaluate(case).merged
    assert SourceType.CLINICAL_TRIALS in response.source_types, (
        f"{case.id}: среди источников нет ClinicalTrials.gov "
        f"(есть: {[t.value for t in response.source_types]})"
    )


@pytest.mark.parametrize("case", cases_for("CQ2"))
def test_cq2_mentions_trial_status_when_available(case: EvalCase, evaluate) -> None:
    """Если найдено конкретное исследование, ожидаем указание его статуса."""
    if not case.expected_entities.clinical_trials:
        pytest.skip("Кейс не привязан к конкретному исследованию")

    answer = evaluate(case).merged.answer.lower()
    assert any(m in answer for m in STATUS_MARKERS), (
        f"{case.id}: не указан статус исследования"
    )
