# Публикация и Async API

### DeployService

Запуск публикации бота в канал и ожидание результата.

Методы:

- `async deploy(request: DeployRequest) -> DeployHandle` — Запустить асинхронную публикацию в канал.
- `async wait_for_deploy(request_id: str, *, timeout: float = 300.0, poll_interval: float = 1.0) -> DeploymentResult` — Дождаться завершения публикации опросом Async API.

### AsyncEventService

Доступ к `GET /api/v1/async/events` публичного контура.

Методы:

- `async get_events(*, request_id: str | None = None, timeout: int | None = None, start_time: int | None = None) -> list[AsyncEvent]` — Запросить результаты асинхронных операций.

### AsyncEvent

Элемент ответа `GET /api/v1/async/events`.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `is_ok` | `bool` | да | успешный результат |
| `request_id` | `str` | да | идентификатор запроса |
| `is_async` | `bool \| None` | нет | асинхронный режим |
| `request_time` | `datetime \| None` | нет | время запроса |
| `response_time` | `datetime \| None` | нет | время ответа |
| `payload` | `Any` | нет | полезная нагрузка |
| `error` | `dict[str, Any] \| str \| None` | нет | ошибка |

### DeployHandle

Идентификатор асинхронного запроса публикации из заголовка ответа.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `request_id` | `str` | да | идентификатор запроса |

### DeployRequest

Тело запроса `POST /api/v1/async/bot-channels/deploy`.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `project_short_name` | `str` | да | короткое имя проекта |
| `bot_id` | `str` | да | идентификатор бота |
| `force_deploy` | `bool` | нет | принудительная публикация (по умолчанию `False`) |
| `skip_notifications` | `bool` | нет | не отправлять уведомления (по умолчанию `False`) |
| `skip_tests` | `bool` | нет | пропустить автотесты (по умолчанию `False`) |
| `run_tests_in_background` | `bool` | нет | запускать тесты в фоне (по умолчанию `False`) |

### DeploySyntaxIssue

Ошибка синтаксиса, разобранная из `output` публикации.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `file` | `str` | да | файл |
| `line` | `int` | да | номер строки |
| `column` | `int` | да | номер колонки |
| `message` | `str` | да | сообщение |

### DeployTestError

Ошибка автотеста, разобранная из `output` публикации.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `file` | `str \| None` | нет | файл |
| `test_case` | `str` | да | имя теста |
| `line` | `int \| None` | нет | номер строки |
| `message` | `str` | да | сообщение |

### DeploymentResult

Результат публикации из `payload` асинхронного события.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `bot_id` | `str \| None` | нет | идентификатор бота |
| `task_id` | `int \| None` | нет | идентификатор задачи |
| `status` | `str` | да | статус |
| `ref_type` | `str \| None` | нет | тип ссылки |
| `ref_value` | `str \| None` | нет | значение ссылки |
| `revision_comment` | `str \| None` | нет | комментарий к ревизии |
| `revision_hash` | `str \| None` | нет | хеш ревизии |
| `start_date` | `datetime \| None` | нет | дата начала |
| `finish_date` | `datetime \| None` | нет | дата завершения |
| `output` | `str \| None` | нет | вывод платформы |
