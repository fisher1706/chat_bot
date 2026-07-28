"""CQ1: bioactive compounds linked to an ingredient and a health effect."""

from __future__ import annotations

import pytest

from chatbot_eval.schemas import EvalCase

from .conftest import assert_case_passed, cases_for

pytestmark = pytest.mark.cq1


@pytest.mark.parametrize("case", cases_for("CQ1"))
def test_cq1_answer_matches_reference(case: EvalCase, evaluate) -> None:
    """The bot's answer matches the reference answer in meaning (DeepEval G-Eval)."""
    assert_case_passed(evaluate(case))
