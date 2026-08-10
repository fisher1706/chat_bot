# chatbot-eval-harness

A lightweight evaluation framework for a nutrition/food-science research
chatbot.

The chatbot is tested **as a black box** — only through its text answers.
This harness has no dependency on Azure, Microsoft Agent Framework, or
Magentic.

## Contents

1. [What it does](#1-what-it-does)
2. [Quick start](#2-quick-start)
3. [Wiring in a real chatbot](#3-wiring-in-a-real-chatbot)
4. [Adding a test case](#4-adding-a-test-case)
5. [Reading the report](#5-reading-the-report)
6. [pytest markers](#6-pytest-markers)
7. [CI](#7-ci)
8. [Project layout](#8-project-layout)

---

## 1. What it does

The harness takes questions from `datasets/eval_cases.yaml`, sends each one to
the chatbot, and scores the answer against a reference answer using
**DeepEval G-Eval** — Claude acts as judge and rates semantic match on a
0.0–1.0 scale (not verbatim text match).

```
question -> chatbot_client -> bot answer (actual_output)
                                   |
eval_cases.yaml -> reference_answer (expected_output)
                                   |
                    DeepEval GEval("AnswerCorrectness")
                                   |
                         pytest assert / report
```

A case **passes** when its score is `>= MIN_OVERALL_SCORE` (default `0.70`).
There is only one evaluation method, so when a test fails, the reason is
always a human-readable `reason` string from the LLM judge — no separate
metrics to reconcile.

The dataset covers:

| Category | What it checks |
|---|---|
| **CQ3** | Food additive/ingredient properties, sourcing, and regulatory status |

---

## 2. Quick start

Requires Python 3.11+. Everything runs with plain `pip` + `pytest` — no
`make`, `uv`, or `poetry`.

```bash
# pytest, pydantic, PyYAML, deepeval, anthropic
python -m pip install -r requirements.txt

# then add your ANTHROPIC_API_KEY
cp .env.example .env
```

The chatbot runs in **mock mode** by default, so no network call is needed to
get an answer (`datasets/mock_responses.yaml` supplies it) — but scoring an
answer against the reference still calls Claude as judge, so that step needs
`ANTHROPIC_API_KEY`.

```bash
# no ANTHROPIC_API_KEY: judge-based tests are skipped, dataset integrity
# checks (tests/test_dataset_health.py) still run
pytest

# with a key: real evaluation
pytest -m smoke                         # fast subset

# run all cases, write a report to reports/
python scripts/run_eval.py

# fast subset via the script
python scripts/run_eval.py --tag smoke
```

To see the judge actually catch a regression, force the mock chatbot to give
a degraded answer and watch the scores drop:

```bash
MOCK_QUALITY=degraded python scripts/run_eval.py
```

---

## 3. Wiring in a real chatbot

```bash
# .env
CHATBOT_CLIENT_MODE=http
CHATBOT_BASE_URL=https://your-chatbot.example.com
CHATBOT_API_KEY=...
```

Expected endpoint contract — `POST {CHATBOT_BASE_URL}/chat`:

```jsonc
// request
{"question": "...", "history": ["previous question", "previous answer"]}

// response
{"answer": "..."}
```

If your bot's response shape differs, you only need to edit **one method**:
`HttpChatbotClient._parse` in `src/chatbot_eval/chatbot_client.py`.

Network and HTTP errors don't crash the run — the offending case is marked
`FAIL` with the error text, and the rest keep going.

---

## 4. Adding a test case

A case is data, not code. Add a block to `datasets/eval_cases.yaml`:

```yaml
  - id: CQ3_MY_NEW_CASE_004
    category: CQ3
    question: >-
      As a Product Developer, I want to know which natural colorants are
      approved for use in beverages in the EU, so that I can reformulate a
      product without synthetic dyes.
    reference_answer: |
      EU-approved natural colorants for beverages include anthocyanins
      (E163), carotenoids (E160a), and curcumin (E100), each subject to
      specific usage limits under EU food additive regulations.
    tags: [ingredient, colorant, regulatory]
```

...and a matching mock answer to `datasets/mock_responses.yaml` — a missing
one is caught by `test_every_case_is_answerable_in_mock_mode`. Tests pick up
new cases automatically; see `docs/test_case_authoring.md` for details.

---

## 5. Reading the report

`python scripts/run_eval.py` writes two files:

* `reports/evaluation_report.md` — for humans
* `reports/evaluation_report.json` — for CI and dashboards

Each report has a summary (pass/fail counts, average score), a breakdown
by category, and — for every failing case — the judge's `reason`, the
reference answer, and the bot's actual answer side by side for quick
comparison.

---

## 6. pytest markers

| Marker | Selects |
|---|---|
| `cq3` | One competency question |
| `smoke` | Fast subset for a quick sanity check |
| `requires_api` | Tests that need `ANTHROPIC_API_KEY` |

```bash
pytest -m smoke                 # fast sanity check
pytest -m cq3                   # CQ3 only
```

Markers are declared in `pytest.ini` (`--strict-markers` is on — register any
new marker there before using it).

---

## 7. CI

```bash
python -m pip install -r requirements.txt

# without a key: judge-based tests are skipped
pytest

# requires ANTHROPIC_API_KEY; publish the report as a build artifact
python scripts/run_eval.py
```

`scripts/run_eval.py` exits `1` if the average score falls below
`MIN_OVERALL_SCORE` — that's the quality gate. Override the threshold with
the `--fail-under` flag or the `MIN_OVERALL_SCORE` environment variable.

To evaluate a real (non-mock) bot in CI, set `CHATBOT_CLIENT_MODE=http` and
`CHATBOT_BASE_URL` in the job, and pass secrets for the API keys.

---

## 8. Project layout

```text
src/chatbot_eval/
  schemas.py         # pydantic models: the shared contract between parts
  config.py          # settings from the environment / .env
  chatbot_client.py  # mock and http clients
  dataset_loader.py  # reads eval_cases.yaml
  judge.py           # the only metric: DeepEval G-Eval vs. the reference
  evaluator.py       # glue: ask -> compare -> verdict
  reporting.py       # markdown/json reports
tests/                # pytest: one file per competency question/concern
datasets/             # eval_cases.yaml (+ reference_answer),
                       # mock_responses.yaml
scripts/              # run_eval.py, generate_report.py
docs/                 # case-authoring guide
```
