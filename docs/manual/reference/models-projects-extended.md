# Расширенные настройки проекта

### ExtendedProjectSettings

Расширенные настройки проекта.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `classification_algorithm_version` | `int \| float \| str \| None` | нет | версия алгоритма классификации |
| `patterns_enabled` | `bool \| None` | нет | паттерны включены |
| `tokenizer_engine` | `str \| None` | нет | движок токенизации |
| `sts_settings` | `StsSettings \| None` | нет | настройки STS |
| `cnn_settings` | `CnnSettings \| None` | нет | настройки свёрточной сети |
| `classic_ml_settings` | `ClassicMLSettings \| None` | нет | настройки классического ML. JSON-алиас: `classicMLSettings`. |
| `logreg_settings` | `LogregSettings \| None` | нет | настройки логистической регрессии |
| `dictionary_autogeneration` | `bool \| None` | нет | автогенерация словаря |
| `lucene_analyzer` | `str \| None` | нет | анализатор Lucene |
| `share_intents` | `bool \| None` | нет | общие интенты |
| `share_entities` | `bool \| None` | нет | общие сущности |
| `disable_hieroglyphics_tokenization` | `bool \| None` | нет | отключить токенизацию иероглифов |
| `allowed_patterns` | `list[str] \| None` | нет | разрешённые паттерны |
| `use_shared` | `bool \| None` | нет | использовать общие |
| `zfl_patterns_enabled` | `bool \| None` | нет | паттерны ZFL включены |
| `zfl_extractor_time_limit` | `int \| None` | нет | лимит времени извлечения ZFL |
| `model_id` | `str \| None` | нет | идентификатор модели |
| `model_id_for_external_usage` | `str \| None` | нет | идентификатор модели для внешнего использования |
| `mlp` | `MlpSettings \| None` | нет | провайдер MLP |
| `external_nlu_settings` | `ExternalNluSettings \| None` | нет | настройки внешнего NLU |

### ExternalNluClassificationProperties

Параметры классификации внешнего NLU.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `model_id` | `str \| None` | нет | идентификатор модели |
| `classifier_name` | `str \| None` | нет | имя классификатора |
| `properties` | `dict[str, str] \| None` | нет | свойства |

### ExternalNluSettings

Настройки внешнего NLU.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `nlu_provider_settings` | `NluProviderSettings \| None` | нет | настройки NLU-провайдера |
| `language` | `str \| None` | нет | язык |
| `nlu_action_additional_properties` | `NluActionAdditionalProperties \| None` | нет | дополнительные свойства NLU |

### NluActionAdditionalProperties

Дополнительные параметры действий внешнего NLU.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `markup` | `dict[str, str] \| None` | нет | разметка |
| `ner` | `dict[str, str] \| None` | нет | настройки NER |
| `classification` | `ExternalNluClassificationProperties \| None` | нет | настройки классификации |

### NluActionDescription

Описание действия внешнего NLU.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `nlu_type` | `str \| None` | нет | тип NLU |
| `url` | `str \| None` | нет | URL |

### NluProviderSettings

Провайдеры внешнего NLU по действиям.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `markup` | `NluActionDescription \| None` | нет | разметка |
| `ner` | `NluActionDescription \| None` | нет | настройки NER |
| `classification` | `NluActionDescription \| None` | нет | настройки классификации |

### MlpSettings

Настройки внешнего MLP-провайдера NLU.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `rest_url` | `str \| None` | нет | REST URL |
| `mlp_access_key` | `Secret \| None` | нет | ключ доступа MLP |
| `no_training` | `bool \| None` | нет | без обучения |
| `training_model` | `MlpModelRef \| None` | нет | обучаемая модель |
| `derived_model` | `MlpModelRef \| None` | нет | производная модель |
| `ner_models` | `list[MlpModelRef] \| None` | нет | модели NER |
| `markup` | `MlpModelRef \| None` | нет | разметка |

Поля типа `Secret` маскируются в `repr`/`str`; `model_dump()` и `model_dump_json()` раскрывают значения.

### SoftValidationSettings

Пороги мягкой валидации фраз и ответов.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `phrase_validation_enabled` | `bool \| None` | нет | включена ли проверка фраз |
| `answer_validation_enabled` | `bool \| None` | нет | включена ли проверка ответов |
| `phrase_validation_threshold` | `float \| None` | нет | порог проверки фраз |
| `answer_validation_threshold` | `float \| None` | нет | порог проверки ответов |
