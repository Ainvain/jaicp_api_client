# Модели канала

Поля типа `Secret` на этой странице маскируются в `repr`/`str`;
`model_dump()` и `model_dump_json()` раскрывают значения.

### Channel

Канал JAICP в ответе Channel API.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `id` | `int` | да | идентификатор |
| `bot_id` | `str` | да | идентификатор бота |
| `channel_name` | `str` | да | имя канала |
| `channel_type` | `str` | да | тип канала |
| `is_auto_deploy` | `bool` | да | автопубликация |
| `access_token` | `Secret \| None` | нет | токен доступа канала |
| `operator_channel_id` | `str \| None` | нет | идентификатор канала оператора |
| `is_removed` | `bool` | да | удалён |
| `is_auto_created` | `bool` | да | создан автоматически |
| `is_blocked` | `bool` | да | заблокирован |
| `creation_time` | `datetime` | да | время создания |
| `modification_time` | `datetime` | да | время изменения |
| `created_by` | `int` | да | кем создано |
| `repository_reference` | `RepositoryReference \| None` | нет | привязка канала к репозиторию |
| `telephony_params` | `BotChannelTelephonyParams \| None` | нет | параметры телефонии |
| `chat_widget_script_url` | `str \| None` | нет | URL скрипта чат-виджета |
| `chat_widget_params` | `ChatWidgetParams \| None` | нет | параметры чат-виджета |
| `webhook_url` | `str \| None` | нет | URL вебхука |
| `verify_token` | `Secret \| None` | нет | токен проверки |
| `application_token` | `Secret \| None` | нет | токен приложения |
| `custom_data` | `BotChannelCustomData \| str \| None` | нет | произвольные данные |
| `jaicf_channel_id` | `str \| None` | нет | идентификатор канала JAICF |
| `is_check_status` | `bool \| None` | нет | проверять статус |
| `mass_messaging_restricted` | `bool \| None` | нет | массовые рассылки ограничены |

### ChannelCreate

Тело запроса на создание канала.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `channel_type` | `str` | да | тип канала |
| `access_token` | `Secret \| str \| None` | нет | токен доступа канала |
| `channel_name` | `str \| None` | нет | имя канала |
| `repository_reference` | `RepositoryReference \| None` | нет | привязка канала к репозиторию |
| `is_auto_deploy` | `bool \| None` | нет | автопубликация |
| `operator_channel_id` | `str \| None` | нет | идентификатор канала оператора |
| `chat_widget_params` | `ChatWidgetParams \| None` | нет | параметры чат-виджета |
| `telephony_params` | `BotChannelTelephonyParams \| None` | нет | параметры телефонии |
| `custom_data` | `BotChannelCustomData \| None` | нет | произвольные данные |
| `jaicf_channel_id` | `str \| None` | нет | идентификатор канала JAICF |

### ChannelUpdate

Тело запроса на изменение канала.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `channel_name` | `str \| None` | нет | имя канала |
| `access_token` | `Secret \| str \| None` | нет | токен доступа канала |
| `repository_reference` | `RepositoryReference \| None` | нет | привязка канала к репозиторию |
| `is_auto_deploy` | `bool \| None` | нет | автопубликация |
| `operator_channel_id` | `str \| None` | нет | идентификатор канала оператора |
| `chat_widget_params` | `ChatWidgetParams \| None` | нет | параметры чат-виджета |
| `telephony_params` | `BotChannelTelephonyParams \| None` | нет | параметры телефонии |
| `custom_data` | `BotChannelCustomData \| None` | нет | произвольные данные |
| `is_block` | `bool \| None` | нет | заблокировать |

### ChannelList

Конверт списка каналов.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `items` | `list[Channel]` | да | элементы |

### RepositoryReference

Ссылка канала на ветку или иную ссылку репозитория.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `type` | `str` | нет | тип (по умолчанию `BRANCH`) |
| `value` | `str` | да | значение |

### FileUpload

Настройки загрузки файлов в виджете.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `show` | `bool \| None` | нет | показывать |
| `upload_error_message` | `str \| None` | нет | сообщение об ошибке загрузки |
| `too_big_file_message` | `str \| None` | нет | сообщение о слишком большом файле |

### BotChannelCustomData

Провайдерские данные канала.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `chat_api` | `ChatApiCustomData \| None` | нет | настройки Chat API |
