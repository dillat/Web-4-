# Контракт API RecipeNER v0.9.8

**Авторы проекта:** [команда RecipeNER](AUTHORS.md).

Фактический контракт исследованной версии 0.9.8 + Pre-freeze Hotfix. Track B — NER. Источник: `api/main.py`, `api/schemas.py`, `api/config.py`, `api/model_registry.py`, `nlp/inference.py`, `nlp/relations.py` и интерфейс. Схема опубликована самим сервисом в `/openapi.json`. Документ описывает существующий код, не меняет его. Согласование всеми участниками и обоснование изменений первоначального контракта на занятии ещё необходимо подтвердить.

## 1. Общие условия

Base URL локального сервиса: `http://127.0.0.1:8000`. JSON UTF-8. POST принимает объект, лишние поля запроса запрещены. Символьные координаты `[start,end)` отсчитываются с нуля в Unicode code points Python (не UTF-8 байты и не UTF-16 code units); `text[start:end] == entity.text`. NER-метки: `INGREDIENT`, `QUANTITY`, `UNIT`, `ACTION`, `DURATION`. Исходные предсказания отсортированы и проверяются валидатором на совпадение текста и отсутствие пересечений. `score` — число [0,1] или null; в CRF/RuBERT это средняя вероятность выбранных BIO-меток в спане, не калиброванная вероятность корректности всего спана. Для правил и восстановленных сущностей может отсутствовать (null).

| Метод | Путь | Вход | Выход при успехе |
|---|---|---|---|
| GET | `/health` | — | `{"status":"ok"}` |
| GET | `/models` | — | `{"models":[...]}` |
| POST | `/extract` | `TextIn` | `Result` |
| POST | `/compare` | `CompareIn` | `CompareResult` |
| POST | `/normalize` | `NormalizeIn` | массив `NormalizedAmount` |
| GET | `/` | — | HTML интерфейса |
| GET | `/docs`, `/openapi.json` | — | Swagger / машинная схема |

Успешные вызовы возвращают HTTP 200. `/health` подтверждает доступность API, но не исправность моделей. `/models` — перечень `name`, `resources_present`, `loaded`, `experiment`, `label_version`; наличие ресурса не доказывает успешную загрузку или совместимость. `loaded` относится к кэшу текущего процесса.

## 2. POST /extract

`text: str` обязательно; `model` — необязательный идентификатор, по умолчанию `crf` (v1). Интерфейс явно отправляет `crf_enhanced` по умолчанию. Допустимые значения:

| model | Эксперимент | Версия меток |
|---|---|---|
| `stub` | null | null |
| `baseline` | EXP-001 | v1 |
| `crf` | EXP-002 | v1 |
| `rubert` | EXP-006 | v1 |
| `baseline_enhanced` | EXP-007E | v2 |
| `crf_enhanced` | EXP-008 | v2 |
| `rubert_enhanced` | EXP-009 | v2 |

Пример без артефактов (самостоятельно составленный):

```json
{"text":"Мука","model":"stub"}
```

Пример формы ответа (время условное, не измерение модели):

```json
{
  "entities": [],
  "enhanced_entities": [],
  "ingredients": [],
  "recipe_items": [],
  "steps": [],
  "metadata": {"model":"stub","processing_time_ms":0.2,"entity_count":0,"experiment":null,"label_version":null}
}
```

`Result`:

| Поле | Тип | Семантика |
|---|---|---|
| `entities` | Entity[] | Raw NER; основа строгой оценки и сравнения моделей |
| `enhanced_entities` | DisplayEntity[] | Сущности после общего прикладного слоя, отдельная оценка |
| `ingredients` | Ingredient[] | Исходные локальные связи ингредиент–количество–единица |
| `recipe_items` | RecipeItem[] | Прикладная структура, нормализация, альтернативы и список покупок |
| `steps` | Step[] | Действия и локально связанные длительности по исправленным сущностям |
| `metadata` | Metadata | Выбранная модель, время ядра, число Raw сущностей, идентификаторы эксперимента |

