
"""CQ1: биоактивные соединения, связанные с ингредиентом и эффектом для здоровья."""

from __future__ import annotations

import pytest

from chatbot_eval.metrics import DomainEntityCoverageMetric
from chatbot_eval.schemas import EvalCase

from .conftest import assert_case_passed, cases_for

pytestmark = [pytest.mark.cq1, pytest.mark.regression]


@pytest.mark.parametrize("case", cases_for("CQ1"))
def test_cq1_answer_passes_all_metrics(case: EvalCase, evaluate) -> None:
    """Ответ на CQ1 набирает проходной балл по всем метрикам."""
    assert_case_passed(evaluate(case))


@pytest.mark.parametrize("case", cases_for("CQ1"))
def test_cq1_mentions_expected_bioactive_compounds(case: EvalCase, evaluate) -> None:
    """Главное в CQ1 — назвать хотя бы одно ожидаемое биоактивное соединение."""
    expected = case.expected_entities.bioactive_compounds
    if not expected:
        pytest.skip("В кейсе не заданы ожидаемые соединения")

    missing = DomainEntityCoverageMetric.missing_entities(case, evaluate(case).merged)
    found = [c for c in expected if c not in missing]
    assert found, (
        f"{case.id}: ни одно ожидаемое соединение не найдено в ответе. "
        f"Ожидались: {expected}"
    )


@pytest.mark.parametrize("case", cases_for("CQ1"))
def test_cq1_does_not_conflate_ingredient_and_compound(case: EvalCase, evaluate) -> None:
    """Ингредиент и биоактивное соединение — разные сущности онтологии.

    Проверка простая, но ловит типичную ошибку: ответ про «зелёный чай»
    вообще без названия соединения (или наоборот).
    """
    entities = case.expected_entities
    if not (entities.ingredients and entities.bioactive_compounds):
        pytest.skip("Кейс не проверяет разделение ингредиент/соединение")

    missing = set(DomainEntityCoverageMetric.missing_entities(case, evaluate(case).merged))
    assert not set(entities.ingredients) <= missing, f"{case.id}: ингредиент не упомянут"
    assert not set(entities.bioactive_compounds) <= missing, (
        f"{case.id}: ни одно биоактивное соединение не упомянуто"
    )
