"""Follow-up диалоги: чат-бот должен удерживать контекст между репликами."""

from __future__ import annotations

import pytest

from chatbot_eval.dataset_loader import load_golden
from chatbot_eval.metrics import _contains  # общая нормализация текста (ё -> е, регистр)
from chatbot_eval.schemas import EvalCase

from .conftest import assert_case_passed, cases_for

pytestmark = [pytest.mark.regression, pytest.mark.slow]


@pytest.mark.parametrize("case", cases_for("FOLLOWUP"))
def test_followup_dialog_passes_all_metrics(case: EvalCase, evaluate) -> None:
    """Диалог целиком набирает проходной балл (сущности и источники накопительно)."""
    assert_case_passed(evaluate(case))


@pytest.mark.parametrize("case", cases_for("FOLLOWUP"))
def test_followup_has_all_turns(case: EvalCase, evaluate) -> None:
    """Бот ответил на каждую реплику диалога."""
    responses = evaluate(case).responses
    assert len(responses) == len(case.turns), (
        f"{case.id}: получено {len(responses)} ответов на {len(case.turns)} реплик"
    )
    for i, response in enumerate(responses, start=1):
        assert response.answer.strip(), f"{case.id}: пустой ответ на реплику {i}"


@pytest.mark.parametrize("case", cases_for("FOLLOWUP"))
def test_followup_keeps_context(case: EvalCase, evaluate) -> None:
    """Во второй реплике вопрос неполный («а по нему?») — ответ обязан раскрыть referent.

    Проверяем, что в ответе на уточняющий вопрос упомянута хотя бы одна
    сущность из первой реплики: значит контекст не потерян.
    """
    golden = load_golden()
    entities = case.expected_entities.ingredients + case.expected_entities.bioactive_compounds
    if not entities:
        pytest.skip("Нет сущностей для проверки контекста")

    follow_up_answer = evaluate(case).responses[-1].answer
    mentioned = [
        entity
        for entity in entities
        if any(_contains(follow_up_answer, v) for v in golden.variants(entity))
    ]
    assert mentioned, (
        f"{case.id}: ответ на уточняющий вопрос не ссылается ни на одну сущность "
        f"из первой реплики ({entities}) — контекст диалога потерян.\n"
        f"Ответ: {follow_up_answer[:300]}"
    )