### Вложенные типы

`Entity`: `text: str`, `type: enum`, `start: int`, `end: int`, `score: float|null` (ключ присутствует). `DisplayEntity` добавляет `source: "model"|"postprocessing"`. Пример формы спана: для «200 г муки» количество `{"text":"200","type":"QUANTITY","start":0,"end":3,"score":null}`. Это иллюстрация координат, не заявление о реальном инференсе.

`Ingredient`: `name: str`, `amount: str|null`, `unit: str|null`, `normalized_amount: NormalizedAmount|null`. Отсутствие количества — null, не 0. `name` не обязан быть именительным падежом.

`NormalizedAmount`: `kind: "exact"|"range"|"qualitative"|"unknown"`, `value: float|null`, `min: float|null`, `max: float|null`, `approximate: bool` (по умолчанию false). Exact — value, range — min/max, прочие — null. Приблизительность — отдельный флаг. Внутренние числа представлены float на границе API; не обещается произвольная точность.

`RecipeChoice` расширяет Ingredient:

| Поле | Тип |
|---|---|
| `display_name` | str|null (грамматически нормализованное имя для UI) |
| `source` | model / postprocessing / manual |
| `evidence` | str (текстовое основание) |
| `unit_category` | str|null |
| `unit_source` | explicit / inferred / null |
| `quantity_source` | explicit / inferred / derived / null |
| `modifier` | str|null |
| `components` | MeasureComponent[] (по умолчанию []) |
| `package_size`, `package_total` | PackageSize|null |

`MeasureComponent`: `amount: str`, `unit: str`. `PackageSize` добавляет `normalized_amount: NormalizedAmount`. Компоненты могут представлять разные измерения (масса и число предметов); нельзя автоматически складывать их. `amount` может быть выведенным или составным значением, поэтому UI обозначает его «Количество (текст)», а не гарантированно буквальным исходным фрагментом. `display_name` — удобное представление, не символьный спан и не эталонная лемма.

`RecipeItem` расширяет RecipeChoice: `alternatives: str[]`, `alternative_items: RecipeChoice[]` (по умолчанию пустые). При наличии альтернатив первая активна по умолчанию, пользователь выбирает одну; не считать все обязательными одновременно. UI переключает название, количество и единицу вместе. Пересчёт списка покупок не изменяет Raw NER.

`Step`: `action: str`, `duration: str|null`. Связывание локальное, не гарантирует полный технологический порядок. `Metadata`: `model: ModelName`, `processing_time_ms: float`, `entity_count: int`, `experiment: str|null`, `label_version: str|null`. Время измеряется внутри `nlp.inference.analyze`: предсказание, валидация и исходное структурирование; не включает начальную загрузку registry, последующую прикладную обработку, HTTP или браузер. Число сущностей относится к Raw.

## 3. POST /compare

```json
{"text":"200 г муки","models":["baseline_enhanced","crf_enhanced","rubert_enhanced"]}
```

`text` обязателен. `models` — 2–6 уникальных идентификаторов реальных моделей из таблицы, без stub; по умолчанию `["baseline","crf","rubert"]`. Ответ: `results: dict[RealModel,Result]`, `agreement: Agreement[]`, `spans: SpanAgreement[]`.

`Agreement`: `models: RealModel[]`, `intersection: int`, `union: int`, `jaccard: float|null`. Каждая пара моделей сравнивается по множествам `(start,end,type)` исходных `entities`. При пустом объединении Jaccard = null. `SpanAgreement`: `text`, `type`, `start`, `end`, `models` (список обнаруживших данный спан моделей). Объединение может содержать перекрывающиеся спаны разных моделей. Это согласие моделей, не точность относительно Gold. При недоступности одной из запрошенных моделей весь запрос возвращает ошибку, частичный результат не предусмотрен.

