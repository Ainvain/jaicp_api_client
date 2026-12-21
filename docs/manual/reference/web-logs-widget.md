# Серверные логи и тестовый виджет

### ServerLogsService

Запуск потока серверных логов проекта через веб-контур.

Методы:

- `async watch(project_short_name: str) -> ServerLogStream` — Запустить новый поток серверных логов проекта.
- `iter_logs(stream: ServerLogStream | str, *, idle_timeout: float = 60.0) -> ServerLogIterator` — Создать асинхронный итератор записей потока серверных логов.

### ServerLogIterator

Асинхронный итератор записей серверного потока логов.

Методы:

- `async aclose() -> None` — Закрыть итератор, очистить буфер и отменить активный запрос.

### ServerLogStream

Параметры потока серверных логов из `serverLogs/watch`.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `log_stream_url` | `str` | да | URL потока логов |
| `bot_id` | `str \| None` | нет | идентификатор бота |
| `client_id` | `str \| None` | нет | идентификатор клиента |
| `empty_client` | `bool` | нет | клиент без данных (по умолчанию `False`) |

### ServerLogEntry

Запись серверного лога из потока `serverLogs`.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `timestamp` | `datetime` | да | отметка времени |
| `message` | `str` | да | сообщение |

### TestWidgetService

Публикация тестового виджета и открытие сессии тестового чата.

`open_chat` — асинхронный контекстный менеджер: используйте его через `async with`.

Методы:

- `async publish(project_short_name: str, *, skip_tests: bool = False, force_deploy: bool = False) -> TestWidget` — Опубликовать проект в тестовом чат-виджете.
- `open_chat(widget: TestWidget | str) -> AsyncIterator[TestWidgetChat]` — Открыть новую сессию тестового чата для виджета.

### TestWidgetChat

Диалог с ботом через тестовый чат-виджет (`messaging-api`).

Методы:

- `async start() -> None` — Отправить скрытое сообщение `/start` для инициализации сценария.
- `async send(text: str) -> None` — Отправить текстовое сообщение пользователя.
- `async receive(*, timeout: float = 60.0) -> TestWidgetMessage` — Дождаться первого текстового ответа бота.
- `async ask(text: str, *, timeout: float = 60.0) -> TestWidgetMessage` — Отправить сообщение и дождаться первого текстового ответа бота.
- `async aclose() -> None` — Идемпотентно закрыть транспорт чата.

### TestWidget

Ссылка на скрипт опубликованного тестового чат-виджета.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `script_url` | `str` | да | URL скрипта виджета |

### TestWidgetMessage

Сообщение бота из тестового чат-виджета.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `text` | `str` | да | текст |
| `timestamp` | `datetime \| None` | нет | отметка времени |
| `markup` | `str \| None` | нет | разметка |
| `hidden_message` | `bool` | нет | скрытое сообщение (по умолчанию `False`) |
| `error_stacktrace` | `str \| None` | нет | трассировка ошибки |
