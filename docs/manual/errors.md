# Ошибки и их обработка

Все ошибки библиотеки наследуются от `JaicpError`. Исключения сети и HTTP
не смешиваются с ошибками разбора ответа и предметными ошибками платформы.

## Иерархия

- `JaicpError` — базовый класс.
  - `ConfigurationError` — неверные аргументы, конфигурация или URL.
  - `TransportError` — сетевая ошибка, таймаут или обрыв соединения.
    Атрибуты: `method`, `url`.
  - `ResponseDecodeError` — тело ответа не удалось разобрать как JSON или
    ожидаемый формат. Атрибуты: `method`, `url`.
  - `ModelDecodeError` — JSON не совпал с моделью. Атрибуты: `model`,
    `field_path`; значения полей в сообщение не попадают.
  - `ApiError` — ответ HTTP со статусом не 2xx. Атрибуты: `status_code`,
    `method`, `url`, `body` (до 4096 символов), `headers`.
    - `AuthenticationError` — 401 и 403.
    - `NotFoundError` — 404.
    - `RateLimitError` — 429; дополнительно `retry_after` (секунды или
      `None`).
    - `ServerError` — 5xx.
  - `NlpTrainingError` — обучение NLP завершилось `FAILED` или истёк
    таймаут. Атрибуты: `status`, `timed_out`, `last_error`.
  - `DeployError` — ошибка публикации. Атрибуты: `request_id`, `task_id`,
    `status`, `output`.
    - `DeploySyntaxError` — ошибка синтаксиса; `issues` со списком
      `DeploySyntaxIssue`.
    - `DeployTestsFailedError` — провал автотестов; `test_errors` со
      списком `DeployTestError`.
    - `DeployPlatformError` — ошибка платформы или неизвестный статус;
      `error_code`, `error_message`.
    - `DeployTimeoutError` — истёк `timeout`.
  - `TestWidgetTimeoutError` — бот не ответил в тестовом виджете; атрибут
    `timeout`.
  - `ReportError` — ошибка отчёта. Атрибуты: `request_id`, `task_id`,
    `status`.
    - `ReportGenerationError` — задача завершилась статусом ошибки.
    - `ReportPlatformError` — ошибка платформы; `error_code`,
      `error_message`.
    - `ReportTimeoutError` — истёк `timeout`.
  - `ReportParseError` — файл CSV или XLSX не удалось разобрать.
  - `AccountSwitchError` — после переключения активным оказался другой
    аккаунт; атрибуты `requested_account_id`, `actual_account_id`.
  - `ChatError` — ошибка Chat API. Атрибуты: `status_code`, `error_code`,
    `error_message`.
    - `ChatChannelNotFoundError` — токен канала не найден или недействителен.
    - `ChatStateNotFoundError` — состояние клиента не найдено.
    - `ChatValidationError` — запрос отклонён валидацией.
    - `ChatPlatformError` — другая ошибка Chat API.

## Пример обработки

```python
from jaicp_api_client import (
    ApiError,
    AuthenticationError,
    JaicpError,
    NotFoundError,
    PublicClient,
    RateLimitError,
    ServerError,
    TransportError,
)

async def get_project(client: PublicClient, project_id: int) -> None:
    try:
        await client.projects.get(project_id)
    except AuthenticationError as exc:
        print("проверьте токен:", exc.status_code)
    except NotFoundError:
        print("проект не найден")
    except RateLimitError as exc:
        print("повторите позже, retry_after =", exc.retry_after)
    except ServerError as exc:
        print("ошибка платформы:", exc.status_code)
    except ApiError as exc:
        print("HTTP-ошибка:", exc.status_code, exc.method, exc.url)
    except TransportError as exc:
        print("сеть недоступна:", exc.method)
    except JaicpError as exc:
        print("ошибка клиента:", type(exc).__name__)
```

`TransportError` и `ResponseDecodeError` содержат `url`, очищенный от
известных секретов. Если токен или пароль передавали в URL вручную и
зарегистрировали его в чувствительных значениях транспорта, он тоже будет
замаскирован.

## Маскирование и логи

- Не логируйте `exc.body`, `exc.output`, `exc.error_message` и поля
  `ChatError`: в них могут быть токены, текст сообщений и пользовательские
  данные. Эти детали доступны атрибутами, но не выводятся в `str(exc)` и
  `repr(exc)` для перечисленных предметных ошибок.
- `mask_url(url, secrets=...)` заменяет переданные значения на маску; её
  использует транспорт при формировании текстов ошибок.
- `max_retries` в `JaicpConfig` задаёт число повторов при временных сбоях;
  `RateLimitError.retry_after` помогает выбрать паузу в приложении.
- `httpx` на `INFO` пишет полный URL запроса. Если контур передаёт токен в
  пути (NLP Direct, Chat API, тестовый виджет), поднимите логгер `httpx` до
  `WARNING`.

Полный список классов, конструкторов и атрибутов — в справочнике
`reference/errors.md`.
