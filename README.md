# jaicp-api-client

Python-клиент для платформы [JAICP](https://help.cloud.just-ai.com/jaicp/)
(Just AI): публичный API, API веб-интерфейса, NLP Direct API и Chat API.
Работает с облаком и с on-prem без доступа в интернет: адреса, CA-бандл,
прокси и таймауты настраиваются, телеметрии нет.

Статус — pre-alpha `0.0.1`. Реализованы проекты и каналы, настройки
веб-контура, NLP Direct, публикация, логи, тестовый виджет, отчёты, выбор
аккаунта и Chat API. MCP-сервер запланирован (R10) и пока не реализован.
Публикация в PyPI отложена; установка — из репозитория.

## Установка

Нужны Python 3.12+, `pip` или [uv](https://docs.astral.sh/uv/).

```bash
pip install "git+https://<repo-url>"
```

## Быстрый старт

Публичный API использует Bearer-токен, веб-контур — сессию по email и
паролю. Подробности о конфигурации и авторизации — в
[первой главе руководства](docs/manual/getting-started.md).

```python
import asyncio
import os
from jaicp_api_client import BearerAuth, JaicpConfig, PublicClient


async def main() -> None:
    config = JaicpConfig.from_env()
    auth = BearerAuth(os.environ["JAICP_TOKEN"])
    async with PublicClient(config=config, auth=auth) as client:
        page = await client.projects.list()
        print(page.paging.total_count)


asyncio.run(main())
```

Адреса читаются из `JAICP_BASE_URL`, `JAICP_CA_BUNDLE` и
`JAICP_WEB_BASE_URL`/`JAICP_CHAT_BASE_URL`; токены и учётные данные
передаёт код приложения.

## Руководство

Подробные главы с примерами и полный справочник методов и моделей — в
[`docs/manual/`](docs/manual/README.md).

| Глава | О чём |
|---|---|
| [Установка, настройка и авторизация](docs/manual/getting-started.md) | конфигурация, токены и веб-сессия |
| [Проекты и каналы](docs/manual/projects-channels.md) | проекты, каналы, привязка к Git |
| [Веб-контур](docs/manual/web-settings.md) | переменные, секреты, аккаунты, резервная копия |
| [NLP Direct API](docs/manual/nlp.md) | интенты, сущности, обучение, разбор фраз |
| [Проверка и публикация](docs/manual/deploy.md) | деплой, режимы тестов, ошибки |
| [Серверные логи](docs/manual/logs.md) | поток логов и курсор |
| [Тестовый чат-виджет](docs/manual/test-widget.md) | тестовая публикация и диалог |
| [Отчёты и аналитика](docs/manual/reports.md) | отчёты, выборки, фильтры, метки |
| [Chat API](docs/manual/chat-api.md) | отправка, события, история, состояние |
| [Ошибки и их обработка](docs/manual/errors.md) | иерархия ошибок и логирование |
| [Сквозные сценарии CI](docs/manual/ci-recipes.md) | сборка, проверка и публикация бота |

## Разработка

```bash
uv sync --all-extras
uv run ruff format .
uv run ruff check .
uv run mypy
uv run pytest -m "not e2e"
```

E2E-тесты требуют реальный инстанс и пропускаются без переменных `JAICP_*`;
подробности — в `docs/conventions/development.md`. Соглашения, архитектурные
решения, факты о платформе и планы этапов собраны в
[`docs/README.md`](docs/README.md).

## Лицензия

MIT, см. [LICENSE](LICENSE).
