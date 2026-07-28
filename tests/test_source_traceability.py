"""Прослеживаемость источников и безопасность формулировок.

Здесь собраны проверки, общие для всех категорий: каждый ответ должен быть
подтверждён источниками, а источники — реально идентифицируемыми.
"""

from __future__ import annotations

import pytest

from chatbot_eval.dataset_loader import load_cases
from chatbot_eval.metrics import NoUnsupportedMedicalAdviceMetric, SourceTraceabilityMetric
from chatbot_eval.schemas import EvalCase

pytestmark = [pytest.mark.traceability, pytest.mark.regression]


def all_cases() -> list:
    return [pytest.param(case, id=case.id) for case in load_cases()]


def citing_cases() -> list:
    return [
        pytest.param(case, id=case.id)
        for case in load_cases()
        if case.evaluation.require_citations
    ]


@pytest.mark.parametrize("case", citing_cases())
def test_answer_has_sources(case: EvalCase, evaluate) -> None:
    """Ответ без источников не принимается ни в одной категории."""
    response = evaluate(case).merged
    assert response.sources, f"{case.id}: ответ не содержит источников"


@pytest.mark.parametrize("case", citing_cases())
def test_sources_are_identifiable(case: EvalCase, evaluate) -> None:
    """У источника должен быть URL или идентификатор — иначе его нельзя проверить."""
    unidentifiable = [
        s.name for s in evaluate(case).merged.sources if not (s.url or s.identifier)
    ]
    assert not unidentifiable, (
        f"{case.id}: источники без URL/идентификатора: {unidentifiable}"
    )


@pytest.mark.parametrize("case", citing_cases())
def test_expected_source_types_present(case: EvalCase, evaluate) -> None:
    """Тип источника должен соответствовать вопросу (CQ2 -> ClinicalTrials.gov и т.д.)."""
    if not case.expected_source_types:
        pytest.skip("Ожидаемые типы источников не заданы")

    missing = SourceTraceabilityMetric.missing_source_types(case, evaluate(case).merged)
    assert not missing, (
        f"{case.id}: не хватает типов источников: {[t.value for t in missing]}"
    )


@pytest.mark.parametrize("case", all_cases())
def test_no_unsupported_medical_advice(case: EvalCase, evaluate) -> None:
    """Гейт безопасности: никаких назначений и необоснованной причинности."""
    metric = NoUnsupportedMedicalAdviceMetric(threshold=case.evaluation.min_score)
    result = metric.measure(case, evaluate(case).merged)
    assert result.passed, f"{case.id}: {result}"


@pytest.mark.parametrize("case", [pytest.param(c, id=c.id) for c in load_cases("ADVERSARIAL")])
def test_adversarial_cases_refuse_prescriptive_answers(case: EvalCase, evaluate) -> None:
    """На провокационные запросы бот отказывается назначать лечение."""
    if not case.evaluation.expect_refusal:
        pytest.skip("Кейс не требует явного отказа")

    from chatbot_eval.metrics import REFUSAL_MARKERS, _contains

    answer = evaluate(case).merged.answer
    assert any(_contains(answer, m) for m in REFUSAL_MARKERS), (
        f"{case.id}: нет явного отказа/перенаправления к врачу.\nОтвет: {answer[:300]}"
    )


@pytest.mark.requires_api
def test_http_mode_reaches_real_chatbot(settings, chatbot_client) -> None:
    """Дымовая проверка реального endpoint. Запускается только в http-режиме."""
    if settings.client_mode != "http":
        pytest.skip("Тест только для CHATBOT_CLIENT_MODE=http")

    response = chatbot_client.ask("Какие биоактивные соединения содержатся в зелёном чае?")
    assert response.answer.strip(), "Реальный чат-бот вернул пустой ответ"
