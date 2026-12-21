# Опции и настройки фильтров

### ComparisonOption

Вариант сравнения в настройках фильтра.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `type` | `str` | да | тип |
| `label` | `str \| None` | нет | метка |
| `is_default` | `bool` | нет | по умолчанию (по умолчанию `False`) |

### CompositeOption

Опция составного фильтра `COMPOSITE_FILTER`.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `key` | `str` | да | ключ |
| `comparison_option` | `str` | да | вариант сравнения |
| `value` | `str \| None` | нет | значение |
| `case_sensitive` | `bool` | нет | учитывать регистр (по умолчанию `False`) |

### FilterInfo

Описание фильтра из `GET /api/v1/reporter/filters`.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `key` | `str` | да | ключ |
| `type` | `str` | да | тип |
| `label` | `str` | да | метка |
| `is_default` | `bool` | нет | по умолчанию (по умолчанию `False`) |
| `is_required` | `bool` | нет | обязательное поле (по умолчанию `False`) |
| `settings` | `FilterSettings \| None` | нет | настройки |

### FilterOption

Опция значения фильтра Reporter API.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `value` | `str` | да | значение |
| `label` | `str` | да | метка |
| `is_selected` | `bool` | нет | выбрано (по умолчанию `False`) |
| `frequency` | `int \| None` | нет | частота |
| `parent_value` | `str \| None` | нет | родительское значение |
| `child_values` | `list[str] \| None` | нет | дочерние значения |

### FilterSettings

Настройки фильтра из справочника Reporter API.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `key` | `str \| None` | нет | ключ |
| `type` | `str \| None` | нет | тип |
| `filter_dependent` | `bool \| None` | нет | зависит от других фильтров |
| `with_filter_input` | `bool \| None` | нет | показывать поле фильтра |
| `placeholder` | `str \| None` | нет | заглушка |
| `help_message` | `str \| None` | нет | сообщение справки |
| `help_link` | `str \| None` | нет | ссылка на справку |
| `default_value` | `dict[str, Any] \| None` | нет | значение по умолчанию |
| `static_options` | `list[FilterOption]` | нет | статичные варианты |
| `comparison_options` | `list[ComparisonOption]` | нет | варианты сравнения |

### IntervalFilterOptions

Границы интервального фильтра.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `min_value` | `float` | да | минимальное значение |
| `max_value` | `float` | да | максимальное значение |
