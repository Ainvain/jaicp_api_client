# Модели разметки и анализа

### AnalyzeRequest

Запрос POST /nlu/analyze.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `data` | `InferenceRequest` | да | данные |
| `show_all` | `bool` | нет | показывать все (по умолчанию `False`) |
| `timeout` | `int \| None` | нет | таймаут |

### AnalyzeResponse

Результат POST /nlu/analyze.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `markup` | `InitialMarkup` | да | разметка |
| `entities_lookup` | `PhraseMarkup` | да | результат поиска сущностей |
| `inference` | `InferenceResponse` | да | результат разбора фразы |

### EntityMarkup

Найденная в фразе сущность.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `entity` | `str \| None` | нет | сущность |
| `slot` | `str \| None` | нет | слот |
| `start_pos` | `int \| None` | нет | позиция начала |
| `end_pos` | `int \| None` | нет | позиция окончания |
| `text` | `str \| None` | нет | текст |
| `value` | `Any` | нет | значение |
| `default` | `Any` | нет | значение по умолчанию |
| `system` | `bool \| None` | нет | системный |
| `entity_id` | `int \| None` | нет | идентификатор сущности |

### InitialMarkup

Начальная разметка текста.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `source` | `str` | да | исходный текст |
| `corrected_text` | `str` | да | исправленный текст |
| `words` | `list[WordMarkup]` | да | слова |

### KnownSlot

Известное значение слота в запросе разбора.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `name` | `str` | да | имя |
| `value` | `Any` | нет | значение |
| `array` | `bool` | нет | признак массива (по умолчанию `False`) |

### PhraseMarkup

Разметка фразы: текст, сущности и разметка слов.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `text` | `str \| None` | нет | текст |
| `entities` | `list[EntityMarkup] \| None` | нет | сущности |
| `staged_phrase_idx` | `int \| None` | нет | индекс промежуточной фразы |
| `phrase_markup` | `list[WordMarkup] \| None` | нет | разметка фразы |

### WordAnnotations

Морфологические признаки слова в разметке.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `lemma` | `str \| None` | нет | лемма |
| `pos` | `str \| None` | нет | часть речи |

### WordMarkup

Разметка одного слова.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `annotations` | `WordAnnotations \| None` | нет | аннотации слов |
| `start_pos` | `int \| None` | нет | позиция начала |
| `end_pos` | `int \| None` | нет | позиция окончания |
| `pattern` | `bool \| None` | нет | паттерн |
| `punctuation` | `bool \| None` | нет | пунктуация |
| `source` | `str \| None` | нет | источник |
| `word` | `str \| None` | нет | слово |
