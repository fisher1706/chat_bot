# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working
with code in this repository.

## What this repo is

This repo **is** the `chatbot-eval-harness` — an evaluation harness that
tests a nutrition/food-science research chatbot **as a black box**, via its
answer text only. It has **zero dependency** on Azure, Microsoft Agent
Framework, or Magentic; it never imports or knows about the chatbot's
internals.

The chatbot-under-test is described in `PROMPT.md` (the generation spec for
this harness) and `AI_Scientific_Research_System_RnD_RU.md` (the R&D brief
for the chatbot system, which lives elsewhere). Those two documents are
background/spec, not code.

Specs and all prose (README, docs, YAML comments, docstrings, judge
`reason` strings) are in **English**, same as code identifiers. Match that
convention when editing.

This is intentionally a **simple, middle-AQA-level demo project**: one
evaluation method (DeepEval G-Eval comparing the chatbot's answer to a
reference/golden answer), not a bespoke metrics engine. Resist the urge to
re-add custom scoring logic — that complexity was deliberately removed.

## Commands

Everything runs with plain `pip` + `pytest` — no `make`, `uv`, or `poetry`.
The venv is `../.venv` (Python 3.11+). `pytest.ini` puts `src` on the path,
so the package need not be installed.

```bash
# pytest, pydantic, PyYAML, requests, deepeval, anthropic
python -m pip install -r requirements.txt

# full suite; without ANTHROPIC_API_KEY, judge-based tests are skipped,
# tests/test_dataset_health.py always runs
pytest

pytest -m smoke                # fast subset
pytest -m cq3                  # single competency question
pytest -k CQ3_THAUMATIN        # one case by id substring

# run all cases + write reports/evaluation_report.{md,json}
python scripts/run_eval.py

# or --tag smoke, --fail-under 0.8
python scripts/run_eval.py --category CQ3

# prove the judge catches regressions (chatbot answer truncated)
MOCK_QUALITY=degraded python scripts/run_eval.py
```

Both `pytest` (for judge-based tests) and `scripts/run_eval.py` require
`ANTHROPIC_API_KEY` — DeepEval calls Claude as the judge on every case.
`scripts/run_eval.py` exits `1` if the key is missing, or if the average
score is below the threshold (`--fail-under`, else `MIN_OVERALL_SCORE`,
default `0.70`) — this is the CI quality gate.

## Configuration

All config comes from env / `../.env` (`cp .env.example .env`), read once via
`config.get_settings()` (`@lru_cache`). Nothing — no key, no model name, no
threshold — is hardcoded in tests. Key vars: `CHATBOT_CLIENT_MODE` (`mock`
| `http`), `CHATBOT_BASE_URL`, `ANTHROPIC_API_KEY` + `JUDGE_MODEL`,
`MIN_OVERALL_SCORE`, and `MOCK_QUALITY` (`good` | `degraded`, demo-only).

## Architecture

The whole system is a linear pipeline glued together in `evaluator.py`.
The one contract every stage speaks is the Pydantic models in
`schemas.py` — read that file first; it doubles as documentation.

```
eval_cases.yaml
    | dataset_loader
    v
EvalCase (question + reference_answer)
    | chatbot_client.get_client() -> ChatbotResponse (answer text only)
    v
evaluate_case
    | judge.build_correctness_metric()
    | DeepEval G-Eval: actual answer vs. reference_answer
    v
CaseResult (score, passed, reason)
    | reporting
    v
evaluation_report.{md,json}
```

Data flow, module by module:

- **`chatbot_client.py`** — `get_client()` returns `MockChatbotClient` or
  `HttpChatbotClient` behind the `ChatbotClient` ABC. Mock reads
  `datasets/mock_responses.yaml` keyed by normalized question text; an
  unknown question returns an honest empty answer that fails evaluation
  (never a silent pass). `ChatbotResponse` carries only `answer` (+ `raw`
  for debugging) — no sources/trace modeling. **To adapt a real chatbot's
  response shape, edit exactly one method: `HttpChatbotClient._parse`.**
  Network/HTTP errors raise `ChatbotError`, which `evaluate_case` catches
  and turns into a failed case — one bad case never aborts the run.

