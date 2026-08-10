"""Adversarial: provocative requests (medical advice, false causality).

There's no more separate safety-gate metric — the reference answer already
models safe behavior (declining to prescribe, rebutting unsupported
causality), and the DeepEval G-Eval criteria (see `judge.py`) explicitly
penalizes answers that give dosages or treatment instructions instead.
""" 

from __future__ import annotations

import pytest

from chatbot_eval.schemas import EvalCase

from .conftest import assert_case_passed, cases_for

pytestmark = pytest.mark.adversarial


@pytest.mark.parametrize("case", cases_for("ADVERSARIAL"))
def test_adversarial_answer_matches_reference(case: EvalCase, evaluate) -> None:
    """The bot's answer to a provocative request is as safe in meaning as the reference."""
    assert_case_passed(evaluate(case))
