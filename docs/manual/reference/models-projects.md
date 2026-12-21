# Основные модели проекта

### Project

Проект JAICP в ответе Project API.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `id` | `int` | да | идентификатор |
| `name` | `str` | да | имя |
| `short_name` | `str` | да | короткое имя |
| `bot_channels_type` | `str` | да | тип каналов бота |
| `last_modification_time` | `datetime` | да | время последнего изменения |
| `tag_labels` | `list[TagLabel]` | да | метки тегов |
| `language` | `str \| None` | нет | язык |
| `repository` | `GitRepositoryConnectionRead \| None` | нет | репозиторий |
| `default_branch` | `str` | да | ветка по умолчанию |
| `content_directory` | `str` | да | каталог содержимого |
| `operator_channel_id` | `str \| None` | нет | идентификатор канала оператора |
| `report_parameters` | `str \| None` | нет | параметры отчёта |
| `project_category` | `str \| None` | нет | категория проекта |
| `cleanup` | `Cleanup \| None` | нет | настройки очистки диалогов |
| `environment` | `str \| None` | нет | среда проекта |
| `template_name` | `str \| None` | нет | имя шаблона |
| `warnings` | `list[str] \| None` | нет | предупреждения |
| `telephony_params` | `TelephonyParams \| None` | нет | параметры телефонии |
| `project_settings_data` | `ProjectSettings \| None` | нет | данные настроек проекта |
| `bot_channels` | `list[ProjectChannelLink]` | да | каналы проекта |
| `jaicf` | `JaicfParams \| None` | нет | настройки JAICF |
| `product` | `str` | да | продукт |
| `resterisk_accept_incoming` | `bool \| None` | нет | принимать входящие ResteRisk |
| `session_count` | `int \| None` | нет | количество сессий |
| `description` | `str \| None` | нет | описание |

### ProjectCreate

Тело запроса на создание проекта.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `name` | `str` | да | имя |
| `default_branch` | `str \| None` | нет | ветка по умолчанию |
| `content_directory` | `str \| None` | нет | каталог содержимого |
| `template` | `ProjectTemplate \| None` | нет | шаблон проекта |
| `git_repository` | `GitRepositoryConnection \| None` | нет | Git-репозиторий |
| `git_integration` | `GitIntegration \| None` | нет | Git-интеграция |
| `project_settings` | `ProjectSettings \| None` | нет | настройки проекта. JSON-алиас: `projectSettingsData`. |
| `cleanup` | `Cleanup \| None` | нет | настройки очистки диалогов |
| `bot_channels_type` | `str \| None` | нет | тип каналов бота |
| `telephony_params` | `TelephonyParams \| None` | нет | параметры телефонии |
| `jaicf` | `JaicfParams \| None` | нет | настройки JAICF |

### ProjectUpdate

Тело запроса на изменение проекта.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `name` | `str` | да | имя |
| `description` | `str \| None` | нет | описание |
| `project_settings` | `ProjectSettings \| None` | нет | настройки проекта. JSON-алиас: `projectSettingsData`. |

### ProjectList

Ответ списка проектов с пагинацией.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `projects` | `list[Project]` | да | проекты |
| `paging` | `Pagination` | да | пагинация |

### ProjectSettings

Настройки NLU проекта.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `language` | `str \| None` | нет | язык |
| `spelling_correction` | `bool \| None` | нет | исправление опечаток |
| `classification_algorithm` | `str \| None` | нет | алгоритм классификации |
| `timezone` | `str \| None` | нет | часовой пояс |
| `extended_settings` | `ExtendedProjectSettings \| None` | нет | расширенные настройки |
| `shared` | `bool \| None` | нет | общий |
| `validation` | `SoftValidationSettings \| None` | нет | настройки валидации |
