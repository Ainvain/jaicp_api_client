# Модели интентов

### Intent

Интент из NLP Direct API.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `id` | `int \| None` | нет | идентификатор |
| `path` | `str` | да | путь |
| `description` | `str \| None` | нет | описание |
| `answer` | `str \| None` | нет | ответ бота |
| `custom_data` | `str \| None` | нет | произвольные данные |
| `enabled` | `bool \| None` | нет | включено |
| `phrases` | `list[PhraseMarkup] \| None` | нет | фразы |
| `patterns` | `list[str] \| None` | нет | паттерны |
| `slots` | `list[IntentSlot] \| None` | нет | слоты |
| `priority` | `int \| None` | нет | приоритет |
| `shared` | `bool \| None` | нет | общий |
| `classification_rules` | `IntentClassificationRules \| None` | нет | правила классификации |

### IntentCreate

Данные создания интента.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `path` | `str` | да | путь |
| `description` | `str \| None` | нет | описание |
| `answer` | `str \| None` | нет | ответ бота |
| `custom_data` | `str \| None` | нет | произвольные данные |
| `enabled` | `bool \| None` | нет | включено |
| `phrases` | `list[PhraseMarkup] \| None` | нет | фразы |
| `patterns` | `list[str] \| None` | нет | паттерны |
| `slots` | `list[IntentSlot] \| None` | нет | слоты |
| `priority` | `int \| None` | нет | приоритет |
| `classification_rules` | `IntentClassificationRules \| None` | нет | правила классификации |

### IntentUpdate

Изменения интента; отправляются только заданные поля.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `path` | `str \| None` | нет | путь |
| `description` | `str \| None` | нет | описание |
| `answer` | `str \| None` | нет | ответ бота |
| `custom_data` | `str \| None` | нет | произвольные данные |
| `enabled` | `bool \| None` | нет | включено |
| `phrases` | `list[PhraseMarkup] \| None` | нет | фразы |
| `patterns` | `list[str] \| None` | нет | паттерны |
| `slots` | `list[IntentSlot] \| None` | нет | слоты |
| `priority` | `int \| None` | нет | приоритет |
| `classification_rules` | `IntentClassificationRules \| None` | нет | правила классификации |

### IntentSummary

Краткая запись интента для списков и результатов поиска.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `id` | `int` | да | идентификатор |
| `path` | `str` | да | путь |
| `enabled` | `bool \| None` | нет | включено |
| `items_count` | `int \| None` | нет | количество элементов |
| `staged_phrases` | `list[int] \| None` | нет | промежуточные фразы |

### IntentResult

Интент в результате разбора.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `id` | `int` | да | идентификатор |
| `path` | `str` | да | путь |
| `answer` | `str \| None` | нет | ответ бота |
| `custom_data` | `str \| None` | нет | произвольные данные |
| `slots` | `list[KnownSlot] \| None` | нет | слоты |

### IntentSearchCriteria

Критерии поиска интентов.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `path` | `str \| None` | нет | путь |
| `description` | `str \| None` | нет | описание |
| `answer` | `str \| None` | нет | ответ бота |
| `phrases` | `str \| None` | нет | фразы |
| `slots` | `str \| None` | нет | слоты |

### IntentSlot

Слот интента.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `name` | `str \| None` | нет | имя |
| `entity` | `str \| None` | нет | сущность |
| `required` | `bool \| None` | нет | обязательный параметр |
| `prompts` | `list[str] \| None` | нет | подсказки |
| `array` | `bool \| None` | нет | признак массива |

### IntentClassificationRules

Правила классификации интента.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `refs` | `list[Any]` | нет | ссылки |

### IntentRecursiveUpdateResult

Результат каскадного обновления интента.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `updated_intent` | `Intent` | да | обновлённый интент |
| `affected_records` | `list[IntentSummary]` | нет | затронутые записи |
