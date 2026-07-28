PYTHON ?= python
PIP ?= $(PYTHON) -m pip

.DEFAULT_GOAL := help

help:  ## Показать доступные команды
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  %-16s %s\n", $$1, $$2}'

install:  ## Установить зависимости
	$(PIP) install -r requirements.txt

install-judge:  ## Доустановить DeepEval и Anthropic SDK (LLM-as-a-judge)
	$(PIP) install -r requirements-judge.txt

test:  ## Прогнать все тесты (по умолчанию mock-режим)
	$(PYTHON) -m pytest

test-smoke:  ## Быстрый набор тестов
	$(PYTHON) -m pytest -m smoke

eval:  ## Прогнать все evaluation-кейсы и сформировать отчёт
	$(PYTHON) scripts/run_eval.py

eval-smoke:  ## Прогнать быстрый subset кейсов
	$(PYTHON) scripts/run_eval.py --tag smoke

eval-degraded:  ## Демонстрация: ухудшенные ответы бота и их отлов метриками
	MOCK_QUALITY=degraded $(PYTHON) scripts/run_eval.py

report:  ## Пересобрать Markdown-отчёт из JSON
	$(PYTHON) scripts/generate_report.py

clean:  ## Удалить отчёты и кеши
	rm -f reports/evaluation_report.md reports/evaluation_report.json
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	rm -rf .pytest_cache

.PHONY: help install install-judge test test-smoke eval eval-smoke eval-degraded report clean
