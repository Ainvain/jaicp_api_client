# Модели сущностей и словаря

### NamedEntity

Сущность (словарь или аннотация) NLP Direct API.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `id` | `int \| None` | нет | идентификатор |
| `name` | `str` | да | имя |
| `type` | `str` | да | тип |
| `enabled` | `bool \| None` | нет | включено |
| `priority` | `int \| None` | нет | приоритет |
| `no_spelling` | `bool \| None` | нет | без проверки орфографии |
| `no_morph` | `bool \| None` | нет | без морфологии |
| `phonetic_search` | `bool \| None` | нет | фонетический поиск |
| `fuzzy_search` | `bool \| None` | нет | нечёткий поиск |
| `client` | `bool \| None` | нет | клиент |
| `hidden` | `bool \| None` | нет | скрытый |
| `shared` | `bool \| None` | нет | общий |
| `items_count` | `int \| None` | нет | количество элементов |

### NamedEntityCreate

Данные создания сущности.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `name` | `str` | да | имя |
| `type` | `str` | да | тип |
| `enabled` | `bool \| None` | нет | включено |
| `priority` | `int \| None` | нет | приоритет |
| `no_spelling` | `bool \| None` | нет | без проверки орфографии |
| `no_morph` | `bool \| None` | нет | без морфологии |
| `phonetic_search` | `bool \| None` | нет | фонетический поиск |
| `fuzzy_search` | `bool \| None` | нет | нечёткий поиск |
| `client` | `bool \| None` | нет | клиент |

### NamedEntityUpdate

Изменения сущности; отправляются только заданные поля.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `name` | `str \| None` | нет | имя |
| `type` | `str \| None` | нет | тип |
| `enabled` | `bool \| None` | нет | включено |
| `priority` | `int \| None` | нет | приоритет |
| `no_spelling` | `bool \| None` | нет | без проверки орфографии |
| `no_morph` | `bool \| None` | нет | без морфологии |
| `phonetic_search` | `bool \| None` | нет | фонетический поиск |
| `fuzzy_search` | `bool \| None` | нет | нечёткий поиск |
| `client` | `bool \| None` | нет | клиент |

### NamedEntityWithRecords

Сущность вместе с записями словаря.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `entity` | `NamedEntity` | да | сущность |
| `records` | `list[EntityRecord]` | нет | записи |

### EntityRecord

Запись словаря сущности из ответа платформы.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `id` | `int \| None` | нет | идентификатор |
| `type` | `str` | да | тип |
| `rule` | `list[str]` | да | правило |
| `value` | `Any` | да | значение |
| `client_id` | `str \| None` | нет | идентификатор клиента |

### EntityRecordInput

Поля записи словаря для создания и изменения.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `type` | `str` | да | тип |
| `rule` | `list[str]` | да | правило |
| `value` | `Any` | да | значение |

### EntityRecordsPage

Страница записей словаря.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `paging` | `Pagination` | да | пагинация |
| `records` | `list[EntityRecord]` | да | записи |

### NluSystemEntity

Системная сущность проекта в экспорте NLU-данных.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `name` | `str` | да | имя |
| `version` | `str \| None` | нет | версия |
| `enabled` | `bool \| None` | нет | включено |

### SpellerEntry

Запись словаря исправления опечаток.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `word` | `str` | да | слово |
| `frequency` | `int` | да | частота |
