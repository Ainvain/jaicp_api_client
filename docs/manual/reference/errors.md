# Ошибки

Иерархия исключений. Детали доступны атрибутами и не попадают в `repr`/`str`
там, где они могут содержать пользовательские данные.

### JaicpError

Базовый класс всех ошибок библиотеки.

### ConfigurationError

Неверные аргументы, конфигурация или URL.

### TransportError

Сетевая ошибка или таймаут. Конструктор: `TransportError(message, *,
method, url, secrets=())`; атрибуты `method`, `url` (маскированный).

### ResponseDecodeError

Ответ не удалось разобрать. Конструктор: `ResponseDecodeError(message, *,
method, url, secrets=())`; атрибуты `method`, `url`.

### ModelDecodeError

JSON не соответствует модели. Конструктор: `ModelDecodeError(message, *,
model, field_path=None)`; атрибуты `model`, `field_path`.

### ApiError

HTTP-ответ со статусом не 2xx. Конструктор: `ApiError(message, *,
status_code, method, url, body=None, headers=None, secrets=())`; атрибуты
`status_code`, `method`, `url`, `body` (до 4096 символов), `headers`.

### AuthenticationError

Ответ 401 или 403: учётные данные не приняты или прав недостаточно.

### NotFoundError

Ответ 404: ресурс не найден.

### RateLimitError

Ответ 429: превышен лимит запросов. Дополнительно атрибут `retry_after` —
секунды из `Retry-After` или `None`.

### ServerError

Ответ 5xx: ошибка на стороне платформы.

### NlpTrainingError

Обучение NLP завершилось `FAILED` или истёк таймаут. Конструктор:
`NlpTrainingError(message, *, status=None, timed_out=False,
last_error=None)`; атрибуты `status`, `timed_out`, `last_error`.

### DeployError

Ошибка публикации. Конструктор: `DeployError(message, *, request_id=None,
task_id=None, status=None, output=None)`; атрибуты `request_id`, `task_id`,
`status`, `output`.

### DeploySyntaxError

Ошибка синтаксиса при `deployFailed`. Дополнительно `issues` — список
`DeploySyntaxIssue`. Статус по умолчанию `deployFailed`.

### DeployTestsFailedError

Провал автотестов при `testFailed`. Дополнительно `test_errors` — список
`DeployTestError`. Статус по умолчанию `testFailed`.

### DeployPlatformError

Ошибка платформы или неизвестный статус. Дополнительно `error_code`,
`error_message`.

### DeployTimeoutError

Истёк таймаут ожидания публикации. Дополнительно `timeout`.

### TestWidgetTimeoutError

Бот не ответил в тестовом виджете. Конструктор:
`TestWidgetTimeoutError(message, *, timeout)`; атрибут `timeout`.

### ReportError

Базовая ошибка отчёта. Конструктор: `ReportError(message, *,
request_id=None, task_id=None, status=None)`.

### ReportGenerationError

Задача отчёта завершилась статусом ошибки. Конструктор:
`ReportGenerationError(message, *, status, request_id=None, task_id=None)`.

### ReportPlatformError

Ошибка платформы при формировании отчёта. Дополнительно `error_code`,
`error_message`.

### ReportTimeoutError

Истёк таймаут ожидания отчёта. Дополнительно `timeout`.

### ReportParseError

Не удалось разобрать CSV- или XLSX-отчёт.

### AccountSwitchError

После переключения активным стал другой аккаунт. Конструктор:
`AccountSwitchError(message, *, requested_account_id, actual_account_id)`;
атрибуты `requested_account_id`, `actual_account_id`.

### ChatError

Базовая ошибка Chat API. Конструктор: `ChatError(message, *,
status_code=None, error_code=None, error_message=None)`; атрибуты
`status_code`, `error_code`, `error_message`.

### ChatChannelNotFoundError

Токен канала Chat API не найден или недействителен.

### ChatStateNotFoundError

Состояние чат-приложения для клиента не найдено.

### ChatValidationError

Запрос отклонён валидацией Chat API.

### ChatPlatformError

Иная ошибка Chat API на стороне платформы.
