# jaicp-api-client

Python-клиент и MCP-сервер для платформы [JAICP](https://help.cloud.just-ai.com/jaicp/) (Just AI).

## Что покрывает

- Публичный API платформы `/api/v1/*`: проекты, каналы, чат, отчёты.
- API веб-интерфейса (editorbe, restapi): публикация кода, деплой с автотестами, логи. Без него часть операций платформы недоступна.
- MCP-сервер: те же операции как инструменты для AI-агентов.

Клиент рассчитан на облачную JAICP и на on-prem без доступа в интернет: адрес платформы, CA-бандл, прокси и таймауты настраиваются, телеметрии нет.

## Статус

Pre-alpha (0.0.1): зафиксированы соглашения, реализованы ядро клиента и работа с проектами и каналами (Project API и Channel API). Планы этапов — в `docs/plans/`, принятые решения — в `docs/adr/`.

## Быстрый старт

```python
import os

from jaicp_api_client import (
    BearerAuth,
    HttpTransport,
    JaicpConfig,
    WebSessionAuth,
)

# Адрес и параметры можно задать напрямую, без переменных окружения:
config = JaicpConfig(base_url="https://<host>")
# Или из переменных окружения (необязательно, удобно в CI):
# config = JaicpConfig.from_env()

# Публичный контур: /api/v1/*, Bearer-токен.
bearer = BearerAuth("<token>")
# или из переменных окружения: BearerAuth(os.environ["JAICP_TOKEN"])
async with HttpTransport.from_config(config, contour="public", auth=bearer) as transport:
    data = await transport.request_json("GET", "/api/v1/projects")

# Веб-контур: editorbe/restapi, сессия по email/паролю.
web_auth = WebSessionAuth(os.environ["JAICP_EMAIL"], os.environ["JAICP_PASSWORD"])
async with HttpTransport.from_config(
    config, contour="web", auth=web_auth, default_headers={"Product": "botadmin"}
) as transport:
    await transport.request("GET", "/api/editorbe/...")
```

Транспорт не знает доменов: он возвращает `httpx.Response` или разобранный JSON и маппит статусы в исключения (`AuthenticationError`, `NotFoundError`, `RateLimitError`, `ServerError` и другие наследники `JaicpError`).

## Проекты и каналы

Фасад `PublicClient` собирает транспорт публичного контура и сервисы `projects` и `channels`:

```python
import os

from jaicp_api_client import (
    BearerAuth,
    ChannelCreate,
    ChannelUpdate,
    JaicpConfig,
    ProjectCreate,
    ProjectSettings,
    ProjectSortField,
    ProjectUpdate,
    PublicClient,
    RepositoryReference,
)

async with PublicClient(
    config=JaicpConfig.from_env(),
    auth=BearerAuth(os.environ["JAICP_TOKEN"]),
) as client:
    project = await client.projects.create(
        ProjectCreate(name="demo", project_settings=ProjectSettings(language="ru"))
    )
    project = await client.projects.update(
        project.id, ProjectUpdate(name=project.name, description="описание")
    )
    found = await client.projects.get_by_short_name(project.short_name)
    assert found.id == project.id
    page = await client.projects.list(page=0, size=20, sort_by=ProjectSortField.SHORT_NAME)
    assert page.paging.total_count >= 1
    clone = await client.projects.clone(project.id, "demo-copy")

    channel = await client.channels.create(
        project.id, ChannelCreate(channel_type="CHAT_API", channel_name="demo")
    )
    channel = await client.channels.update(
        channel.id,
        ChannelUpdate(
            is_auto_deploy=True,
            repository_reference=RepositoryReference(type="BRANCH", value="main"),
        ),
    )
    by_bot = await client.channels.get_by_bot_id(channel.bot_id)
    assert by_bot.id == channel.id
    channels = await client.channels.list(project.id)
    assert any(item.id == channel.id for item in channels)

    await client.projects.delete(clone.id)
```

Особенности:

- Сортировка списка проектов выполняется на клиенте в пределах страницы: платформа отвергает серверную сортировку (`sortingField`). Поля — `ProjectSortField.SHORT_NAME`, `NAME`, `LAST_MODIFICATION_TIME`; `descending=True` без `sort_by` — ошибка `ConfigurationError`.
- Канал в ответе содержит секреты (`access_token`, `verify_token`, `application_token`). Они обёрнуты в `Secret`: `repr` и `str` показывают маску, значение доступно только через `.reveal()`. Учтите, что `model_dump()` и `model_dump_json()` раскрывают секреты — не логируйте дампы моделей.
- `custom_data` канала может содержать провайдерские секреты в неописанных ключах; типизирована только секция `chatApi`, остальное лежит в `model_extra`. Модели канала целиком не логируйте.
- `ChannelService.update` читает канал, подставляет обязательные для платформы `accessToken` и `channelName` и отправляет только изменяемые поля; `None` в `channel_name` и `access_token` значит «не менять».
- `ModelDecodeError` возникает, если 2xx-ответ не соответствует модели; сообщение содержит имя модели, путь до поля и тип ошибки, но не значения.
- Для тестов и нестандартного HTTP-клиента используйте `PublicClient.from_transport(transport)` — такой транспорт клиент не закрывает.

## Переменные окружения

Переменные окружения необязательны: библиотека работает и без них — для разовых скриптов задайте `JaicpConfig(base_url=...)` и `BearerAuth(token)` напрямую. Переменные ниже читает только `JaicpConfig.from_env()` и примеры из документации.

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
