"""Framework configuration: everything comes from environment variables / `.env`.

Rule: no key and no model name is hardcoded in tests.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

#: Harness repo root (two levels above this file: src/chatbot_eval/).
ROOT = Path(__file__).resolve().parents[2]

DATASETS_DIR = ROOT / "datasets"
REPORTS_DIR = ROOT / "reports"


#: `.env` lives next to the harness or one level up (the project root that
#: contains the venv); the first file found wins, real env vars always win.
DOTENV_PATHS = (ROOT / ".env", ROOT.parent / ".env")


def _load_dotenv() -> None:
    """Loads `.env` if python-dotenv is installed. Without it, we don't fail."""
    try:
        from dotenv import load_dotenv
    except ImportError:  # graceful degradation: works with plain env vars
        return
    for path in DOTENV_PATHS:
        if path.is_file():
            load_dotenv(path, override=False)
            return


@dataclass(frozen=True)
class Settings:
    """Evaluation run settings."""

    # --- chatbot under test ---
    client_mode: str = "mock"  # mock | http
    base_url: str = "http://localhost:8000"
    api_key: str | None = None
    timeout_seconds: float = 60.0

    # --- judge: DeepEval G-Eval compares the bot's answer to the reference answer ---
    anthropic_api_key: str | None = None
    judge_model: str = "claude-sonnet-4-5"

    # --- passing threshold (shared across all cases) ---
    min_overall_score: float = 0.70

    # --- mock client behavior: good | degraded (demo of catching regressions) ---
    mock_quality: str = "good"

    @property
    def judge_available(self) -> bool:
        """Whether a key is available to call the LLM judge. Without it, no comparison to the reference is possible."""
        return bool(self.anthropic_api_key)

    def describe(self) -> str:
        judge = f"{self.judge_model} (available)" if self.judge_available else "no ANTHROPIC_API_KEY"
        return (
            f"mode={self.client_mode}, mock_quality={self.mock_quality}, "
            f"min_overall_score={self.min_overall_score}, judge={judge}"
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Reads the environment once per process."""
    _load_dotenv()
    return Settings(
        client_mode=os.getenv("CHATBOT_CLIENT_MODE", "mock").strip().lower(),
        base_url=os.getenv("CHATBOT_BASE_URL", "http://localhost:8000").rstrip("/"),
        api_key=os.getenv("CHATBOT_API_KEY") or None,
        timeout_seconds=float(os.getenv("CHATBOT_TIMEOUT", "60")),
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY") or None,
        judge_model=os.getenv("JUDGE_MODEL", "claude-sonnet-4-5"),
        min_overall_score=float(os.getenv("MIN_OVERALL_SCORE", "0.70")),
        mock_quality=os.getenv("MOCK_QUALITY", "good").strip().lower(),
    )
