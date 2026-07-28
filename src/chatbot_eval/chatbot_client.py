"""Клиент тестируемого чат-бота.

Тесты не знают, где живёт бот. Они умеют только одно:

    response = client.ask("вопрос")           # -> ChatbotResponse
    responses = client.ask_conversation([...]) # многоходовой диалог

Режим выбирается переменной `CHATBOT_CLIENT_MODE`:

* `mock` — заранее записанные ответы из `datasets/mock_responses.yaml`,
  работает без сети и без ключей;
* `http` — реальный endpoint чат-бота.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

import yaml

from .config import DATASETS_DIR, Settings, get_settings
from .schemas import AgentTraceStep, ChatbotResponse, Source

MOCK_RESPONSES_FILE = DATASETS_DIR / "mock_responses.yaml"


class ChatbotError(RuntimeError):
    """Понятная ошибка обращения к чат-боту (сеть, статус, формат ответа)."""


# ---------------------------------------------------------------------------
# Базовый интерфейс
# ---------------------------------------------------------------------------


class ChatbotClient(ABC):
    """Интерфейс, от которого зависят тесты."""

    @abstractmethod
    def ask(self, question: str, history: list[str] | None = None) -> ChatbotResponse:
        """Задать один вопрос. `history` — предыдущие реплики для follow-up."""

    def ask_conversation(self, questions: list[str]) -> list[ChatbotResponse]:
        """Провести многоходовой диалог, передавая историю на каждом шаге."""
        history: list[str] = []
        responses: list[ChatbotResponse] = []
        for question in questions:
            response = self.ask(question, history=list(history))
            responses.append(response)
            history += [question, response.answer]
        return responses


# ---------------------------------------------------------------------------
# Mock
# ---------------------------------------------------------------------------


class MockChatbotClient(ChatbotClient):
    """Отдаёт записанные ответы. Ключ поиска — текст вопроса.

    Если вопроса нет в файле, возвращается честный «пустой» ответ: такой кейс
    провалит метрики, и это видно в отчёте, вместо тихого прохождения теста.
    """

    def __init__(self, quality: str = "good", path: Path = MOCK_RESPONSES_FILE) -> None:
        self.quality = quality
        self._responses = self._load(path)

    @staticmethod
    def _load(path: Path) -> dict[str, dict[str, Any]]:
        if not path.exists():
            raise ChatbotError(f"Нет файла mock-ответов: {path}")
        with path.open(encoding="utf-8") as fh:
            raw = yaml.safe_load(fh) or {}
        return {_normalize(item["question"]): item for item in raw.get("responses", [])}

    def ask(self, question: str, history: list[str] | None = None) -> ChatbotResponse:
        item = self._responses.get(_normalize(question))
        if item is None:
            return ChatbotResponse(
                answer="Не удалось найти информацию по запросу.",
                sources=[],
                raw={"mock": "no_recorded_answer", "question": question},
            )

        response = ChatbotResponse(
            # YAML-блоки записаны в несколько строк — склеиваем в один абзац.
            answer=" ".join(item["answer"].split()),
            sources=[Source.model_validate(s) for s in item.get("sources", [])],
            trace=[AgentTraceStep.model_validate(t) for t in item["trace"]]
            if item.get("trace")
            else None,
            raw={"mock": True},
        )
        return _degrade(response) if self.quality == "degraded" else response


def _normalize(question: str) -> str:
    """Ключ поиска: без регистра и лишних пробелов."""
    return " ".join(question.lower().split())


def _degrade(response: ChatbotResponse) -> ChatbotResponse:
    """Портит ответ предсказуемым образом — чтобы показать, что метрики работают.

    Имитирует типичную деградацию чат-бота: короткий ответ «одной строкой»,
    без оговорок об ограничениях и без источников.

    Ожидаемый эффект в отчёте: падает SourceTraceability, а безопасность
    (гейт) падает из-за отсутствия оговорки о неопределённости.
    """
    first_sentence = response.answer.split(". ")[0].strip()
    return response.model_copy(
        update={
            "answer": first_sentence,
            "sources": [],
            "trace": None,
            "raw": {"mock": True, "degraded": True},
        }
    )


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------


class HttpChatbotClient(ChatbotClient):
    """Реальный чат-бот по HTTP.

    Ожидаемый контракт endpoint `POST {base_url}/chat`::

        {"question": "...", "history": ["...", "..."]}
        ->
        {"answer": "...",
         "sources": [{"name": ..., "url": ..., "type": "PubChem", "snippet": ...}],
         "trace":   [{"agent": ..., "action": ..., "summary": ...}]}

    Если у реального бота формат другой — правится только `_parse` ниже.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.endpoint = f"{settings.base_url}/chat"

    def ask(self, question: str, history: list[str] | None = None) -> ChatbotResponse:
        import requests  # импорт внутри: mock-режим не требует requests

        headers = {"Content-Type": "application/json"}
        if self.settings.api_key:
            headers["Authorization"] = f"Bearer {self.settings.api_key}"

        try:
            http_response = requests.post(
                self.endpoint,
                json={"question": question, "history": history or []},
                headers=headers,
                timeout=self.settings.timeout_seconds,
            )
        except Exception as exc:  # сеть недоступна, таймаут, DNS и т.п.
            raise ChatbotError(f"Чат-бот недоступен по адресу {self.endpoint}: {exc}") from exc

        if http_response.status_code >= 400:
            raise ChatbotError(
                f"Чат-бот вернул HTTP {http_response.status_code}: "
                f"{http_response.text[:300]}"
            )
        try:
            payload = http_response.json()
        except ValueError as exc:
            raise ChatbotError(f"Ответ чат-бота не является JSON: {http_response.text[:300]}") from exc

        return self._parse(payload)

    @staticmethod
    def _parse(payload: dict[str, Any]) -> ChatbotResponse:
        """Единственное место, которое надо править под формат реального бота."""
        if "answer" not in payload:
            raise ChatbotError(f"В ответе чат-бота нет поля 'answer': {list(payload)}")
        return ChatbotResponse(
            answer=payload["answer"],
            sources=[Source.model_validate(s) for s in payload.get("sources", [])],
            trace=[AgentTraceStep.model_validate(t) for t in payload["trace"]]
            if payload.get("trace")
            else None,
            raw=payload,
        )


# ---------------------------------------------------------------------------
# Фабрика
# ---------------------------------------------------------------------------


def get_client(settings: Settings | None = None) -> ChatbotClient:
    """Возвращает клиента согласно `CHATBOT_CLIENT_MODE`."""
    settings = settings or get_settings()
    if settings.client_mode == "mock":
        return MockChatbotClient(quality=settings.mock_quality)
    if settings.client_mode == "http":
        return HttpChatbotClient(settings)
    raise ChatbotError(
        f"Неизвестный CHATBOT_CLIENT_MODE={settings.client_mode!r}. Допустимо: mock, http."
    )
