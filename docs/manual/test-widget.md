# Тестовый чат-виджет

Тестовый чат-виджет («Тестировать бота») публикует проект в тестовом режиме,
не создавая основной публичный канал, и позволяет пройти диалог с ботом
через веб-сессию. Он удобен для быстрой проверки бота во время разработки без
публикации в боевой канал: на проверенном облачном тарифе счётчики лицензии не
менялись (для других тарифов и on-prem это не проверялось).

```python
import asyncio
import logging
import os
from jaicp_api_client import (
    DeploySyntaxError,
    DeployTestsFailedError,
    JaicpConfig,
    TestWidgetTimeoutError,
    WebClient,
    WebSessionAuth,
)

# httpx на INFO пишет URL с токеном виджета — поднимите логгер.
logging.getLogger("httpx").setLevel(logging.WARNING)

async def main() -> None:
    config = JaicpConfig.from_env()
    web_auth = WebSessionAuth(
        os.environ["JAICP_EMAIL"], os.environ["JAICP_PASSWORD"]
    )
    async with WebClient(config=config, auth=web_auth) as web:
        try:
            widget = await web.test_widget.publish(
                "demo-project", skip_tests=False, force_deploy=True
            )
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
        else:
            # script_url содержит токен виджета — не логируйте его.
            try:
                async with web.test_widget.open_chat(widget) as chat:
                    await chat.start()
                    reply = await chat.receive(timeout=10)
                    print("Ответ на /start:", len(reply.text), reply.timestamp)
                    answer = await chat.ask("hello", timeout=10)
                    print("Ответ на hello:", len(answer.text), answer.timestamp)
            except TestWidgetTimeoutError as exc:
                print("Бот не ответил за отведённое время:", exc.timeout)

asyncio.run(main())
```

## Публикация и диалог

- `publish(project_short_name, skip_tests=False, force_deploy=False)` не
  создаёт основной публичный канал: платформа использует служебный
  `TEST_WIDGET`. Метод возвращает `TestWidget` с `script_url`.
- `skip_tests=False` запускает автотесты синхронно, `skip_tests=True` их
  пропускает; синтаксис проверяется в обоих случаях. `force_deploy=True`
  принудительно выполняет публикацию.
- Провал автотестов и синтаксическая ошибка поднимают те же
  `DeployTestsFailedError` (`test_errors`) и `DeploySyntaxError` (`issues`),
  что и публикация в канал. `output` в них ограничен размером
  `ApiError.body` — 4096 символов.
- `open_chat(widget)` открывает новую сессию с новыми идентификаторами и
  возвращает асинхронный контекст с `TestWidgetChat`:
  - `start()` отправляет скрытый `/start`;
  - `send(text)` только отправляет сообщение;
  - `receive(timeout=60.0)` ждёт ответ;
  - `ask(text, timeout=60.0)` объединяет `send` и `receive`;
  - `aclose()` закрывает чат.
- `receive` и `ask` ограничены общим `timeout`. По его истечении поднимается
  `TestWidgetTimeoutError` с атрибутом `timeout`. Long polling платформы
  может длиться около 31 секунды и присылать служебные конверты
  `state`/`empty`/`heartbeat` — они пропускаются до первого сообщения бота.

## Ограничения и безопасность

- **Метаданные `data` не передаются.** Виджет доступен во всех проектах, но
  сценарии, завязанные на поле `data` запроса, через него работают
  некорректно. Это ограничение применимости сценария, а не ошибка API; для
  таких сценариев используйте Chat API или боевой канал.
- `script_url` и токен виджета находятся в URL и в поле `channelId`.
  `TestWidget` и `TestWidgetMessage` скрывают `script_url`, текст и
  `model_extra` из `repr`/`str`; токен маскируется в ошибках транспорта.
  `model_dump()` и `model_dump_json()` раскрывают значения, а сообщения
  диалога могут содержать пользовательские данные — не логируйте дампы и
  диалоги.
- `httpx` на уровне `INFO` пишет полный URL с токеном — поднимите логгер
  `httpx` до `WARNING`.
- Cookie веб-сессии изолированы: транспорт чата создаётся с отдельным
  HTTP-клиентом и пустым cookie jar, поэтому cookie веб-сессии и
  `Product: botadmin` не уходят на хост виджета, а `Set-Cookie` виджета не
  меняет cookie jar веб-сессии.
- Сохранённый URL скрипта не содержит `accountId` и открывается в текущем
  аккаунте веб-сессии; для другого аккаунта нужен `WebClient` с явным
  `account_id`.
- Виджет не заменяет публикацию в боевой канал и Chat API. Голосовой
  виджет, история переписки, состояние виджета и загрузка файлов
  (`fileRequest`/`uploadError`) в клиент не входят.
- Веб-endpoints `testwidget/*` и `messaging-api` недокументированы и могут
  меняться между сборками; проверены на облаке, на on-prem не проверялись
  (возможны отличия хоста или префикса URL скрипта, `accountId` и служебных
  конвертов).
