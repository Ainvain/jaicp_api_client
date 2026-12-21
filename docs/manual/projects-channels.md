# Проекты и каналы

`PublicClient` собирает транспорт публичного контура (`/api/v1/*`) и сервисы
`projects`, `channels`, `deploy`, `reporter` и `async_events`.

## Проекты

```python
import asyncio
import os
from jaicp_api_client import (
    BearerAuth,
    JaicpConfig,
    ProjectCreate,
    ProjectSettings,
    ProjectSortField,
    ProjectUpdate,
    PublicClient,
)

async def main() -> None:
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
        page = await client.projects.list(
            page=0, size=20, sort_by=ProjectSortField.SHORT_NAME
        )
        clone = await client.projects.clone(project.id, "demo-copy")
        await client.projects.delete(clone.id)

asyncio.run(main())
```

- `list` возвращает `ProjectList` с `projects` и `paging`. Серверная сортировка
  платформой не поддерживается (`sortingField` отклоняется), поэтому
  `sort_by` сортирует проекты на клиенте в пределах страницы. Поля:
  `ProjectSortField.SHORT_NAME`, `NAME`, `LAST_MODIFICATION_TIME`.
  `descending=True` без `sort_by` даёт `ConfigurationError`.
- `create` принимает `ProjectCreate`: обязательное поле — `name`. Через него
  же задаются `project_settings`, шаблон `template`, Git-репозиторий
  `git_repository`, интеграция `git_integration`, `cleanup`,
  `bot_channels_type`, `telephony_params`.
- `ProjectUpdate` требует `name`; остальные поля необязательны. В запрос
  попадают только переданные поля, поэтому непереданные настройки
  сохраняются, а переданное поле или вложенный объект заменяется целиком.
  Передавайте текущее имя, если меняете только описание.
- `get_by_short_name` ищет проект по `short_name`, `get` — по числовому `id`.
- `clone(project_id, name)` создаёт копию; `delete` возвращает удалённый
  `Project`.
- `Project.warnings` содержит предупреждения платформы, например о проблемах
  с доступом к Git-репозиторию (`GITHUB_WRONG_ACCOUNT_TOKEN`).

Пример проекта из Git-репозитория:

```python
from jaicp_api_client import BearerAuth, JaicpConfig, ProjectCreate, PublicClient
from jaicp_api_client.models import GitRepositoryConnection, ProjectTemplate

async def create_from_git() -> None:
    async with PublicClient(
        config=JaicpConfig.from_env(),
        auth=BearerAuth(os.environ["JAICP_TOKEN"]),
    ) as client:
        await client.projects.create(
            ProjectCreate(
                name="git-demo",
                git_repository=GitRepositoryConnection(
                    url="https://<git-host>/team/bot.git",
                    login="<git-login>",
                    password="<password>",
                    auth_type="<auth-type>",
                ),
                template=ProjectTemplate(name="empty"),
            )
        )
```

OAuth-интеграции GitHub и Bitbucket в клиент не входят.

## Каналы

```python
from jaicp_api_client import (
    ChannelCreate,
    ChannelUpdate,
    PublicClient,
    RepositoryReference,
)

async def channels_example(client: PublicClient, project_id: int) -> None:
    channel = await client.channels.create(
        project_id, ChannelCreate(channel_type="CHAT_API", channel_name="demo")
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
    channels = await client.channels.list(project_id)
    assert any(item.id == channel.id for item in channels)
```

- `ChannelCreate` требует `channel_type` и принимает `channel_name`,
  `access_token`, `repository_reference`, `is_auto_deploy`,
  `operator_channel_id`, `chat_widget_params`, `telephony_params`,
  `custom_data`, `jaicf_channel_id`. Типы каналов, известные клиенту, — в
  константе `KNOWN_CHANNEL_TYPES`.
- `ChannelUpdate` необязателен целиком. `None` в `channel_name` и
  `access_token` означает «не менять»: сервис сам читает текущий канал и
  подставляет обязательные для платформы поля, отправляя только изменяемые.
- `repository_reference` привязывает канал к ветке репозитория:
  `RepositoryReference(type="BRANCH", value="main")`; с `is_auto_deploy=True`
  платформа публикует бота при push в эту ветку.
- `ChannelService.get` читает канал по `id`, `get_by_bot_id` — по `bot_id`,
  `list(project_id)` возвращает все каналы проекта, `delete(channel_id)`
  удаляет канал.

## Секреты в ответах

`Channel` содержит `access_token`, `verify_token` и `application_token` в
обёртке `Secret`: в `repr` и `str` модели они заменены маской, значение
доступно только через `.reveal()`. `custom_data` может содержать
неописанные провайдерские ключи (`model_extra`), поэтому не логируйте модели
канала целиком. `model_dump()` и `model_dump_json()` тоже раскрывают секреты.

Ошибка `ModelDecodeError` возникает, когда 2xx-ответ не совпал с моделью.
Сообщение содержит имя модели, путь до поля и тип ошибки, но не значения.

Для нестандартного HTTP-клиента или тестов используйте
`PublicClient.from_transport(transport)` — такой транспорт клиент не
закрывает.

Методы сервисов и поля моделей перечислены в справочнике `reference/`.
