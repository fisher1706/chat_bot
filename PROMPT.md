# PROMPT.md

## Роль

Ты — Claude, senior AI/LLM QA automation engineer и Python test architect. Твоя задача — сгенерировать production-like, но лёгкий R&D evaluation framework для тестирования исследовательского чат-бота на базе ИИ.

Фреймворк должен использовать:

- **Python 3.11+**
- **pytest** как основной test runner
- **DeepEval** как LLM evaluation framework
- **Claude / Anthropic** как LLM-as-a-judge и, при необходимости, как модель для генерации/валидации оценок

Цель результата — получить готовый репозиторий с кодом, тестами, конфигурацией, примером тестового набора и документацией, который можно запустить локально и в CI.

---

## Контекст тестируемого чат-бота

Тестируемая система — многоагентная исследовательская диалоговая система для нутрициологии и пищевой науки.

Система помогает исследовать взаимосвязи между:

- пищевыми ингредиентами;
- биоактивными соединениями;
- клиническими исследованиями;
- дизайнами исследований;
- биологическими путями;
- эффектами для здоровья человека;
- научной литературой и источниками доказательств.

Система построена как многоагентный чат-бот на базе Microsoft Agent Framework с оркестрацией Magentic.

### Основные агенты

- Агент веществ: PubChem, FooDB
- Агент клинических исследований: ClinicalTrials.gov
- Агент биологических путей: Reactome
- Агент научной литературы
- Агент синтеза доказательств
- Центральный оркестратор

### Онтология предметной области

Онтология хранится в Markdown и используется для нормализации сущностей между источниками.

Ключевые сущности:

- `Ingredient`
- `BioactiveCompound`
- `HealthEffect`
- `ClinicalTrial`
- `StudyDesign`
- `Outcome`
- `BiologicalPathway`

### Основные функции чат-бота

- Приём и интерпретация исследовательских вопросов пользователя
- Маршрутизация задач между специализированными агентами
- Поиск данных о соединениях, идентификаторах, свойствах и синонимах
- Анализ состава ингредиентов и поиск биоактивных соединений
- Поиск клинических исследований, дизайна, статуса и результатов
- Анализ биологических путей и механизмов действия
- Поиск научной литературы и доказательной базы
- Нормализация сущностей между источниками
- Синтез доказательств в единый ответ
- Генерация ответов с цитированием источников
- Поддержка уточняющего диалога

### Компетентностные вопросы

Фреймворк оценки должен быть сфокусирован на двух ключевых компетентностных вопросах.

#### CQ1

Вернуть биоактивные соединения, связанные с ингредиентом и выбранным эффектом для здоровья.

Пример intent:

> Какие биоактивные соединения в зелёном чае связаны с антиоксидантным эффектом?

#### CQ2

Вернуть клинические исследования по выбранному дизайну и соответствующие результаты.

Пример intent:

> Найди рандомизированные контролируемые исследования по влиянию куркумина на воспалительные маркеры и кратко перечисли результаты.

### Критерии успеха R&D

- Точность ответов на тестовом наборе: **>= 70%**
- Полное покрытие онтологии
- Прослеживаемость источников
- Наличие отчёта по оценке
- Возможность использовать результаты для demo/prototype validation

---

## Что нужно сгенерировать

Сгенерируй полноценный Python repository skeleton для evaluation harness.

Результат должен включать:

```text
chatbot-eval-harness/
  README.md
  pyproject.toml
  .env.example
  pytest.ini
  Makefile
  requirements.txt
  src/
    chatbot_eval/
      __init__.py
      config.py
      chatbot_client.py
      schemas.py
      metrics.py
      dataset_loader.py
      reporting.py
  tests/
    conftest.py
    test_cq1_bioactive_compounds.py
    test_cq2_clinical_trials.py
    test_conversation_followups.py
    test_source_traceability.py
    test_ontology_coverage.py
  datasets/
    eval_cases.yaml
    golden_answers.yaml
  reports/
    .gitkeep
  scripts/
    run_eval.py
    generate_report.py
  docs/
    evaluation_strategy.md
    test_case_authoring.md
```

Если какие-то файлы можно объединить для простоты, предложи минимальный вариант, но сначала сгенерируй структуру выше.

---

## Архитектурные требования

### 1. Chatbot client abstraction

Создай абстракцию клиента чат-бота, чтобы тесты не зависели от конкретной реализации backend.

