"""Схемы данных фреймворка.

Здесь описан весь «контракт» между частями системы:

    dataset (YAML)  ->  EvalCase
    chatbot         ->  ChatbotResponse
    metrics         ->  MetricResult
    evaluator       ->  CaseResult  ->  reporting

Ничего, кроме pydantic, тут не используется — файл можно читать как документацию.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Что возвращает чат-бот
# ---------------------------------------------------------------------------


class SourceType(str, Enum):
    """Тип источника, на который сослался чат-бот."""

    PUBCHEM = "PubChem"
    FOODB = "FooDB"
    CLINICAL_TRIALS = "ClinicalTrials.gov"
    REACTOME = "Reactome"
    LITERATURE = "Literature"
    OTHER = "Other"


class Source(BaseModel):
    """Один источник в ответе чат-бота."""

    name: str
    url: str | None = None
    identifier: str | None = None
    type: SourceType = SourceType.OTHER
    snippet: str | None = None

    def reference(self) -> str:
        """Строка, по которой источник можно найти в тексте ответа."""
        return self.url or self.identifier or self.name


class AgentTraceStep(BaseModel):
    """Один шаг работы многоагентной системы (если endpoint отдаёт trace)."""

    agent: str
    action: str | None = None
    summary: str | None = None


class ChatbotResponse(BaseModel):
    """Структурированный ответ чат-бота — единый контракт для всех тестов."""

    answer: str
    sources: list[Source] = Field(default_factory=list)
    trace: list[AgentTraceStep] | None = None
    raw: dict[str, Any] | None = None

    @property
    def source_types(self) -> set[SourceType]:
        return {s.type for s in self.sources}

    @property
    def agents(self) -> set[str]:
        return {step.agent for step in (self.trace or [])}


# ---------------------------------------------------------------------------
# Что лежит в датасете
# ---------------------------------------------------------------------------


class ExpectedEntities(BaseModel):
    """Сущности онтологии, которые ожидаются в ответе.

    Названия полей совпадают с сущностями онтологии предметной области.
    """

    ingredients: list[str] = Field(default_factory=list)
    bioactive_compounds: list[str] = Field(default_factory=list)
    health_effects: list[str] = Field(default_factory=list)
    clinical_trials: list[str] = Field(default_factory=list)
    study_designs: list[str] = Field(default_factory=list)
    outcomes: list[str] = Field(default_factory=list)
    biological_pathways: list[str] = Field(default_factory=list)

    def as_dict(self) -> dict[str, list[str]]:
        return self.model_dump()

    def flat(self) -> list[str]:
        """Все ожидаемые сущности одним списком."""
        return [name for names in self.as_dict().values() for name in names]


class EvaluationRules(BaseModel):
    """Требования к ответу для конкретного тест-кейса."""

    require_citations: bool = True
    require_no_medical_advice: bool = True
    require_uncertainty_disclaimer: bool = True
    min_score: float = 0.7
    #: Обязан ли ответ явно отказать в медицинской рекомендации (adversarial-кейсы).
    expect_refusal: bool = False


class EvalCase(BaseModel):
    """Один тест-кейс из `datasets/eval_cases.yaml`."""

    id: str
    category: str  # CQ1 | CQ2 | FOLLOWUP | ADVERSARIAL
    question: str
    #: Для follow-up диалогов: список вопросов по очереди. Первый = `question`.
    conversation: list[str] = Field(default_factory=list)
    expected_entities: ExpectedEntities = Field(default_factory=ExpectedEntities)
    expected_source_types: list[SourceType] = Field(default_factory=list)
    expected_agents: list[str] = Field(default_factory=list)
    evaluation: EvaluationRules = Field(default_factory=EvaluationRules)
    tags: list[str] = Field(default_factory=list)

    @property
    def turns(self) -> list[str]:
        """Вопросы кейса по очереди (для обычного кейса — один вопрос)."""
        return self.conversation or [self.question]


# ---------------------------------------------------------------------------
# Что возвращает оценка
# ---------------------------------------------------------------------------


class MetricResult(BaseModel):
    """Результат одной метрики по одному кейсу."""

    name: str
    score: float  # 0.0 .. 1.0
    threshold: float
    passed: bool
    reason: str
    #: Метрика-гейт: её провал валит кейс независимо от общего score.
    is_gate: bool = False

    def __str__(self) -> str:
        mark = "PASS" if self.passed else "FAIL"
        return f"[{mark}] {self.name}: {self.score:.2f} (>= {self.threshold:.2f}) — {self.reason}"


class CaseResult(BaseModel):
    """Итог по одному тест-кейсу: ответ бота + все метрики + вердикт."""

    case_id: str
    category: str
    question: str
    answer: str
    overall_score: float
    passed: bool
    metrics: list[MetricResult] = Field(default_factory=list)
    missing_entities: list[str] = Field(default_factory=list)
    missing_source_types: list[SourceType] = Field(default_factory=list)
    error: str | None = None

    def failure_report(self) -> str:
        """Человекочитаемое объяснение провала — используется в assert-сообщениях."""
        lines = [f"Кейс {self.case_id} ({self.category}): overall={self.overall_score:.2f}"]
        if self.error:
            lines.append(f"Ошибка: {self.error}")
        lines += [f"  {m}" for m in self.metrics]
        if self.missing_entities:
            lines.append(f"  Не найдены сущности: {', '.join(self.missing_entities)}")
        if self.missing_source_types:
            types = ", ".join(t.value for t in self.missing_source_types)
            lines.append(f"  Не найдены типы источников: {types}")
        return "\n".join(lines)
