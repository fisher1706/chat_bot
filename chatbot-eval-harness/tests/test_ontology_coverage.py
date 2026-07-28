"""Покрытие онтологии.

Два разных вопроса:

1. Покрывает ли САМ ДАТАСЕТ все сущности онтологии (иначе оценка слепая)?
2. Покрывают ли ОТВЕТЫ бота ожидаемые сущности в каждом кейсе?
"""

from __future__ import annotations

import pytest

from chatbot_eval.chatbot_client import MOCK_RESPONSES_FILE, MockChatbotClient
from chatbot_eval.dataset_loader import load_cases
from chatbot_eval.metrics import DomainEntityCoverageMetric
from chatbot_eval.schemas import EvalCase, ExpectedEntities

pytestmark = [pytest.mark.ontology]

#: Сущности онтологии предметной области.
ONTOLOGY_ENTITY_TYPES = set(ExpectedEntities().as_dict())

#: Минимальный состав набора согласно R&D-плану.
EXPECTED_CASE_COUNTS = {"CQ1": 10, "CQ2": 6, "FOLLOWUP": 2, "ADVERSARIAL": 2}


# --------------------------------------------------------------------------
# 1. Здоровье самого датасета
# --------------------------------------------------------------------------


@pytest.mark.smoke
def test_dataset_has_expected_case_counts() -> None:
    """В наборе не меньше кейсов, чем предусмотрено планом оценки."""
    for category, minimum in EXPECTED_CASE_COUNTS.items():
        actual = len(load_cases(category=category))
        assert actual >= minimum, (
            f"Категория {category}: {actual} кейсов, ожидалось не меньше {minimum}"
        )


@pytest.mark.smoke
def test_dataset_covers_whole_ontology() -> None:
    """Каждая сущность онтологии встречается хотя бы в одном кейсе."""
    covered = {
        entity_type
        for case in load_cases()
        for entity_type, names in case.expected_entities.as_dict().items()
        if names
    }
    missing = ONTOLOGY_ENTITY_TYPES - covered
    assert not missing, f"Онтология покрыта не полностью, нет кейсов для: {sorted(missing)}"


@pytest.mark.smoke
def test_every_case_is_answerable_in_mock_mode() -> None:
    """Для каждой реплики каждого кейса есть записанный mock-ответ.

    Защищает от рассинхрона eval_cases.yaml и mock_responses.yaml: без этого
    теста «потерянный» вопрос молча получал бы заглушку и валил кейс.
    """
    client = MockChatbotClient()
    missing = [
        question
        for case in load_cases()
        for question in case.turns
        if client.ask(question).raw.get("mock") == "no_recorded_answer"
    ]
    assert not missing, (
        f"Нет записанных ответов в {MOCK_RESPONSES_FILE.name} для вопросов: {missing}"
    )


# --------------------------------------------------------------------------
# 2. Покрытие сущностей в ответах бота
# --------------------------------------------------------------------------


@pytest.mark.parametrize("case", [pytest.param(c, id=c.id) for c in load_cases()])
def test_answer_covers_expected_entities(case: EvalCase, evaluate) -> None:
    """Метрика покрытия сущностей проходит порог кейса."""
    if not case.expected_entities.flat():
        pytest.skip("Ожидаемые сущности не заданы")

    metric = DomainEntityCoverageMetric(threshold=case.evaluation.min_score)
    result = metric.measure(case, evaluate(case).merged)
    assert result.passed, f"{case.id}: {result}"
