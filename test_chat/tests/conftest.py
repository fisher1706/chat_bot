"""Shared fixtures and helpers for all tests.

Idea: a test shouldn't know anything about the client or the judge. It takes a
case from the dataset, calls `evaluate`, and checks the verdict.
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
    """Run settings (mock/http, threshold, judge)."""
    return get_settings()


@pytest.fixture(scope="session")
def chatbot_client(settings: Settings) -> ChatbotClient:
    """Chatbot client — one for the whole test session."""
    return get_client(settings)


@pytest.fixture(scope="session")
def evaluate(chatbot_client: ChatbotClient, settings: Settings):
    """Runs a case through the LLM judge and caches the result (one judge call per case).

    If `ANTHROPIC_API_KEY` isn't set, comparison to the reference is impossible —
    any test that requests this fixture is marked skipped, not failed.
    """
    if not settings.judge_available:
        pytest.skip("ANTHROPIC_API_KEY is not set — comparison to the reference via DeepEval is unavailable.")

    cache: dict[str, Evaluation] = {}

    def _evaluate(case: EvalCase) -> Evaluation:
        if case.id not in cache:
            cache[case.id] = evaluate_case(case, chatbot_client, settings)
        return cache[case.id]

    return _evaluate


def cases_for(category: str) -> list:
    """pytest params for a category: test id = case id, smoke tag -> smoke marker."""
    params = []
    for case in load_cases(category=category):
        marks = [pytest.mark.smoke] if "smoke" in case.tags else []
        params.append(pytest.param(case, id=case.id, marks=marks))
    return params


def assert_case_passed(evaluation: Evaluation) -> None:
    """Single verdict check with a readable error message."""
    result = evaluation.result
    assert result.passed, "\n" + result.failure_report()


def pytest_report_header(config) -> str:
    """Shows the run's configuration in the pytest header."""
    return f"chatbot-eval-harness: {get_settings().describe()}"
