"""Общие фикстуры и помощники для всех тестов.

Идея: тест не должен ничего знать про клиента, метрики и отчёты. Он берёт
кейс из датасета, вызывает `evaluate` и проверяет вердикт.
"""

from __future__ import annotations

import pytest

from chatbot_eval import get_client, get_settings, load_cases
from chatbot_eval.chatbot_client import ChatbotClient
from chatbot_eval.config import Settings
from chatbot_eval.evaluator import Evaluation, evaluate_case
from chatbot_eval.schemas import EvalCase


@pytest.fixture(scope="session")
def settings() -> Settings:
    """Настройки прогона (mock/http, пороги, судья)."""
    return get_settings()


@pytest.fixture(scope="session")
def chatbot_client(settings: Settings) -> ChatbotClient:
    """Клиент чат-бота — один на всю сессию тестов."""
    return get_client(settings)


@pytest.fixture(scope="session")
def evaluate(chatbot_client: ChatbotClient, settings: Settings):
    """Прогоняет кейс и кеширует результат: один кейс — один вызов чат-бота."""
    cache: dict[str, Evaluation] = {}

    def _evaluate(case: EvalCase) -> Evaluation:
        if case.id not in cache:
            cache[case.id] = evaluate_case(case, chatbot_client, settings)
        return cache[case.id]

    return _evaluate


def cases_for(category: str) -> list:
    """Параметры pytest для категории: id теста = id кейса, тег smoke -> маркер smoke."""
    params = []
    for case in load_cases(category=category):
        marks = [pytest.mark.smoke] if "smoke" in case.tags else []
        params.append(pytest.param(case, id=case.id, marks=marks))
    return params


def assert_case_passed(evaluation: Evaluation) -> None:
    """Единая проверка вердикта с понятным сообщением об ошибке."""
    result = evaluation.result
    assert result.passed, "\n" + result.failure_report()


def pytest_report_header(config) -> str:
    """Показывает конфигурацию прогона в шапке pytest."""
    return f"chatbot-eval-harness: {get_settings().describe()}"
