# Модели разбора фраз и обучения

### InferenceMultipleRequest

Запрос POST /nlu/inference-multiple.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `phrases` | `list[InferencePhraseRequest]` | да | фразы |
| `n_best` | `int` | нет | число лучших вариантов (по умолчанию `1`) |
| `show_debug_info` | `bool` | нет | показывать отладочную информацию (по умолчанию `False`) |

### InferencePhraseRequest

Фраза для пакетного разбора.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `phrase` | `PhraseMarkup` | да | фраза |
| `known_slots` | `list[KnownSlot] \| None` | нет | известные слоты |

### InferenceRequest

Запрос POST /nlu/inference.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `phrase` | `PhraseMarkup` | да | фраза |
| `known_slots` | `list[KnownSlot] \| None` | нет | известные слоты |
| `n_best` | `int` | нет | число лучших вариантов (по умолчанию `1`) |
| `show_debug_info` | `bool` | нет | показывать отладочную информацию (по умолчанию `False`) |
| `client_id` | `str \| None` | нет | идентификатор клиента |

### InferenceResponse

Результат POST /nlu/inference.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `phrase` | `PhraseMarkup` | да | фраза |
| `variants` | `list[InferenceVariant]` | нет | варианты |
| `spelled_words` | `Any` | нет | исправленные слова |

### InferenceResult

Результат GET /nlu/inference.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `intent` | `IntentResult \| None` | нет | интент |
| `confidence` | `float \| None` | нет | уверенность классификатора |
| `weights` | `dict[str, float] \| None` | нет | веса интентов |
| `slots` | `list[KnownSlot] \| None` | нет | слоты |
| `debug` | `dict[str, Any] \| None` | нет | отладочный режим |
| `content` | `Any` | нет | содержимое ответа |
| `classification_rules` | `dict[str, Any] \| None` | нет | правила классификации |

### InferenceVariant

Вариант разбора фразы.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `intent` | `IntentResult \| None` | нет | интент |
| `confidence` | `float \| None` | нет | уверенность классификатора |
| `weights` | `dict[str, float] \| None` | нет | веса интентов |
| `slots` | `list[KnownSlot] \| None` | нет | слоты |
| `debug` | `dict[str, Any] \| None` | нет | отладочный режим |

### TrainingStatus

Статус обучения классификатора.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `training_status` | `str \| None` | нет | статус обучения |
| `last_error` | `str \| None` | нет | последняя ошибка |
| `last_change_in_intents` | `datetime \| None` | нет | последнее изменение интентов |
| `last_change_in_entities` | `datetime \| None` | нет | последнее изменение сущностей |
| `last_model_train_start` | `datetime \| None` | нет | начало последнего обучения |
| `last_model_train_time` | `int \| None` | нет | время последнего обучения |
| `cached_model_train_start` | `datetime \| None` | нет | начало кэшированного обучения |
| `cached_model_train_time` | `int \| None` | нет | время кэшированного обучения |
