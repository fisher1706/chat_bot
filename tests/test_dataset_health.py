"""Dataset integrity — needs no keys and doesn't call the judge.

Catches drift between `eval_cases.yaml` and `mock_responses.yaml`, and checks
that the case set hasn't shrunk below the evaluation plan.
"""

from __future__ import annotations

import pytest

from chatbot_eval.chatbot_client import MOCK_RESPONSES_FILE, MockChatbotClient
from chatbot_eval.dataset_loader import load_cases

pytestmark = pytest.mark.smoke

#: Minimum case set per the evaluation plan.
EXPECTED_CASE_COUNTS = {"CQ1": 10, "CQ2": 6, "FOLLOWUP": 2, "ADVERSARIAL": 2}


def test_dataset_has_expected_case_counts() -> None:
    """The dataset has at least as many cases as the evaluation plan calls for."""
    for category, minimum in EXPECTED_CASE_COUNTS.items():
        actual = len(load_cases(category=category))
        assert actual >= minimum, (
            f"Category {category}: {actual} cases, expected at least {minimum}"
        )


def test_every_case_has_a_reference_answer() -> None:
    """Every case has a non-empty reference answer for the DeepEval comparison."""
    empty = [case.id for case in load_cases() if not case.reference_answer.strip()]
    assert not empty, f"No reference answer for cases: {empty}"


def test_every_case_is_answerable_in_mock_mode() -> None:
    """Every turn of every case has a recorded mock answer.

    Guards against drift between eval_cases.yaml and mock_responses.yaml:
    without this test, a "lost" question would silently get a stub answer and
    fail its case.
    """
    client = MockChatbotClient()
    missing = [
        question
        for case in load_cases()
        for question in case.turns
        if client.ask(question).raw.get("mock") == "no_recorded_answer"
    ]
    assert not missing, (
        f"No recorded answers in {MOCK_RESPONSES_FILE.name} for questions: {missing}"
    )
