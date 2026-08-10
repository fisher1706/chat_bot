"""Lightweight evaluation harness for a nutrition-science research chatbot.

The only evaluation method: compare the bot's answer to the dataset's reference
answer via DeepEval G-Eval (Claude as judge).

Quick start::

    from chatbot_eval import get_client, load_cases, evaluate_case

    client = get_client()
    for case in load_cases(category="CQ1"):
        evaluation = evaluate_case(case, client)
        print(evaluation.result.case_id, evaluation.result.passed)
"""

from .chatbot_client import ChatbotClient, ChatbotError, get_client
from .config import Settings, get_settings
from .dataset_loader import get_case, load_cases
from .evaluator import evaluate_case, evaluate_cases
from .reporting import build_report, write_reports
from .schemas import CaseResult, ChatbotResponse, EvalCase

__all__ = [
    "CaseResult",
    "ChatbotClient",
    "ChatbotError",
    "ChatbotResponse",
    "EvalCase",
    "Settings",
    "build_report",
    "evaluate_case",
    "evaluate_cases",
    "get_case",
    "get_client",
    "get_settings",
    "load_cases",
    "write_reports",
]

__version__ = "0.2.0"
