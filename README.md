# jaicp-api-client

Python-клиент и MCP-сервер для платформы [JAICP](https://help.cloud.just-ai.com/jaicp/) (Just AI).

## Что покрывает

- Публичный API платформы `/api/v1/*`: проекты, каналы, чат, отчёты.
- API веб-интерфейса (editorbe, restapi): публикация кода, деплой с автотестами, логи. Без него часть операций платформы недоступна.
- MCP-сервер: те же операции как инструменты для AI-агентов.

Клиент рассчитан на облачную JAICP и на on-prem без доступа в интернет: адрес платформы, CA-бандл, прокси и таймауты настраиваются, телеметрии нет.

## Статус

Pre-alpha (0.0.1): зафиксированы соглашения и реализовано ядро клиента. Планы этапов — в `docs/plans/`, принятые решения — в `docs/adr/`.

## Быстрый старт

```python
import os

from jaicp_api_client import (
    BearerAuth,
    HttpTransport,
    JaicpConfig,
    WebSessionAuth,
)

config = JaicpConfig.from_env()

# Публичный контур: /api/v1/*, Bearer-токен.
bearer = BearerAuth(os.environ["JAICP_TOKEN"])
async with HttpTransport.from_config(config, contour="public", auth=bearer) as transport:
    data = await transport.request_json("GET", "/api/v1/projects")

# Веб-контур: editorbe/restapi, сессия по email/паролю.
web_auth = WebSessionAuth(os.environ["JAICP_EMAIL"], os.environ["JAICP_PASSWORD"])
async with HttpTransport.from_config(
    config, contour="web", auth=web_auth, default_headers={"Product": "botadmin"}
) as transport:
    await transport.request("GET", "/api/editorbe/...")
```

Транспорт не знает доменов: он возвращает `httpx.Response` или разобранный JSON и маппит статусы в исключения (`AuthenticationError`, `NotFoundError`, `RateLimitError`, `ServerError` и другие наследники `JaicpError`). Доменные клиенты появятся на следующих этапах.

## Переменные окружения

| Переменная | Назначение |
|---|---|
| `JAICP_BASE_URL` | базовый URL публичного API и веб-API (обязательна для `JaicpConfig.from_env`) |
| `JAICP_WEB_BASE_URL` | отдельный базовый URL веб-контура (если отличается) |
| `JAICP_CHAT_BASE_URL` | базовый URL чат-API (отдельный хост) |
| `JAICP_CA_BUNDLE` | PEM-файл корпоративного CA для on-prem |
| `JAICP_TOKEN` | Bearer-токен публичного API (читает вызывающий код) |
| `JAICP_EMAIL`, `JAICP_PASSWORD` | учётные данные веб-сессии (читает вызывающий код) |

Секреты в `JaicpConfig` не попадают и не выводятся в `repr`, логах и текстах ошибок. Пробелы и `\r` по краям значений обрезаются, значение из одних пробелов считается незаданным; пробелы по краям токена, email и пароля не поддерживаются.

## Установка

```bash
pip install jaicp-api-client
```

Публикация в PyPI запланирована после первого рабочего релиза.

## Разработка

Нужны Python 3.12+ и [uv](https://docs.astral.sh/uv/).

```bash
uv sync --all-extras
uv run ruff format .
uv run ruff check .
uv run mypy
uv run pytest -m "not e2e"
```

E2E-тесты обращаются к реальному инстансу и пропускаются без переменных окружения: Bearer-проверки требуют `JAICP_BASE_URL` и `JAICP_TOKEN`, веб-проверки — `JAICP_BASE_URL`, `JAICP_EMAIL` и `JAICP_PASSWORD` (отдельная тестовая учётная запись). Для корпоративного TLS — `JAICP_CA_BUNDLE`, для отдельного веб-контура — `JAICP_WEB_BASE_URL`.

## Документация

`docs/README.md` — индекс: соглашения разработки, ADR, база знаний о платформе, планы.

## Лицензия

MIT, см. `LICENSE`.
