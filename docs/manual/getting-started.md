# Установка, настройка и авторизация

Пакет работает на Python 3.12+, требует `httpx` и `pydantic`, рассчитан на
облачную JAICP и on-prem без выхода в интернет; телеметрии нет.

## Установка

Поставить пакет из репозитория без клонирования:

```bash
pip install "git+https://github.com/Ainvain/jaicp_api_client"
uv add "git+https://github.com/Ainvain/jaicp_api_client"
```

Для работы над пакетом склонируйте репозиторий и выполните
`uv sync --all-extras` (с extra `mcp`). Релизы публикуются в PyPI по тегу
`vX.Y.Z` через GitHub Actions (Trusted Publishing).

## Конфигурация

`JaicpConfig` — неизменяемый объект с адресами и параметрами HTTP; секретов
в нём нет — токены и пароли передаются в объект авторизации.

```python
from pathlib import Path
from jaicp_api_client import JaicpConfig

config = JaicpConfig(
    base_url="https://<host>",
    web_base_url="https://<web-host>",  # если веб-контур на другом хосте
    chat_base_url="https://<chat-host>",  # нужен channel-режиму Chat API
    ca_bundle=Path("corporate-ca.pem"),
    connect_timeout=10.0,
    read_timeout=30.0,
)
```

- `base_url` обязателен: абсолютный `http(s)`-URL без учётных данных, query
  и fragment.
- `web_base_url` необязателен: без него веб-контур использует `base_url`.
- `chat_base_url` обязателен для channel-режима Chat API.
- `ca_bundle` добавляет корпоративный CA; отключить проверку TLS нельзя.
- `proxy` поддерживается, но скрыт из `repr`: в адресе могут быть логин и
  пароль.
- Таймауты и `retry_backoff` задаются в секундах, `max_retries` — число
  повторов. Значения по умолчанию — в `reference/config-http.md`.

Адреса можно прочитать из окружения через `JaicpConfig.from_env()`:

| Переменная | Читает | Назначение |
|---|---|---|
| `JAICP_BASE_URL` | `from_env` | базовый URL публичного и веб-API, обязательна |
| `JAICP_WEB_BASE_URL` | `from_env` | отдельный URL веб-контура |
| `JAICP_CHAT_BASE_URL` | `from_env` | отдельный хост Chat API |
| `JAICP_CA_BUNDLE` | `from_env` | путь к PEM-файлу корпоративного CA |
| `JAICP_TOKEN` | код приложения | Bearer-токен публичного API |
| `JAICP_EMAIL`, `JAICP_PASSWORD` | код приложения | учётные данные веб-сессии |

Пробелы и `\r` по краям значений из окружения, а также токена, email и
пароля обрезаются; пустые после обрезки значения отклоняются.

## Авторизация

**Публичный API** (`/api/v1/*`) работает по Bearer-токену:

```python
import os
from jaicp_api_client import BearerAuth

auth = BearerAuth(os.environ["JAICP_TOKEN"])
```

**Веб-контур** (`editorbe`, `restapi`, `integrationadapter`) работает по
сессии: логин по email и паролю, cookie jar и `x-xsrf-token` на изменяющих
запросах. Вход выполняется лениво при первом запросе:

```python
import os
from jaicp_api_client import WebSessionAuth

web_auth = WebSessionAuth(os.environ["JAICP_EMAIL"], os.environ["JAICP_PASSWORD"])
# web_auth.is_authenticated — False до первого запроса и True после входа.
```

Токены, email и пароль не попадают в `repr` объектов авторизации. Для
автоматизации используйте отдельную учётную запись: веб-сессия привязана к
последнему использованному аккаунту. Секретные значения передавайте в
`Secret(...)`: в `repr`/`str` они заменены маской, исходное значение доступно
только через `.reveal()`.

## Первый запрос

Фасад `PublicClient` собирает транспорт публичного контура и сервисы:

```python
import asyncio
import os
from jaicp_api_client import BearerAuth, JaicpConfig, PublicClient

async def main() -> None:
    config = JaicpConfig.from_env()
    async with PublicClient(
        config=config, auth=BearerAuth(os.environ["JAICP_TOKEN"])
    ) as client:
        page = await client.projects.list()
        print(page.paging.total_count)

asyncio.run(main())
```

Клиенты и транспорт поддерживают `async with`: на выходе закрывается
собственный HTTP-клиент. У клиента из `from_transport(transport)` внешний
транспорт не закрывается — им управляет вызывающий код.

Прямой запрос через транспорт:

```python
import asyncio
import os
from jaicp_api_client import BearerAuth, HttpTransport, JaicpConfig

async def main() -> None:
    config = JaicpConfig(base_url="https://<host>")
    auth = BearerAuth(os.environ["JAICP_TOKEN"])
    async with HttpTransport.from_config(config, auth=auth) as transport:
        data = await transport.request_json("GET", "/api/v1/projects")
        print(type(data).__name__)

asyncio.run(main())
```

`request_json` возвращает разобранный JSON, `request` — `httpx.Response`.
Ошибки HTTP и сети переводятся в наследников `JaicpError`; иерархия
описана в главе об ошибках.

## Логи и секреты

Библиотека не настраивает корневой логгер: сообщения не выводятся, пока
приложение не добавит обработчик к логгеру `jaicp_api_client`. Модели скрывают
токены, тексты и содержимое файлов из `repr`/`str`, но `model_dump()` и
`model_dump_json()` раскрывают все поля — не пишите дампы в логи.

`httpx` на уровне `INFO` логирует полный URL запроса. В NLP Direct, Chat API
и тестовом виджете токен передаётся в пути, поэтому поднимите логгер
`httpx` до `WARNING`:

```python
import logging
logging.getLogger("httpx").setLevel(logging.WARNING)
```