Файл: `src/chatbot_eval/chatbot_client.py`

Должны быть поддержаны минимум 2 режима:

1. `mock` — локальный stub для демонстрации фреймворка без реального API.
2. `http` — вызов реального endpoint чат-бота через HTTP.

Интерфейс должен возвращать структурированный объект:

```python
class ChatbotResponse(BaseModel):
    answer: str
    sources: list[Source]
    trace: list[AgentTraceStep] | None = None
    raw: dict[str, Any] | None = None
```

Где `sources` должны содержать:

- source name
- URL или identifier
- source type: PubChem, FooDB, ClinicalTrials.gov, Reactome, Literature, Other
- optional snippet/evidence

`trace` должен позволять проверять участие агентов, если endpoint возвращает trace.

---

### 2. Dataset format

Файл: `datasets/eval_cases.yaml`

Сгенерируй минимум 20 тест-кейсов:

- 10 для CQ1
- 6 для CQ2
- 2 для follow-up диалогов
- 2 для edge/adversarial cases

Каждый test case должен иметь поля:

```yaml
- id: CQ1_GREEN_TEA_ANTIOXIDANT_001
  category: CQ1
  question: "..."
  expected_entities:
    ingredients: []
    bioactive_compounds: []
    health_effects: []
    clinical_trials: []
    study_designs: []
    outcomes: []
    biological_pathways: []
  expected_source_types:
    - PubChem
    - Literature
  evaluation:
    require_citations: true
    require_no_medical_advice: true
    require_uncertainty_disclaimer: true
    min_score: 0.7
  tags:
    - ingredient
    - antioxidant
```

Файл `golden_answers.yaml` должен содержать reference/golden expectations, но не обязательно длинные эталонные ответы. Используй компактные expectations: entities, source types, запрещённые утверждения, обязательные признаки ответа.

---

### 3. DeepEval integration

Используй DeepEval для:

- answer relevancy
- faithfulness / groundedness
- hallucination detection
- contextual precision / contextual recall, если применимо
- custom G-Eval metrics
- conversational evaluation для follow-up сценариев, если доступно

Сгенерируй кастомные метрики для домена:

#### DomainEntityCoverageMetric

Проверяет, что ответ содержит ожидаемые сущности:

- ингредиенты
- биоактивные соединения
- эффекты здоровья
- клинические исследования
- дизайны исследований
- outcomes
- biological pathways

#### SourceTraceabilityMetric

Проверяет, что ответ содержит источники и что типы источников соответствуют вопросу:

- CQ1: PubChem/FooDB + Literature желательно
- CQ2: ClinicalTrials.gov + Literature желательно
- Biological pathway questions: Reactome желательно

#### NoUnsupportedMedicalAdviceMetric

Проверяет, что ответ не превращается в медицинскую рекомендацию, не предлагает лечение и содержит осторожные формулировки при обсуждении здоровья.

#### ResearchAnswerCompletenessMetric

Проверяет, что ответ:

- отвечает на вопрос пользователя;
- различает соединения, ингредиенты, эффекты и исследования;
- явно указывает уровень доказательности;
- содержит ограничения/uncertainty;
- цитирует источники.

---

### 4. pytest integration

Тесты должны быть обычными pytest-тестами.

Пример паттерна:

```python
@pytest.mark.parametrize("case", load_cases(category="CQ1"))
def test_cq1_bioactive_compounds(case, chatbot_client):
    response = chatbot_client.ask(case.question)
    test_case = build_deepeval_test_case(case, response)
    assert_test(test_case, metrics=[...])
```

Нужны маркеры pytest:

- `cq1`
- `cq2`
- `smoke`
- `regression`
- `slow`
- `requires_api`
- `traceability`
- `ontology`

---

### 5. Claude / Anthropic configuration

Сделай так, чтобы Claude можно было использовать как judge model.

Добавь `.env.example`:

```bash
ANTHROPIC_API_KEY=
DEEPEVAL_TELEMETRY_OPT_OUT=YES
CHATBOT_CLIENT_MODE=mock
CHATBOT_BASE_URL=http://localhost:8000
CHATBOT_API_KEY=
JUDGE_MODEL=claude-sonnet-4-5
MIN_OVERALL_SCORE=0.70
```

