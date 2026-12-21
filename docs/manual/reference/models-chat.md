# Модели Chat API

Модели Chat API скрывают текст, токен и состояние в `repr`/`str`;
`model_dump()` и `model_dump_json()` раскрывают значения.

### ChatClientInfo

Информация о клиенте для передачи в операторский чат.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `first_name` | `str \| None` | нет | имя |
| `last_name` | `str \| None` | нет | фамилия |
| `user_pic` | `str \| None` | нет | аватар пользователя |

### ChatEvent

Событие из long polling Chat API.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `timestamp` | `int` | нет | отметка времени (по умолчанию `0`) |
| `type` | `str` | да | тип |
| `event` | `dict[str, Any] \| ChatRequest \| ChatResponse` | да | событие |

### ChatEventsPage

Ответ `GET .../events` со списком событий.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `has_more` | `bool` | да | есть ещё данные |
| `events` | `list[ChatEvent]` | нет | события |

### ChatHistoryMessage

Сообщение из истории переписки Chat API.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `type` | `str` | да | тип |
| `message` | `dict[str, Any] \| ChatRequest \| ChatResponse` | да | сообщение |

### ChatHistoryPage

Страница истории переписки Chat API.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `page_size` | `int` | да | размер страницы |
| `page_number` | `int` | да | номер страницы |
| `total` | `int` | да | всего |
| `messages` | `list[ChatHistoryMessage]` | нет | сообщения |

### ChatQuestion

Идентификатор асинхронно отправленного запроса.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `question_id` | `str` | да | идентификатор вопроса |

### ChatRequest

Запрос клиента или событие из Chat API.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `token` | `Secret \| None` | нет | токен |
| `client_id` | `str` | да | идентификатор клиента |
| `question_id` | `str \| None` | нет | идентификатор вопроса |
| `query` | `str \| None` | нет | запрос пользователя |
| `event` | `str \| None` | нет | событие |
| `data` | `dict[str, Any] \| None` | нет | данные |
| `client_info` | `ChatClientInfo \| None` | нет | данные клиента |
| `timestamp` | `datetime` | да | отметка времени |
| `status` | `str \| None` | нет | статус |
| `cid` | `str \| None` | нет | идентификатор корреляции |

Поля типа `Secret` маскируются в `repr`/`str`; `model_dump()` и `model_dump_json()` раскрывают значения.

### ChatResponse

Ответ бота или оператора из Chat API.

Текст ответа, токен, данные и вложенные сообщения скрыты в `repr`/`str`; `model_dump()` и `model_dump_json()` их раскрывают.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `token` | `Secret \| None` | нет | токен |
| `client_id` | `str` | да | идентификатор клиента |
| `question_id` | `str` | да | идентификатор вопроса |
| `data` | `ChatResponseData` | да | данные |
| `timestamp` | `datetime` | да | отметка времени |
| `block_form` | `bool \| None` | нет | блокировать форму |
| `status` | `str \| None` | нет | статус |
| `end_session` | `bool \| None` | нет | завершить сессию |

Поля типа `Secret` маскируются в `repr`/`str`; `model_dump()` и `model_dump_json()` раскрывают значения.

### ChatResponseData

Данные ответа бота или оператора в Chat API.

Текст ответа и вложенные сообщения скрыты в `repr`/`str`; `model_dump()` и `model_dump_json()` их раскрывают.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `nlp_class` | `str \| None` | нет | класс интента |
| `confidence` | `float \| None` | нет | уверенность классификатора |
| `answer` | `str` | да | ответ бота |
| `replies` | `list[dict[str, Any]]` | нет | ответы бота |
| `new_session_started` | `bool \| None` | нет | начата новая сессия |
| `transition_history` | `list[str] \| None` | нет | история переходов |
| `state_history` | `list[str] \| None` | нет | история состояний |
| `is_new_client` | `bool \| None` | нет | новый клиент |
| `is_need_to_save_to_reporter` | `bool \| None` | нет | сохранять в отчёты |
| `end_session` | `bool \| None` | нет | завершить сессию |
| `message_timestamp` | `datetime \| None` | нет | время сообщения |

### ChatState

Произвольное состояние чат-приложения из Chat API.

Состояние скрыто в `repr`/`str`; `model_dump()` и `model_dump_json()` его раскрывают.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `root` | `dict[str, Any]` | да | корневой JSON-объект состояния |

### parse_chat_state

`parse_chat_state(data: Any) -> ChatState` — Разобрать JSON-объект состояния, не раскрывая значение в ошибке.
