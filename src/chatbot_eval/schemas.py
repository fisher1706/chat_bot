"""Framework data schemas.

Contract between the parts of the system:

    dataset (YAML)  ->  EvalCase
    chatbot         ->  ChatbotResponse
    judge (DeepEval)->  CaseResult  ->  reporting

Nothing but pydantic is used here — the file can be read as documentation.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# What the chatbot returns
# ---------------------------------------------------------------------------


class ChatbotResponse(BaseModel):
    """Structured chatbot response — the shared contract for all tests."""

    answer: str
    raw: dict[str, Any] | None = None


# ---------------------------------------------------------------------------
# What's in the dataset
# ---------------------------------------------------------------------------


class EvalCase(BaseModel):
    """A single test case from `datasets/eval_cases.yaml`."""

    id: str
    category: str  # CQ1 | CQ2 | FOLLOWUP | ADVERSARIAL
    question: str
    #: For follow-up conversations: the list of questions in order. First = `question`.
    conversation: list[str] = Field(default_factory=list)
    #: Reference answer that DeepEval compares the bot's answer against.
    reference_answer: str
    tags: list[str] = Field(default_factory=list)

    @property
    def turns(self) -> list[str]:
        """The case's questions in order (a single question for a regular case)."""
        return self.conversation or [self.question]


# ---------------------------------------------------------------------------
# What the evaluation returns
# ---------------------------------------------------------------------------


class CaseResult(BaseModel):
    """Outcome for a single test case: the bot's answer + the LLM judge's verdict."""

    case_id: str
    category: str
    question: str
    answer: str
    reference_answer: str
    score: float
    passed: bool
    #: Explanation of the score from DeepEval G-Eval.
    reason: str = ""
    error: str | None = None

    def failure_report(self) -> str:
        """Human-readable failure explanation — used in assert messages."""
        lines = [f"Case {self.case_id} ({self.category}): score={self.score:.2f}"]
        if self.error:
            lines.append(f"Error: {self.error}")
        else:
            lines.append(f"Reason (LLM judge): {self.reason}")
            lines.append(f"Reference answer: {self.reference_answer}")
            lines.append(f"Bot answer: {self.answer}")
        return "\n".join(lines)
