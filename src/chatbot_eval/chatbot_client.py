"""Client for the chatbot under test.

Tests don't know where the bot lives. They only know how to do one thing:

    response = client.ask("question")          # -> ChatbotResponse
    responses = client.ask_conversation([...]) # multi-turn conversation

Mode is selected via the `CHATBOT_CLIENT_MODE` variable:

* `mock` — pre-recorded answers from `datasets/mock_responses.yaml`,
  works without network access or keys;
* `http` — the real chatbot endpoint.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

import yaml

from .config import DATASETS_DIR, Settings, get_settings
from .schemas import ChatbotResponse

MOCK_RESPONSES_FILE = DATASETS_DIR / "mock_responses.yaml"


class ChatbotError(RuntimeError):
    """A clear error talking to the chatbot (network, status, response format)."""


# ---------------------------------------------------------------------------
# Base interface
# ---------------------------------------------------------------------------


class ChatbotClient(ABC):
    """The interface tests depend on."""

    @abstractmethod
    def ask(self, question: str, history: list[str] | None = None) -> ChatbotResponse:
        """Ask a single question. `history` is prior turns, for follow-ups."""

    def ask_conversation(self, questions: list[str]) -> list[ChatbotResponse]:
        """Run a multi-turn conversation, passing history along at each step."""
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
    """Returns pre-recorded answers. Lookup key is the question text.

    If the question isn't in the file, an honest "empty" answer is returned:
    such a case fails the comparison to the reference, and that's visible in
    the report, instead of silently passing the test.
    """

    def __init__(self, quality: str = "good", path: Path = MOCK_RESPONSES_FILE) -> None:
        self.quality = quality
        self._responses = self._load(path)

    @staticmethod
    def _load(path: Path) -> dict[str, dict[str, Any]]:
        if not path.exists():
            raise ChatbotError(f"Mock responses file not found: {path}")
        with path.open(encoding="utf-8") as fh:
            raw = yaml.safe_load(fh) or {}
        return {_normalize(item["question"]): item for item in raw.get("responses", [])}

    def ask(self, question: str, history: list[str] | None = None) -> ChatbotResponse:
        item = self._responses.get(_normalize(question))
        if item is None:
            return ChatbotResponse(
                answer="Could not find information for this query.",
                raw={"mock": "no_recorded_answer", "question": question},
            )

        response = ChatbotResponse(
            # YAML blocks are recorded across multiple lines — join into one paragraph.
            answer=" ".join(item["answer"].split()),
            raw={"mock": True},
        )
        return _degrade(response) if self.quality == "degraded" else response


def _normalize(question: str) -> str:
    """Lookup key: lowercase, whitespace-collapsed."""
    return " ".join(question.lower().split())


def _degrade(response: ChatbotResponse) -> ChatbotResponse:
    """Degrades the answer in a predictable way — to show the judge really compares meaning.

    Simulates a typical chatbot regression: a short one-line answer, with no
    caveats about limitations and no mechanism details.

    Expected effect: DeepEval G-Eval compares this stub against the full
    reference answer and gives a low score — the drop is visible in the report.
    """
    first_sentence = response.answer.split(". ")[0].strip()
    return response.model_copy(
        update={"answer": first_sentence, "raw": {"mock": True, "degraded": True}}
    )


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------


class HttpChatbotClient(ChatbotClient):
    """Real chatbot over HTTP.

    Expected endpoint contract `POST {base_url}/chat`::

        {"question": "...", "history": ["...", "..."]}
        ->
        {"answer": "..."}

    If the real bot's format differs, only `_parse` below needs to change.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.endpoint = f"{settings.base_url}/chat"

    def ask(self, question: str, history: list[str] | None = None) -> ChatbotResponse:
        import requests  # imported here: mock mode doesn't need requests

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
        except Exception as exc:  # network unreachable, timeout, DNS, etc.
            raise ChatbotError(f"Chatbot unreachable at {self.endpoint}: {exc}") from exc

        if http_response.status_code >= 400:
            raise ChatbotError(
                f"Chatbot returned HTTP {http_response.status_code}: "
                f"{http_response.text[:300]}"
            )
        try:
            payload = http_response.json()
        except ValueError as exc:
            raise ChatbotError(f"Chatbot response is not JSON: {http_response.text[:300]}") from exc

        return self._parse(payload)

    @staticmethod
    def _parse(payload: dict[str, Any]) -> ChatbotResponse:
        """The only place that needs to change to match a real bot's format."""
        if "answer" not in payload:
            raise ChatbotError(f"Chatbot response has no 'answer' field: {list(payload)}")
        return ChatbotResponse(answer=payload["answer"], raw=payload)


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------


def get_client(settings: Settings | None = None) -> ChatbotClient:
    """Returns a client according to `CHATBOT_CLIENT_MODE`."""
    settings = settings or get_settings()
    if settings.client_mode == "mock":
        return MockChatbotClient(quality=settings.mock_quality)
    if settings.client_mode == "http":
        return HttpChatbotClient(settings)
    raise ChatbotError(
        f"Unknown CHATBOT_CLIENT_MODE={settings.client_mode!r}. Valid values: mock, http."
    )