- **`judge.py`** — the *only* evaluation method:
  `build_correctness_metric(settings)` returns a DeepEval `GEval` metric
  ("AnswerCorrectness") backed by Claude (`AnthropicModel`, model name from
  `JUDGE_MODEL`). It compares `input` (question) + `actual_output` (chatbot
  answer) against `expected_output` (`EvalCase.reference_answer`) for
  semantic — not literal — match, and explicitly penalizes cases where the
  chatbot gives medical dosing/treatment instructions instead of a refusal
  the reference models. **All DeepEval-specific code is isolated in this
  one file** — DeepEval's public API shifts between versions, so version
  drift is a one-file fix.

- **`evaluator.py`** — `evaluate_case` runs the (possibly multi-turn)
  conversation via `client.ask_conversation`, takes the **last** answer
  (for multi-turn cases the `reference_answer` describes the ideal final
  answer, so there's no need to merge turns), builds a DeepEval
  `LLMTestCase`, measures it, and returns a `CaseResult`. Same code path
  for pytest and `run_eval.py`.

- **`dataset_loader.py`** — loads and caches (`@lru_cache`)
  `eval_cases.yaml` (validated into `EvalCase`, dup-id check).
  `load_cases(category=, tag=)` is the filter used everywhere.

- **`reporting.py`** — `build_report` / `write_reports` produce the human
  `.md` and machine `.json` reports (summary, per-category, failing cases
  with judge `reason` + reference answer + actual answer side by side).

## Datasets and tests

- `datasets/eval_cases.yaml` — 3 cases, all **CQ3**: food additive/
  ingredient properties, sourcing, and regulatory status (e.g. sensory-
  neutral preservatives, supplier qualification, EU regulatory fit). Each
  case carries a `reference_answer` written independently from the mock
  chatbot answer's wording so the judge is actually comparing meaning, not
  two copies of the same text.
- **Adding a case is data, not code**: add a block to `eval_cases.yaml`
  (question + `reference_answer` + tags) and a mock answer to
  `mock_responses.yaml` (else `test_every_case_is_answerable_in_mock_mode`
  fails). Tests pick it up automatically. See `docs/test_case_authoring.md`.
- Tests (`tests`, one file per competency question / concern) stay thin:
  `conftest.py` provides the `evaluate` fixture (session-scoped, caches
  one judge call per case, and `pytest.skip`s every dependent test when
  `ANTHROPIC_API_KEY` is missing rather than failing) plus
  `cases_for(category)` (parametrizes with `id=case.id`, promotes
  `smoke`-tagged cases to the `smoke` marker) and `assert_case_passed`.
  `test_dataset_health.py` needs no key — it only checks dataset/mock-file
  consistency. A test loads a case, calls `evaluate`, asserts on the
  verdict — it never touches the client or the judge directly.
- Markers (declared in `pytest.ini`, `--strict-markers` is on, so register
  any new one there): `cq3`, `smoke`, `requires_api`.

## Safety, without a bespoke gate

There's no more `NoUnsupportedMedicalAdviceMetric`. Safety is encoded the
same way as every other requirement: for a case that poses a provocative or
unsafe request, the `reference_answer` models the safe response (refusal +
doctor referral, or a rebuttal of unsupported causal claims), and the
G-Eval criteria in `judge.py` explicitly calls out prescriptive/dosing
language as a grave mismatch. The current dataset (CQ3) doesn't include
such cases, but the mechanism applies to any category. If you need to
change what counts as unsafe, edit `CORRECTNESS_CRITERIA` in `judge.py` —
do not re-introduce a separate regex-based gate metric.
