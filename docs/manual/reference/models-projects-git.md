# Git, шаблоны и параметры проекта

### GitIntegration

Git-интеграция через OAuth-приложение.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `name` | `str \| None` | нет | имя |
| `repository_name` | `str \| None` | нет | имя репозитория |
| `workspace_id` | `str \| None` | нет | идентификатор рабочего пространства |
| `project_id` | `str \| None` | нет | идентификатор проекта |
| `repository_url` | `str \| None` | нет | URL репозитория |
| `repository_is_private` | `bool \| None` | нет | репозиторий приватный |

### GitRepositoryConnection

Подключение Git-репозитория в запросе (логин и токен).

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `url` | `str \| None` | нет | URL |
| `login` | `str \| None` | нет | логин |
| `password` | `Secret \| str \| None` | нет | пароль |
| `auth_type` | `str \| None` | нет | тип авторизации |
| `just_ai_key` | `Secret \| None` | нет | ключ Just AI |

Поля типа `Secret` маскируются в `repr`/`str`; `model_dump()` и `model_dump_json()` раскрывают значения.

### GitRepositoryConnectionRead

Подключение Git-репозитория в ответе проекта.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `url` | `str \| None` | нет | URL |
| `login` | `str \| None` | нет | логин |
| `auth_type` | `str \| None` | нет | тип авторизации |
| `just_ai_key` | `Secret \| None` | нет | ключ Just AI |

Поля типа `Secret` маскируются в `repr`/`str`; `model_dump()` и `model_dump_json()` раскрывают значения.

### ProjectTemplate

Шаблон создаваемого проекта.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `name` | `str \| None` | нет | имя |

### JaicfParams

Параметры проекта-бота на JAICF.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `is_jaicf_project` | `bool \| None` | нет | проект на JAICF |
| `web_hook_url` | `str \| None` | нет | URL вебхука |
| `external_bot_token` | `Secret \| None` | нет | внешний токен бота |

Поля типа `Secret` маскируются в `repr`/`str`; `model_dump()` и `model_dump_json()` раскрывают значения.

### Cleanup

Настройки очистки диалогов.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `dialogs` | `bool \| None` | нет | диалоги |
| `older_then_days` | `int \| None` | нет | удалять диалоги старше, дней |

### TagLabel

Метка проекта.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `id` | `int` | да | идентификатор |
| `tag_name` | `str` | да | имя тега |

### ProjectChannelLink

Ссылка на канал в карточке проекта.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `id` | `int` | да | идентификатор |
| `channel_type` | `str \| None` | нет | тип канала |
| `botserver_bot_id` | `str \| None` | нет | идентификатор бота на ботсервере |

### TelephonyParams

Настройки телефонии проекта.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `calls_bot_channels_type` | `str \| None` | нет | тип голосового канала |
| `voice_unique_name` | `str \| None` | нет | уникальное имя голоса |

### MlpModelRef

Ссылка на модель MLP.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `account` | `str \| None` | нет | аккаунт |
| `model` | `str \| None` | нет | модель |
| `config` | `dict[str, Any] \| None` | нет | конфигурация |

### LogregSettings

Настройки логистической регрессии.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `c` | `int \| None` | нет | параметр регуляризации C. JSON-алиас: `C`. |

### ClassicMLSettings

Настройки классического ML-классификатора.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `c` | `int \| None` | нет | параметр регуляризации C. JSON-алиас: `C`. |
| `lang` | `str \| None` | нет | язык |

### CnnSettings

Настройки глубокой нейросетевой классификации.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `lang` | `str \| None` | нет | язык |
| `kernel_sizes` | `list[int] \| None` | нет | размеры ядер |

### StsSettings

Пороги STS-классификатора.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `exact_match` | `float \| None` | нет | порог точного совпадения |
| `pattern_match` | `float \| None` | нет | порог совпадения паттернов |
