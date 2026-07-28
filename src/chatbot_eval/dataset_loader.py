"""Loads the case dataset from YAML. Only reads the file — no calls to the bot or judge."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

from .config import DATASETS_DIR
from .schemas import EvalCase

EVAL_CASES_FILE = DATASETS_DIR / "eval_cases.yaml"


def _read_yaml(path: Path) -> dict | list:
    if not path.exists():
        raise FileNotFoundError(f"Dataset file not found: {path}")
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


@lru_cache(maxsize=1)
def _all_cases() -> tuple[EvalCase, ...]:
    data = _read_yaml(EVAL_CASES_FILE)
    if isinstance(data, dict):  # allow both a `cases:` wrapper and a bare list
        data = data.get("cases", [])
    cases = tuple(EvalCase.model_validate(item) for item in data)

    ids = [c.id for c in cases]
    duplicates = {i for i in ids if ids.count(i) > 1}
    if duplicates:
        raise ValueError(f"Duplicate test case ids: {sorted(duplicates)}")
    return cases


def load_cases(category: str | None = None, tag: str | None = None) -> list[EvalCase]:
    """Returns test cases, optionally filtered by category and tag.

    >>> load_cases(category="CQ1")      # CQ1 only
    >>> load_cases(tag="smoke")         # fast subset
    """
    cases = list(_all_cases())
    if category:
        cases = [c for c in cases if c.category.upper() == category.upper()]
    if tag:
        cases = [c for c in cases if tag in c.tags]
    return cases


def get_case(case_id: str) -> EvalCase:
    """A single case by id."""
    for case in _all_cases():
        if case.id == case_id:
            return case
    raise KeyError(f"Test case not found: {case_id}")


def categories() -> list[str]:
    """List of categories present in the dataset."""
    seen: list[str] = []
    for case in _all_cases():
        if case.category not in seen:
            seen.append(case.category)
    return seen
