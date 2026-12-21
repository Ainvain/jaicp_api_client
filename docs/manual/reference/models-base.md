# Базовые модели и разбор ответов

### ApiModel

Базовая модель запросов и ответов JAICP. Поля в Python пишутся в
`snake_case`, в JSON — в `camelCase`; лишние поля сохраняются в
`model_extra`, чтобы новые поля платформы не ломали разбор. Чувствительные
поля моделей скрыты в `repr`/`str`, но `model_dump()` и `model_dump_json()`
раскрывают все значения — не логируйте дампы.

### parse_into

`parse_into(model_cls, data) -> ModelT` — разобрать JSON-объект в модель
`ApiModel`; при несоответствии поднимает `ModelDecodeError` без раскрытия
значений.

### parse_list_into

`parse_list_into(item_cls, data) -> list[ModelT]` — разобрать JSON-массив в
список моделей.

### parse_string_list

`parse_string_list(data) -> list[str]` — проверить, что JSON — массив строк,
и вернуть его.

### Pagination

Параметры страницы в ответе списка.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `page_num` | `int` | да | номер страницы, начиная с 0 |
| `page_size` | `int` | да | размер страницы |
| `total_count` | `int` | да | всего элементов |
