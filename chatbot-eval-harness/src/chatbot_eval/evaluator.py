"""Склейка всех частей: спросить бота -> посчитать метрики -> вернуть вердикт.

Это единственное место, где встречаются клиент, датасет и метрики.
Используется одинаково и из pytest-тестов, и из `scripts/run_eval.py`.
"""

from __future__ import annotations

from dataclasses import dataclass

from .chatbot_client import ChatbotClient, ChatbotError
from .config import Settings, get_settings
from .metrics import (
    DomainEntityCoverageMetric,
    Metric,
    SourceTraceabilityMetric,
    default_metrics,
    llm_judge_metrics,
)
from .schemas import CaseResult, ChatbotResponse, EvalCase, MetricResult


@dataclass
class Evaluation:
    """Результат прогона кейса: вердикт + сырые ответы бота (для доп. проверок в тестах)."""

    result: CaseResult
    responses: list[ChatbotResponse]

    @property
    def response(self) -> ChatbotResponse:
        """Последний ответ (для одноходовых кейсов — единственный)."""
        return self.responses[-1]

    @property
    def merged(self) -> ChatbotResponse:
        """Весь диалог одним ответом — именно так его видят метрики.

        Для одноходового кейса совпадает с `response`.
        """
        return merge_responses(self.responses)


def build_metrics(case: EvalCase, settings: Settings | None = None) -> list[Metric]:
    """Набор метрик для кейса: детерминированные + LLM-судья, если он включён."""
    settings = settings or get_settings()
    threshold = case.evaluation.min_score
    metrics = default_metrics(threshold)
    if settings.llm_judge_available:
        metrics += llm_judge_metrics(settings.judge_model, threshold)
    return metrics


def overall_score(metrics: list[MetricResult], all_metrics: list[Metric]) -> float:
    """Взвешенное среднее по метрикам (веса заданы в самих метриках)."""
    weights = {m.name: m.weight for m in all_metrics}
    total_weight = sum(weights.get(m.name, 1.0) for m in metrics)
    if total_weight == 0:
        return 0.0
    return sum(m.score * weights.get(m.name, 1.0) for m in metrics) / total_weight


def merge_responses(responses: list[ChatbotResponse]) -> ChatbotResponse:
    """Схлопывает многоходовой диалог в один ответ для оценки.

    Сущности и источники диалога считаются накопительно: пользователь получил
    их за весь разговор, а не за одну реплику.
    """
    if len(responses) == 1:
        return responses[0]
    return ChatbotResponse(
        answer="\n\n".join(r.answer for r in responses),
        sources=[s for r in responses for s in r.sources],
        trace=[step for r in responses for step in (r.trace or [])] or None,
        raw={"merged_turns": len(responses)},
    )


def evaluate_case(
    case: EvalCase,
    client: ChatbotClient,
    settings: Settings | None = None,
) -> Evaluation:
    """Прогоняет один тест-кейс и считает по нему все метрики.

    Ошибка обращения к чат-боту не роняет прогон: кейс помечается failed
    с текстом ошибки, остальные кейсы продолжают выполняться.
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
                overall_score=0.0,
                passed=False,
                error=str(exc),
            ),
            responses=[empty],
        )

    merged = merge_responses(responses)
    metrics = build_metrics(case, settings)
    metric_results = [m.measure(case, merged) for m in metrics]

    score = overall_score(metric_results, metrics)
    gates_ok = all(m.passed for m in metric_results if m.is_gate)
    passed = gates_ok and score >= case.evaluation.min_score

    result = CaseResult(
        case_id=case.id,
        category=case.category,
        question=case.question,
        answer=merged.answer,
        overall_score=round(score, 4),
        passed=passed,
        metrics=metric_results,
        missing_entities=DomainEntityCoverageMetric.missing_entities(case, merged),
        missing_source_types=SourceTraceabilityMetric.missing_source_types(case, merged),
    )
    return Evaluation(result=result, responses=responses)


def evaluate_cases(
    cases: list[EvalCase],
    client: ChatbotClient,
    settings: Settings | None = None,
) -> list[CaseResult]:
    """Прогоняет список кейсов подряд и возвращает результаты."""
    settings = settings or get_settings()
    return [evaluate_case(case, client, settings).result for case in cases]