## 4. POST /normalize

`amounts: list[str]`, обязательный ключ, максимум 200 строк, каждая не длиннее 200 символов. Пустой массив допустим. Ответ — массив `NormalizedAmount` в том же порядке. Пример (проверен синтетическим запросом):

```json
{"amounts":["две","около одного","1/2","25–30","по вкусу","до 5"]}
```

```json
[
  {"kind":"exact","value":2.0,"min":null,"max":null,"approximate":false},
  {"kind":"exact","value":1.0,"min":null,"max":null,"approximate":true},
  {"kind":"exact","value":0.5,"min":null,"max":null,"approximate":false},
  {"kind":"range","value":null,"min":25.0,"max":30.0,"approximate":false},
  {"kind":"qualitative","value":null,"min":null,"max":null,"approximate":false},
  {"kind":"unknown","value":null,"min":null,"max":null,"approximate":false}
]
```

Этот endpoint не переводит единицы, не определяет ингредиенты и не меняет порции самостоятельно. UI вычисляет коэффициент пересчёта и сохраняет качественные и неопределённые выражения; отношение частей не масштабируется как абсолютное количество.

## 5. Валидация и ошибки

| Условие | HTTP | `error` |
|---|---:|---|
| Пустая или пробельная строка в extract/compare | 400 | `empty_text` |
| Длина более 5000 Unicode символов | 400 | `text_too_long` (+ `limit:5000`) |
| Нет кириллицы А–Я/а–я/Ё/ё | 400 | `unsupported_language` |
| Некорректное тело, лишние поля, неизвестная модель, повтор моделей, неправильные размеры массива | 400 | `invalid_request` |
| Строка в normalize длиннее 200 символов | 400 | `invalid_request` |
| Ресурс отсутствует или не загружается | 503 | `model_unavailable` |
| Ошибка инференса или обработки | 500 | `inference_failed` |

```json
{"error":"text_too_long","message":"Текст длиннее 5000 знаков","limit":5000}
```

Порядок проверок: Pydantic до пользовательских проверок, затем пустота → длина → наличие кириллицы → вызов модели. Для compare после текста проверяется уникальность моделей. Ошибки маршрутизации и прочие стандартные ошибки FastAPI/Starlette могут иметь иной формат (`detail`). Rate limit, авторизация и ограничение общего размера HTTP тела отдельно не реализованы. В клиентском интерфейсе загрузка файла ограничена 25000 байт и 5000 символов после чтения.

## 6. Заглушка, передача и изменения контракта

`stub` в `api/model_registry.py` возвращает пустой список Raw-сущностей; вызывается тем же `/extract`, проходит ту же валидацию и формирование ответа. Прикладной слой остаётся активным, поэтому некоторые явные меры могут быть распознаны даже с stub. `/compare` исключает stub. Замена на реальные модели происходит выбором `model`; отдельного изменения маршрута не требуется. Историческая функция `nlp.inference.predict(text)` возвращает базовую структуру Raw для CRF v1; полный актуальный контракт формируется через `api.main.run_model(text,name)` и HTTP response_model, поэтому не следует считать `predict` полным эквивалентом JSON ответа.

В комплект передачи входят `requirements.txt`, инструкции установки/локальных ресурсов в README, `data/README.md`, Model Card, метрики времени (FINAL-TEST-001), тесты ошибок и схем. Первоначальная минимальная форма `{text} -> {ingredients, steps}` сохранена на уровне полей, дополнена координатами, идентификатором модели, нормализацией, альтернативами и отдельным слоем Raw/Enhanced. Исторический проектный черновик сохранён в `docs/history/RECIPE_API_DRAFT_v01.md`; статус командного согласования этих изменений следует зафиксировать фактически, не задним числом. Изменение после установленных преподавателем сроков требует обоснования. Сейчас код и протокол не меняются.