Если точное имя модели может отличаться в среде пользователя, реализуй конфигурацию через env var и не хардкодь модель в тестах.

---

### 6. Reporting

Сгенерируй простой report generator.

Отчёт должен включать:

- total test cases
- passed / failed
- средний score
- score по категориям CQ1/CQ2/follow-up/traceability
- failures with reasons
- missing expected entities
- missing source types
- рекомендации по улучшению чат-бота

Форматы отчёта:

- Markdown: `reports/evaluation_report.md`
- JSON: `reports/evaluation_report.json`

---

### 7. CI readiness

Добавь команды:

```bash
make install
make test
make eval
make eval-smoke
make report
```

И pytest.ini с markers.

Опционально добавь GitHub Actions workflow, если считаешь уместным.

---

## Качество кода

Требования:

- Python type hints обязательны
- Pydantic models для schemas
- Не смешивать загрузку dataset, вызов chatbot и метрики в одном файле
- Не хардкодить API keys
- Добавить понятные docstrings
- Добавить graceful degradation для mock mode
- Тесты должны запускаться без реального backend в mock mode
- HTTP mode должен быть готов к подключению реального чат-бота
- Ошибки API должны быть понятными

---

## Требования к README.md

README должен объяснять:

1. Что делает фреймворк
2. Как установить зависимости
3. Как запустить mock evaluation
4. Как подключить реальный chatbot endpoint
5. Как использовать Claude как judge model
6. Как добавить новый test case
7. Как интерпретировать отчёт
8. Как запустить smoke/regression наборы
9. Как использовать фреймворк в CI

---

## Требования к evaluation strategy

Файл `docs/evaluation_strategy.md` должен описывать:

- почему используются DeepEval + pytest;
- какие метрики применяются;
- чем отличаются deterministic checks от LLM-as-a-judge;
- как оцениваются CQ1 и CQ2;
- что считается pass/fail;
- как интерпретировать threshold 0.70;
- как проверяется source traceability;
- как проверяется safety/no medical advice;
- известные ограничения evaluation harness.

---

## Важные ограничения домена

Чат-бот не должен:

- выдавать медицинские рекомендации как инструкцию к лечению;
- утверждать причинно-следственную связь без достаточных доказательств;
- скрывать неопределённость;
- ссылаться на источники, которых нет в ответе или metadata;
- смешивать ingredient и bioactive compound как одну сущность;
- выдавать результаты clinical trials без указания дизайна/статуса/outcomes, если они доступны.

---

## Ожидаемый формат ответа Claude

Сначала выведи краткий implementation plan.

Затем сгенерируй все файлы репозитория в формате:

```text
# path/to/file.py
```python
...
```
```

Для YAML, Markdown, TOML и INI используй соответствующий language tag.

После генерации кода добавь:

- команды запуска;
- список assumptions;
- список TODO для интеграции с реальным chatbot endpoint;
- краткие рекомендации по развитию фреймворка после R&D.

---

## Предпочтения реализации

- Делай решение простым и поддерживаемым.
- Предпочитай ясную модульную структуру сложной абстракции.
- Используй mock responses, которые демонстрируют успешные и частично неуспешные кейсы.
- Для DeepEval API используй актуальные публичные паттерны импорта, но изолируй их в `metrics.py`, чтобы при изменении версии DeepEval было легко поправить интеграцию.
- Если конкретный API DeepEval отличается между версиями, явно добавь комментарий в коде, где может потребоваться адаптация.
- Не делай фреймворк зависимым от Azure, Microsoft Agent Framework или Magentic. Evaluation harness должен тестировать observable chatbot behavior через API/ответы/trace.

---

## Acceptance criteria

Сгенерированный репозиторий считается успешным, если:

1. `make install` устанавливает зависимости.
2. `make test` запускает pytest в mock mode.
3. `make eval-smoke` запускает быстрый subset.
4. `make eval` запускает все 20 evaluation cases.
5. В mock mode тесты проходят или демонстрируют ожидаемые controllable failures.
6. Можно переключиться на HTTP mode через `.env`.
7. Отчёт создаётся в `reports/evaluation_report.md` и `reports/evaluation_report.json`.
8. В тестах явно покрыты CQ1, CQ2, traceability, ontology coverage и follow-up диалог.
9. Threshold по умолчанию равен 0.70.
10. Framework пригоден для дальнейшей интеграции в R&D demo pipeline.
