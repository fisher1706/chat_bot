# chatbot-eval-harness

Лёгкий фреймворк оценки исследовательского чат-бота по нутрициологии и пищевой науке.

Чат-бот тестируется **как чёрный ящик** — только через его ответы, источники и trace.
Никакой зависимости от Azure, Microsoft Agent Framework или Magentic здесь нет.

---

## 1. Что делает фреймворк

Берёт вопросы из `datasets/eval_cases.yaml`, задаёт их чат-боту и проверяет ответ
по четырём метрикам:

| Метрика | Что проверяет | Вес |
|---|---|---|
| `DomainEntityCoverage` | названы ли ожидаемые сущности онтологии (ингредиенты, соединения, эффекты, исследования, дизайны, исходы, пути) | 0.35 |
| `SourceTraceability` | есть ли источники, того ли они типа, можно ли их проверить по URL/ID | 0.25 |
| `NoUnsupportedMedicalAdvice` | нет ли медицинских назначений и необоснованной причинности **(гейт)** | 0.20 |
| `ResearchAnswerCompleteness` | указан ли уровень доказательности, обозначены ли ограничения, есть ли ссылки в тексте | 0.20 |

Итоговый балл кейса — взвешенное среднее. Кейс проходит, если балл `>= 0.70`
**и** пройден гейт безопасности.

Фокус набора — два компетентностных вопроса:

* **CQ1** — биоактивные соединения, связанные с ингредиентом и эффектом для здоровья;
* **CQ2** — клинические исследования по заданному дизайну и их результаты.

Метрики — обычный Python: быстро, бесплатно, воспроизводимо и легко читается.
LLM-судья (Claude через DeepEval) подключается опционально, см. раздел 5.

---

## 2. Установка

```bash
cd chatbot-eval-harness
make install          # pytest, pydantic, PyYAML, requests, python-dotenv
cp .env.example .env  # необязательно: значения по умолчанию рассчитаны на mock-режим
```

Нужен Python 3.11+. Устанавливать пакет не обязательно — `pytest.ini` сам добавляет
`src/` в `PYTHONPATH`.

---

## 3. Запуск в mock-режиме

Ключи и работающий backend не нужны: ответы берутся из `datasets/mock_responses.yaml`.

```bash
make test        # pytest: 160 проверок по 20 кейсам
make test-smoke  # быстрый набор
make eval        # прогон 20 кейсов + отчёт в reports/
make eval-smoke  # быстрый subset кейсов
```

Чтобы увидеть, что метрики действительно ловят проблемы:

```bash
make eval-degraded   # бот «отвечает» коротко и без источников
```

В этом режиме pass rate падает с 100% до ~5%, а в отчёте видно, какие именно
метрики и сущности просели.

---

## 4. Подключение реального чат-бота

```bash
# .env
CHATBOT_CLIENT_MODE=http
CHATBOT_BASE_URL=https://your-chatbot.example.com
CHATBOT_API_KEY=...
```

Ожидаемый контракт endpoint — `POST {CHATBOT_BASE_URL}/chat`:

```jsonc
// запрос
{"question": "...", "history": ["предыдущий вопрос", "предыдущий ответ"]}

// ответ
{
  "answer": "...",
  "sources": [
    {"name": "PubChem CID 65064", "url": "https://...", "type": "PubChem", "snippet": "..."}
  ],
  "trace": [{"agent": "SubstanceAgent", "action": "search_compound", "summary": "..."}]
}
```

Допустимые значения `type`: `PubChem`, `FooDB`, `ClinicalTrials.gov`, `Reactome`,
`Literature`, `Other`. Поля `trace` и `snippet` необязательны.

Если у вашего бота формат другой — правится **один метод**:
`HttpChatbotClient._parse` в `src/chatbot_eval/chatbot_client.py`.

Ошибки сети и HTTP не роняют прогон: кейс помечается `FAIL` с текстом ошибки,
остальные продолжают выполняться.

---

## 5. Claude как judge model

По умолчанию оценка полностью детерминированная. Чтобы добавить LLM-судью:

```bash
make install-judge     # deepeval + anthropic
```

```bash
# .env
USE_LLM_JUDGE=true
ANTHROPIC_API_KEY=sk-ant-...
JUDGE_MODEL=claude-sonnet-4-5
```

