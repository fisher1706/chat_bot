"""Лёгкий evaluation harness для исследовательского чат-бота по нутрициологии.

Быстрый старт::

    from chatbot_eval import get_client, load_cases, evaluate_case

    client = get_client()
    for case in load_cases(category="CQ1"):
        evaluation = evaluate_case(case, client)
        print(evaluation.result.case_id, evaluation.result.passed)
"""

from .chatbot_client import ChatbotClient, ChatbotError, get_client
from .config import Settings, get_settings
from .dataset_loader import get_case, load_cases, load_golden
from .evaluator import evaluate_case, evaluate_cases
from .reporting import build_report, write_reports
from .schemas import CaseResult, ChatbotResponse, EvalCase, MetricResult, Source, SourceType

__all__ = [
    "CaseResult",
    "ChatbotClient",
    "ChatbotError",
    "ChatbotResponse",
    "EvalCase",
    "MetricResult",
    "Settings",
    "Source",
    "SourceType",
    "build_report",
    "evaluate_case",
    "evaluate_cases",
    "get_case",
    "get_client",
    "get_settings",
    "load_cases",
    "load_golden",
    "write_reports",
]

__version__ = "0.1.0"
