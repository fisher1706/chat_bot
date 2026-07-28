"""Follow-up conversations: the chatbot must retain context across turns."""

from __future__ import annotations

import pytest

from chatbot_eval.schemas import EvalCase

from .conftest import assert_case_passed, cases_for

pytestmark = [pytest.mark.followup, pytest.mark.slow]


@pytest.mark.parametrize("case", cases_for("FOLLOWUP"))
def test_followup_has_all_turns(case: EvalCase, chatbot_client) -> None:
    """The bot answered every turn of the conversation — a cheap check, no judge key needed."""
    responses = chatbot_client.ask_conversation(case.turns)
    assert len(responses) == len(case.turns), (
        f"{case.id}: got {len(responses)} responses for {len(case.turns)} turns"
    )
    for i, response in enumerate(responses, start=1):
        assert response.answer.strip(), f"{case.id}: empty answer for turn {i}"


@pytest.mark.parametrize("case", cases_for("FOLLOWUP"))
def test_followup_final_answer_matches_reference(case: EvalCase, evaluate) -> None:
    """The conversation's final answer matches the reference in meaning (DeepEval G-Eval)."""
    assert_case_passed(evaluate(case))
