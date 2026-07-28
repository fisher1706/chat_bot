"""Glue code: ask the bot -> compare to the reference via DeepEval -> return a verdict.

This is the one place where the client, the dataset, and the judge meet.
Used identically from pytest tests and from `scripts/run_eval.py`.
"""

from __future__ import annotations

from dataclasses import dataclass

from deepeval.test_case import LLMTestCase

from .chatbot_client import ChatbotClient, ChatbotError
from .config import Settings, get_settings
from .judge import build_correctness_metric
from .schemas import CaseResult, ChatbotResponse, EvalCase


@dataclass
class Evaluation:
    """Result of running a case: verdict + the raw bot responses (for extra checks in tests)."""

    result: CaseResult
    responses: list[ChatbotResponse]

    @property
    def response(self) -> ChatbotResponse:
        """The conversation's last answer — the one compared to the reference."""
        return self.responses[-1]


def evaluate_case(
    case: EvalCase,
    client: ChatbotClient,
    settings: Settings | None = None,
) -> Evaluation:
    """Runs a single test case: asks the bot the question(s) and compares the final answer to the reference.

    For multi-turn (FOLLOWUP) cases, only the conversation's last answer is
    compared against the judge — the dataset's `reference_answer` describes
    the expected final content.

    An error talking to the chatbot or the judge doesn't abort the run: the
    case is marked failed with the error text, and the other cases keep running.
    """
    settings = settings or get_settings()

    try:
        responses = client.ask_conversation(case.turns)
    except ChatbotError as exc:
        empty = ChatbotResponse(answer="")
        return Evaluation(
            result=CaseResult(
                case_id=case.id,
                category=case.category,
                question=case.question,
                answer="",
                reference_answer=case.reference_answer,
                score=0.0,
                passed=False,
                error=str(exc),
            ),
            responses=[empty],
        )

    answer = responses[-1].answer
    test_case = LLMTestCase(
        input=case.turns[-1],
        actual_output=answer,
        expected_output=case.reference_answer,
    )

    metric = build_correctness_metric(settings)
    try:
        metric.measure(test_case)
        score = float(metric.score or 0.0)
        reason = str(getattr(metric, "reason", "") or "")
        error = None
    except Exception as exc:  # network, rate limits, DeepEval API changes — don't abort the whole run
        score, reason, error = 0.0, "", f"LLM judge unavailable: {exc}"

    result = CaseResult(
        case_id=case.id,
        category=case.category,
        question=case.question,
        answer=answer,
        reference_answer=case.reference_answer,
        score=round(score, 4),
        passed=error is None and score >= settings.min_overall_score,
        reason=reason,
        error=error,
    )
    return Evaluation(result=result, responses=responses)


def evaluate_cases(
    cases: list[EvalCase],
    client: ChatbotClient,
    settings: Settings | None = None,
) -> list[CaseResult]:
    """Runs a list of cases in sequence and returns the results."""
    settings = settings or get_settings()
    return [evaluate_case(case, client, settings).result for case in cases]