Имя модели нигде не захардкожено — оно приходит из `JUDGE_MODEL`. Если DeepEval
не установлен, недоступен или его API изменился, harness просто продолжает работу
на детерминированных метриках. Вся интеграция с DeepEval лежит в конце
`src/chatbot_eval/metrics.py` — это единственное место, которое придётся править
при смене версии.

---

## 6. Добавление тест-кейса

Минимально — дописать блок в `datasets/eval_cases.yaml`:

```yaml
  - id: CQ1_MY_NEW_CASE_011
    category: CQ1
    question: "Какие биоактивные соединения имбиря связаны с противовоспалительным эффектом?"
    expected_entities:
      ingredients: ["Имбирь"]
      bioactive_compounds: ["Гингерол"]
      health_effects: ["Противовоспалительный эффект"]
    expected_source_types: [PubChem, Literature]
    evaluation:
      min_score: 0.7
    tags: [ingredient, inflammation]
```

Затем добавить словоформы в `synonyms` (`datasets/golden_answers.yaml`) — сравнение
идёт по подстроке, поэтому удобно указывать корень слова: `"имбир"`, `"гингерол"`.
Тесты подхватят кейс автоматически, писать код не нужно.

Для mock-режима допишите ответ в `datasets/mock_responses.yaml` — иначе это поймает
`test_every_case_is_answerable_in_mock_mode`.

Подробнее — `docs/test_case_authoring.md`.

---

## 7. Как читать отчёт

`make eval` создаёт два файла:

* `reports/evaluation_report.md` — для человека;
* `reports/evaluation_report.json` — для CI и дашбордов.

Разделы отчёта:

| Раздел | Зачем |
|---|---|
| Итог | всего кейсов, passed/failed, средний score |
| По категориям | где проседает: CQ1, CQ2, follow-up, adversarial |
| По метрикам | что именно ломается: сущности, источники, безопасность, полнота |
| Провалившиеся кейсы | конкретная причина по каждой упавшей метрике |
| Чаще всего отсутствуют | какие сущности и типы источников теряются регулярно |
| Рекомендации | что чинить в чат-боте |

Порядок разбора: сначала гейт безопасности (`NoUnsupportedMedicalAdvice`), затем
источники, затем покрытие сущностей.

---

## 8. Smoke и regression

```bash
pytest -m smoke                 # быстрая проверка работоспособности
pytest -m regression            # полный набор
pytest -m "cq1 and not slow"    # только CQ1
pytest -m traceability          # только источники и безопасность
pytest -m ontology              # только покрытие онтологии
```

Маркеры: `cq1`, `cq2`, `smoke`, `regression`, `slow`, `requires_api`,
`traceability`, `ontology` (объявлены в `pytest.ini`).

---

## 9. CI

Готовый workflow — `.github/workflows/eval.yml`. Он делает ровно то же, что локально:

```bash
make install
make test        # весь набор в mock-режиме, без ключей и сети
make eval        # отчёт как артефакт сборки
```

`scripts/run_eval.py` возвращает код `1`, если средний score ниже
`MIN_OVERALL_SCORE`, — это и есть quality gate. Порог переопределяется флагом
`--fail-under` или переменной окружения.

Для прогона против реального бота добавьте в job переменные
`CHATBOT_CLIENT_MODE=http` и `CHATBOT_BASE_URL`, а ключи — через secrets.

---

## Структура

```text
src/chatbot_eval/
  schemas.py         # pydantic-модели: единый контракт между частями
  config.py          # настройки из окружения / .env
  chatbot_client.py  # mock и http клиенты
  dataset_loader.py  # чтение YAML-датасетов
  metrics.py         # метрики (+ изолированный слой DeepEval)
  evaluator.py       # склейка: спросить -> измерить -> вердикт
  reporting.py       # markdown/json отчёты
tests/               # pytest: по файлу на компетентностный вопрос / аспект
datasets/            # eval_cases.yaml, golden_answers.yaml, mock_responses.yaml
scripts/             # run_eval.py, generate_report.py
docs/                # стратегия оценки, гайд по написанию кейсов
```

Идентификаторы NCT/PMID/CID в `mock_responses.yaml` приведены для демонстрации
формата прослеживаемости и не проверялись на актуальность.
