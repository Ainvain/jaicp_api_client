# Проверка и публикация

Публикация в канал идёт через `PublicClient.deploy`. Для проекта из Git
достаточно указать `project_short_name` и `bot_id`; для локального проекта
сначала загрузите код через `WebClient.content` или архивом из
`WebClient.backup`.

## Локальный проект

```python
import asyncio
import os
from jaicp_api_client import (
    BearerAuth,
    DeployError,
    DeployPlatformError,
    DeployRequest,
    DeploySyntaxError,
    DeployTestsFailedError,
    DeployTimeoutError,
    JaicpConfig,
    PublicClient,
    WebClient,
    WebSessionAuth,
)

async def main() -> None:
    config = JaicpConfig.from_env()
    web_auth = WebSessionAuth(
        os.environ["JAICP_EMAIL"], os.environ["JAICP_PASSWORD"]
    )
    async with WebClient(config=config, auth=web_auth) as web:
        tree = await web.content.tree("demo-project")
        main_file = await web.content.read_file("demo-project", "/src/main.sc")
        await web.content.write_file(
            "demo-project", "/src/main.sc", main_file.content, force=True
        )
        await web.content.delete_file("demo-project", "/src/old.sc")
        await web.content.push("demo-project", "update scenario")
        # Или целиком архивом:
        # await web.backup.import_project("demo-project", archive, commit=True)

    async with PublicClient(
        config=config, auth=BearerAuth(os.environ["JAICP_TOKEN"])
    ) as public:
        handle = await public.deploy.deploy(
            DeployRequest(
                project_short_name="demo-project",
                bot_id="demo-project-11",
                skip_tests=False,
                run_tests_in_background=False,
                force_deploy=True,
            )
        )
        try:
            result = await public.deploy.wait_for_deploy(
                handle.request_id, timeout=300, poll_interval=1.0
            )
            assert result.status == "ok"
        except DeploySyntaxError as exc:
            print(
                "Ошибки синтаксиса:",
                [(i.file, i.line, i.column, i.message) for i in exc.issues],
            )
        except DeployTestsFailedError as exc:
            print(
                "Провал тестов:",
                [(e.file, e.test_case, e.line, e.message) for e in exc.test_errors],
            )
        except (DeployPlatformError, DeployTimeoutError) as exc:
            print("Публикация не завершилась:", str(exc))
        except DeployError as exc:
            print("Ошибка публикации:", exc.request_id, exc.status)

asyncio.run(main())
```

## Запрос и режимы тестов

`DeployRequest` требует `project_short_name` и `bot_id`. Остальные поля:

- `skip_tests=True` — публикация без автотестов;
- `skip_tests=False, run_tests_in_background=False` — сначала тесты, затем
  публикация;
- `skip_tests=False, run_tests_in_background=True` — тесты запускаются в
  фоне. При падающих тестах async-событие может вернуть как `testFailed`,
  так и `ok`: деплой завершается раньше фоновых тестов. Для гарантированного
  `DeployTestsFailedError` используйте режим «сначала тесты»;
- `force_deploy=True` — принудительная публикация;
- `skip_notifications=True` — не отправлять уведомления о публикации.

Запуск и ожидание разделены: `deploy()` возвращает `DeployHandle`, а
`wait_for_deploy(request_id, timeout=300.0, poll_interval=1.0)` опрашивает
`GET /api/v1/async/events` через long polling.

## Ошибки публикации

- `DeploySyntaxError` — ошибка парсера ботсервера при `deployFailed`;
  разбор ошибок в `exc.issues` (`file`, `line`, `column`, `message`).
- `DeployTestsFailedError` — провал автотестов (`testFailed`); ошибки в
  `exc.test_errors` (`file`, `test_case`, `line`, `message`).
- `DeployPlatformError` — ошибка платформы или неизвестный статус.
- `DeployTimeoutError` — истёк `timeout` ожидания.
- `DeployError` — общий предок с `request_id` и `status`.

Сырые `output`, `payload` и `userLogin` не попадают в `str`/`repr` моделей
и исключений, но `model_dump()` и `model_dump_json()` их раскрывают — не
логируйте дампы.

## Прямой доступ к событиям

`PublicClient.async_events.get_events(request_id=..., timeout=...,
start_time=...)` возвращает список `AsyncEvent` без ожидания статуса
деплоя. `timeout` — секунды long polling; при заданном `timeout` read-таймаут
HTTP-запроса поднимается до `max(read_timeout, timeout + 5.0)`, остальные
фазы таймаута не меняются.

## Локальная загрузка и линтер

`content.write_file`, `content.delete_file` и `content.push` меняют проект.
Путь проверяется: он начинается с `/`, без `..` и завершающего `/`; сообщение
`push` не может быть пустым. `write_file` отправляет `{"name", "content"}`
и query `force`; `delete_file` — `DELETE` с query `file`; `push` —
`POST content/push` с `commitMessage`.

Линтер работает только в редакторе (веб-интерфейс и VS Code); публикация его
не запускает и возвращает ошибки парсера ботсервера. Проверка в CI — это
публикация, автотесты и разбор `DeploySyntaxError`/`DeployTestsFailedError`.

`content.*` — недокументированные веб-endpoints, проверены на облаке; на
on-prem их доступность нужно проверять отдельно.
