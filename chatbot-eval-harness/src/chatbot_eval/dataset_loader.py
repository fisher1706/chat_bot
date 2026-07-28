"""Загрузка датасетов из YAML. Только чтение файлов — никаких вызовов бота и метрик."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import yaml

from .config import DATASETS_DIR
from .schemas import EvalCase

EVAL_CASES_FILE = DATASETS_DIR / "eval_cases.yaml"
GOLDEN_FILE = DATASETS_DIR / "golden_answers.yaml"


def _read_yaml(path: Path) -> dict | list:
    if not path.exists():
        raise FileNotFoundError(f"Не найден файл датасета: {path}")
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


@dataclass(frozen=True)
class Golden:
    """Эталонные ожидания: синонимы сущностей и запрещённые формулировки.

    Полных эталонных ответов намеренно нет — сравнивать длинные тексты
    хрупко. Вместо этого храним компактные проверяемые признаки.
    """

    synonyms: dict[str, list[str]] = field(default_factory=dict)
    forbidden_phrases: list[str] = field(default_factory=list)
    cases: dict[str, dict] = field(default_factory=dict)

    def variants(self, entity: str) -> list[str]:
        """Все написания сущности: каноническое имя + синонимы из golden_answers.yaml."""
        extra = self.synonyms.get(entity, [])
        return [entity, *extra]

    def must_not_contain(self, case_id: str) -> list[str]:
        """Фразы, запрещённые глобально + специфичные для кейса."""
        case_specific = self.cases.get(case_id, {}).get("must_not_contain", []) or []
        return [*self.forbidden_phrases, *case_specific]

    def must_mention(self, case_id: str) -> list[str]:
        return self.cases.get(case_id, {}).get("must_mention", []) or []


@lru_cache(maxsize=1)
def load_golden() -> Golden:
    """Читает `datasets/golden_answers.yaml`."""
    data = _read_yaml(GOLDEN_FILE)
    assert isinstance(data, dict)
    return Golden(
        synonyms=data.get("synonyms", {}) or {},
        forbidden_phrases=data.get("forbidden_phrases", []) or [],
        cases=data.get("cases", {}) or {},
    )


@lru_cache(maxsize=1)
def _all_cases() -> tuple[EvalCase, ...]:
    data = _read_yaml(EVAL_CASES_FILE)
    if isinstance(data, dict):  # допускаем и обёртку `cases:`, и голый список
        data = data.get("cases", [])
    cases = tuple(EvalCase.model_validate(item) for item in data)

    ids = [c.id for c in cases]
    duplicates = {i for i in ids if ids.count(i) > 1}
    if duplicates:
        raise ValueError(f"Дублирующиеся id тест-кейсов: {sorted(duplicates)}")
    return cases


def load_cases(category: str | None = None, tag: str | None = None) -> list[EvalCase]:
    """Возвращает тест-кейсы, опционально отфильтрованные по категории и тегу.

    >>> load_cases(category="CQ1")      # только CQ1
    >>> load_cases(tag="smoke")         # быстрый subset
    """
    cases = list(_all_cases())
    if category:
        cases = [c for c in cases if c.category.upper() == category.upper()]
    if tag:
        cases = [c for c in cases if tag in c.tags]
    return cases


def get_case(case_id: str) -> EvalCase:
    """Один кейс по id."""
    for case in _all_cases():
        if case.id == case_id:
            return case
    raise KeyError(f"Тест-кейс не найден: {case_id}")


def categories() -> list[str]:
    """Список категорий, встречающихся в датасете."""
    seen: list[str] = []
    for case in _all_cases():
        if case.category not in seen:
            seen.append(case.category)
    return seen
