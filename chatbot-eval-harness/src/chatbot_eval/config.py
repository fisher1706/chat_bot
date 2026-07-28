"""Конфигурация фреймворка: всё берётся из переменных окружения / `.env`.

Правило: ни один ключ и ни одно имя модели не хардкодится в тестах.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

#: Корень репозитория harness (на два уровня выше этого файла: src/chatbot_eval/).
ROOT = Path(__file__).resolve().parents[2]

DATASETS_DIR = ROOT / "datasets"
REPORTS_DIR = ROOT / "reports"


def _load_dotenv() -> None:
    """Подхватывает `.env`, если установлен python-dotenv. Без него — не падаем."""
    try:
        from dotenv import load_dotenv
    except ImportError:  # graceful degradation: работаем на «голых» env vars
        return
    load_dotenv(ROOT / ".env", override=False)


def _flag(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "y", "on"}


@dataclass(frozen=True)
class Settings:
    """Настройки запуска оценки."""

    # --- чат-бот под тестом ---
    client_mode: str = "mock"  # mock | http
    base_url: str = "http://localhost:8000"
    api_key: str | None = None
    timeout_seconds: float = 60.0

    # --- судья (LLM-as-a-judge) ---
    anthropic_api_key: str | None = None
    judge_model: str = "claude-sonnet-4-5"
    use_llm_judge: bool = False

    # --- пороги ---
    min_overall_score: float = 0.70

    # --- поведение mock-клиента: good | degraded (для демонстрации отлова проблем) ---
    mock_quality: str = "good"

    @property
    def llm_judge_available(self) -> bool:
        """LLM-судья включён и есть ключ — иначе работаем только на детерминированных метриках."""
        return self.use_llm_judge and bool(self.anthropic_api_key)

    def describe(self) -> str:
        judge = f"{self.judge_model} (on)" if self.llm_judge_available else "выключен"
        return (
            f"mode={self.client_mode}, mock_quality={self.mock_quality}, "
            f"min_overall_score={self.min_overall_score}, llm_judge={judge}"
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Читает окружение один раз за процесс."""
    _load_dotenv()
    return Settings(
        client_mode=os.getenv("CHATBOT_CLIENT_MODE", "mock").strip().lower(),
        base_url=os.getenv("CHATBOT_BASE_URL", "http://localhost:8000").rstrip("/"),
        api_key=os.getenv("CHATBOT_API_KEY") or None,
        timeout_seconds=float(os.getenv("CHATBOT_TIMEOUT", "60")),
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY") or None,
        judge_model=os.getenv("JUDGE_MODEL", "claude-sonnet-4-5"),
        use_llm_judge=_flag("USE_LLM_JUDGE", default=False),
        min_overall_score=float(os.getenv("MIN_OVERALL_SCORE", "0.70")),
        mock_quality=os.getenv("MOCK_QUALITY", "good").strip().lower(),
    )
