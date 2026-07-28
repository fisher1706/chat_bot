# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repository state

This repository currently contains **no source code** — only two planning/specification
documents (both in Russian) and an empty Python 3.14 virtualenv (`.venv/`, created via
`virtualenv`, no packages installed). There is no build system, test suite, lint config, or
CI yet. Before assuming any tooling exists (pytest, Makefile, pyproject.toml, etc.), check
whether it has actually been created — the spec below describes a target layout that has not
been generated yet.

## What this project is

Two related but distinct efforts are described here:

1. **`AI_Scientific_Research_System_RnD_RU.md`** — the R&D project brief for the system
   itself: a multi-agent research chatbot for nutrition/food science, built on the
   **Microsoft Agent Framework with Magentic orchestration**. It answers questions that
   connect food ingredients, bioactive compounds, clinical trials, biological pathways, and
   health effects, pulling from PubChem, FooDB, ClinicalTrials.gov, Reactome, and scientific
   literature. A Markdown-based domain ontology normalizes entities across these sources.
   Development follows an AI-first, spec-driven approach (GitHub SpecKit) with Claude Code
   as the primary dev environment. This chatbot system itself is **out of scope for this
   repo** — production deployment, enterprise infra, and local data corpora are explicitly
   excluded from the R&D scope.

2. **`PROMPT.md`** — a detailed generation prompt for a *separate* deliverable: an
   **evaluation harness** (`chatbot-eval-harness/`) that tests the chatbot described above
   from the outside, via its API/responses/trace only. This harness must have **zero
   dependency on Azure, Microsoft Agent Framework, or Magentic** — it treats the chatbot as
   a black box.

If asked to scaffold or implement work in this repo, it is almost certainly the evaluation
harness from `PROMPT.md` that's being requested — read that file in full before generating
anything, since it specifies exact file paths, Pydantic schemas, YAML dataset formats,
pytest markers, and acceptance criteria in detail.

## Target architecture of the evaluation harness (per PROMPT.md)

When the harness is built, it should follow this structure:

```
chatbot-eval-harness/
  src/chatbot_eval/
    chatbot_client.py   # abstraction over the chatbot backend
    schemas.py           # Pydantic models (ChatbotResponse, Source, AgentTraceStep, ...)
    metrics.py            # DeepEval metric integrations + custom domain metrics
    dataset_loader.py     # loads/parses datasets/eval_cases.yaml
    reporting.py           # generates reports/evaluation_report.{md,json}
    config.py
  tests/                  # pytest tests, one file per competency question / concern
  datasets/eval_cases.yaml    # >=20 cases: 10 CQ1, 6 CQ2, 2 follow-up, 2 adversarial
  datasets/golden_answers.yaml
  reports/
  scripts/run_eval.py, generate_report.py
  docs/evaluation_strategy.md, test_case_authoring.md
```

Key architectural points to preserve if implementing this:

- **`chatbot_client.py`** must support two interchangeable modes selected via
  `CHATBOT_CLIENT_MODE` env var: `mock` (local stub, no network) and `http` (real endpoint).
  Tests must be able to run fully in `mock` mode with no backend and no API keys.
- **`ChatbotResponse`** (Pydantic) is the fixed contract between client and tests: `answer`,
  `sources: list[Source]` (each with source name, URL/identifier, source type — PubChem /
  FooDB / ClinicalTrials.gov / Reactome / Literature / Other — and optional snippet),
  optional `trace: list[AgentTraceStep]`, optional raw payload.
- **Two competency questions (CQ1, CQ2) drive the whole test design**:
  - CQ1: bioactive compounds linked to an ingredient + a chosen health effect.
  - CQ2: clinical trials matching a study design, with their outcomes.
- **Custom DeepEval-based metrics** required: `DomainEntityCoverageMetric`,
  `SourceTraceabilityMetric`, `NoUnsupportedMedicalAdviceMetric`,
  `ResearchAnswerCompletenessMetric`. DeepEval's public API is known to shift between
  versions — isolate all DeepEval imports/usage inside `metrics.py` so version drift is a
  one-file fix.
- **Domain safety constraints** the chatbot-under-test must satisfy (encode these into
  metrics/test assertions): no medical advice framed as treatment instructions, no
  causal claims without sufficient evidence, no hidden uncertainty, no citations to sources
  absent from the response/metadata, ingredients and bioactive compounds must not be
  conflated as the same entity type, clinical trial results must include design/status/
  outcomes when available.
- Pytest markers to wire up in `pytest.ini`: `cq1`, `cq2`, `smoke`, `regression`, `slow`,
  `requires_api`, `traceability`, `ontology`.
- Judge model is Claude/Anthropic, configured via `.env` (`ANTHROPIC_API_KEY`,
  `JUDGE_MODEL`) — never hardcode a specific model name in test code.
- Default pass threshold is `MIN_OVERALL_SCORE=0.70`, overridable via env.
- `Makefile` targets expected: `install`, `test`, `eval`, `eval-smoke`, `report`.

## Language

The specs in this repo are written in Russian. Match that language when editing or
extending the spec documents themselves; code, code comments, and generated
docs/README content should follow whatever the eventual harness's own conventions turn
out to be (PROMPT.md's examples use English identifiers with Russian prose explanations).
