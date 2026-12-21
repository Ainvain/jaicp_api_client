# Фильтры отчётов

### CheckboxFilter

Фильтр флажков `CHECKBOX`.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `key` | `str` | да | ключ |
| `type` | `Literal['CHECKBOX']` | нет | тип (по умолчанию `CHECKBOX`) |
| `options` | `list[str]` | да | варианты |
| `comparison_type` | `str \| None` | нет | тип сравнения |

### CompositeFilter

Составной фильтр `COMPOSITE_FILTER`.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `key` | `str` | да | ключ |
| `type` | `Literal['COMPOSITE_FILTER']` | нет | тип (по умолчанию `COMPOSITE_FILTER`) |
| `options` | `list[CompositeOption]` | да | варианты |

### CustomFieldsInResponseFilter

Фильтр пользовательских полей ответа `CUSTOM_FIELDS_IN_RESPONSE`.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `key` | `str` | нет | ключ (по умолчанию `CUSTOM_FIELDS_IN_RESPONSE`) |
| `type` | `Literal['CUSTOM_FIELDS_IN_RESPONSE']` | нет | тип (по умолчанию `CUSTOM_FIELDS_IN_RESPONSE`) |
| `response_data_json_paths` | `list[str]` | нет | пути JSON в ответе |

### DateTimeRangeFilter

Фильтр диапазона дат `DATE_TIME_RANGE`.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `key` | `str` | да | ключ |
| `type` | `Literal['DATE_TIME_RANGE']` | нет | тип (по умолчанию `DATE_TIME_RANGE`) |
| `from_` | `datetime \| None` | нет | начало периода. JSON-алиас: `from`. |
| `to` | `datetime \| None` | нет | конец периода |

### NumericRangeFilter

Фильтр числового диапазона `NUMERIC_RANGE`.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `key` | `str` | да | ключ |
| `type` | `Literal['NUMERIC_RANGE']` | нет | тип (по умолчанию `NUMERIC_RANGE`) |
| `from_` | `float \| None` | нет | начало диапазона. JSON-алиас: `from`. |
| `to` | `float \| None` | нет | конец диапазона |

### RadioFilter

Фильтр одного значения `RADIO`.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `key` | `str` | да | ключ |
| `type` | `Literal['RADIO']` | нет | тип (по умолчанию `RADIO`) |
| `option` | `str` | да | вариант |

### TextFilter

Текстовый фильтр `TEXT`.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `key` | `str` | да | ключ |
| `type` | `Literal['TEXT']` | нет | тип (по умолчанию `TEXT`) |
| `values` | `list[str]` | да | значения |
| `comparison_type` | `str` | нет | тип сравнения (по умолчанию `NOT_IMPORTANT`) |
| `is_case_sensitive` | `bool` | нет | учитывать регистр (по умолчанию `False`) |

### TreeFilter

Древовидный фильтр `TREE`.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `key` | `str` | да | ключ |
| `type` | `Literal['TREE']` | нет | тип (по умолчанию `TREE`) |
| `options` | `list[str]` | да | варианты |
| `comparison_type` | `str \| None` | нет | тип сравнения |
