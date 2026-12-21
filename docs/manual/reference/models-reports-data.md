# Данные сессий, сообщений и клиентов

### ClientExtendedInfo

Элемент выборки клиентов Reporter API.

Имя, контакты и пользовательские поля скрыты в `repr`/`str`; `model_dump()` и `model_dump_json()` их раскрывают.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `id` | `str` | да | идентификатор |
| `first_name` | `str \| None` | нет | имя |
| `last_name` | `str \| None` | нет | фамилия |
| `username` | `str \| None` | нет | имя пользователя |
| `account_id` | `int \| None` | нет | идентификатор аккаунта |
| `project_short_name` | `str \| None` | нет | короткое имя проекта |
| `channel_type` | `str \| None` | нет | тип канала |
| `bot_id` | `str \| None` | нет | идентификатор бота |
| `last_session_id` | `str \| None` | нет | идентификатор последней сессии |
| `join_date` | `datetime \| None` | нет | дата присоединения |
| `last_visit_date` | `datetime \| None` | нет | дата последнего визита |
| `is_blocked` | `bool` | нет | заблокирован (по умолчанию `False`) |
| `block_reason` | `str \| None` | нет | причина блокировки |
| `blocked_by` | `int \| None` | нет | кем заблокирован |
| `block_date` | `datetime \| None` | нет | дата блокировки |

### ClientInfo

Клиент в составе сессии или сообщения.

Имя, контакты и пользовательские поля скрыты в `repr`/`str`; `model_dump()` и `model_dump_json()` их раскрывают.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `id` | `str` | да | идентификатор |
| `first_name` | `str \| None` | нет | имя |
| `last_name` | `str \| None` | нет | фамилия |
| `username` | `str \| None` | нет | имя пользователя |

### ClientsPage

Страница выборки клиентов Reporter API.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `paging` | `Pagination` | да | пагинация |
| `clients` | `list[ClientExtendedInfo]` | нет | клиенты |
| `filter_set_id` | `str \| None` | нет | идентификатор набора фильтров |

### ExtendedMessage

Элемент выборки сообщений Reporter API.

Текст сообщения и пользовательские поля скрыты в `repr`/`str`; `model_dump()` и `model_dump_json()` их раскрывают.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `session_id` | `str` | да | идентификатор сессии |
| `project_short_name` | `str \| None` | нет | короткое имя проекта |
| `channel_type` | `str \| None` | нет | тип канала |
| `bot_id` | `str \| None` | нет | идентификатор бота |
| `client` | `ClientInfo` | да | клиент |
| `session_start_time` | `datetime \| None` | нет | начало сессии |
| `timestamp` | `datetime \| None` | нет | отметка времени |
| `question_id` | `str` | да | идентификатор вопроса |
| `is_livechat` | `bool` | нет | livechat (по умолчанию `False`) |
| `question` | `str \| None` | нет | вопрос |
| `text_answer` | `str \| None` | нет | текстовый ответ |
| `event` | `str \| None` | нет | событие |
| `operator_info` | `dict[str, Any] \| None` | нет | данные оператора |
| `nlp_info` | `dict[str, Any] \| None` | нет | информация NLP |
| `page_name` | `str \| None` | нет | имя страницы |
| `previous_page_name` | `str \| None` | нет | имя предыдущей страницы |
| `call_task_id` | `int \| None` | нет | идентификатор задачи звонка |
| `is_call_incoming` | `bool \| None` | нет | входящий звонок |
| `request_data` | `Any` | нет | данные запроса |
| `data` | `Any` | нет | данные |
| `response_data` | `Any` | нет | данные ответа |
| `utterances_json` | `Any` | нет | реплики в JSON |
| `exception` | `str \| None` | нет | исключение |
| `processing_time` | `int \| None` | нет | время обработки |
| `labels` | `list[MessageLabel] \| None` | нет | метки |
| `session_labels` | `list[SessionLabel] \| None` | нет | метки сессии |
| `cleaned` | `bool` | нет | флаг очистки (по умолчанию `False`) |
| `comment` | `str \| None` | нет | комментарий |

### MessagesPage

Страница выборки сообщений Reporter API.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `paging` | `Pagination` | да | пагинация |
| `messages` | `list[ExtendedMessage]` | нет | сообщения |
| `filter_set_id` | `str \| None` | нет | идентификатор набора фильтров |

### ProjectUniqueClients

Количество уникальных клиентов проекта.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `project_short_name` | `str` | да | короткое имя проекта |
| `total_count` | `int` | да | общее количество |

### SessionInfo

Элемент выборки сессий Reporter API.

Данные сессии и пользовательские поля скрыты в `repr`/`str`; `model_dump()` и `model_dump_json()` их раскрывают.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `session_id` | `str` | да | идентификатор сессии |
| `project_short_name` | `str \| None` | нет | короткое имя проекта |
| `channel_type` | `str \| None` | нет | тип канала |
| `bot_id` | `str \| None` | нет | идентификатор бота |
| `client` | `ClientInfo` | да | клиент |
| `start_time` | `datetime \| None` | нет | время начала |
| `first_question` | `str \| None` | нет | первый вопрос |
| `last_question` | `str \| None` | нет | последний вопрос |
| `question_count` | `int \| None` | нет | количество вопросов |
| `duration` | `int \| None` | нет | длительность |
| `session_result` | `str \| None` | нет | результат сессии |
| `session_data` | `dict[str, Any] \| None` | нет | данные сессии |
| `is_livechat` | `bool` | нет | livechat (по умолчанию `False`) |
| `labels` | `list[SessionLabel] \| None` | нет | метки |
| `response_data` | `dict[str, Any] \| None` | нет | данные ответа |
| `custom_fields` | `dict[str, Any] \| None` | нет | пользовательские поля |
| `call_task_id` | `int \| None` | нет | идентификатор задачи звонка |
| `is_call_incoming` | `bool \| None` | нет | входящий звонок |
| `audio_file_url` | `str \| None` | нет | URL аудиофайла |

### SessionsPage

Страница выборки сессий Reporter API.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `paging` | `Pagination` | да | пагинация |
| `sessions` | `list[SessionInfo]` | нет | сессии |
| `filter_set_id` | `str \| None` | нет | идентификатор набора фильтров |
