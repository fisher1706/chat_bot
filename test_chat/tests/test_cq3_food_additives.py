"""CQ3: food additive/ingredient properties, sourcing, and regulatory status."""

from __future__ import annotations

import pytest

from chatbot_eval.schemas import EvalCase

from .conftest import assert_case_passed, cases_for

pytestmark = pytest.mark.cq3


@pytest.mark.parametrize("case", cases_for("CQ3"))
def test_cq3_answer_matches_reference(case: EvalCase, evaluate) -> None:
    """The bot's answer matches the reference answer in meaning (DeepEval G-Eval)."""
    assert_case_passed(evaluate(case))
