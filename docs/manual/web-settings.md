# Веб-контур: настройки проекта и аккаунты

Веб-сессия открывает недокументированные endpoints (`editorbe`,
`integrationadapter`), которые могут меняться между сборками. Их
инкапсулирует `WebClient`: он ведёт вход, добавляет заголовок
`Product: botadmin` и определяет `accountId`.

```python
import os
from pathlib import Path
from jaicp_api_client import JaicpConfig, Secret, WebClient, WebSessionAuth

async def setup() -> None:
    config = JaicpConfig(base_url="https://<host>")
    auth = WebSessionAuth(os.environ["JAICP_EMAIL"], os.environ["JAICP_PASSWORD"])
    # Явный account_id ускоряет старт; без него аккаунт определяется лениво.
    async with WebClient(config=config, auth=auth, account_id=1) as client:
        await client.envvars.create(
            "demo-project", "API_URL", Secret("https://example.invalid/api"),
            is_exported=True,
        )
        await client.envvars.create("demo-project", "DEBUG", "false")
        await client.envvars.apply("demo-project")
        await client.envvars.update("demo-project", "DEBUG", "true")
        await client.envvars.delete("demo-project", "API_URL")
        envvars = await client.envvars.list("demo-project")

        await client.secrets.create("demo-project", "API_KEY", Secret("<secret>"))
        await client.secrets.update("demo-project", "API_KEY", Secret("<new-secret>"))
        secrets = await client.secrets.list("demo-project")
        await client.secrets.delete("demo-project", "API_KEY")

        content = await client.content.tree("demo-project")
        main = await client.content.read_file("demo-project", "/src/main.sc")
        await client.content.write_file(
            "demo-project", "/src/main.sc", main.content, force=True
        )
        await client.content.push("demo-project", "update scenario")
```

Для тестов и нестандартного HTTP-клиента есть `WebClient.from_transport(transport)`;
он не закрывает переданный транспорт.

## Переменные среды и секреты

- `auto_apply_envvars` по умолчанию `False`: `create`, `update` и `delete`
  меняют черновик, публикует изменения `apply()`. Автоприменение включается
  параметром `WebClient(..., auto_apply_envvars=True)` или `auto_apply=True`
  в конкретном вызове.
- `envvars.update` без `is_exported` сохраняет текущий флаг: платформа
  сбрасывает его в `false`, если поле не передано, поэтому сервис сам читает
  список перед обновлением.
- `secrets.list` возвращает только имена и метаданные (`SecretMetadata`);
  прочитать значение секрета через API нельзя — только перезаписать.
- Значения переменных и секретов принимаются как `Secret` или строка, но
  хранятся в моделях как `Secret` и маскируются в `repr`/`str`.
  `model_dump()` и `model_dump_json()` раскрывают значения — не логируйте
  дампы.

## Резервная копия и содержимое

```python
from pathlib import Path

async def backup_example(client: WebClient) -> None:
    archive = await client.backup.export_project("demo-project")
    await client.backup.export_to_file("demo-project", Path("backup.zip"))
    # Импорт заменяет содержимое проекта; commit=True сразу публикует изменения.
    await client.backup.import_project("demo-project", archive, commit=False)

    tree = await client.content.tree("demo-project")
    print(tree.main_file, [item.name for item in tree.files])
    await client.content.delete_file("demo-project", "/src/old.sc")
```

- Экспортированный ZIP не шифруется и содержит значения переменных с
  `is_exported=True`. Храните архив как секрет.
- `import_project` заменяет проект целиком; по умолчанию `commit=False`,
  чтобы изменения можно было проверить до публикации.
- `content.write_file` отправляет содержимое файла с query `force`,
  `delete_file` удаляет путь, `push` создаёт коммит с сообщением. Пути
  начинаются с `/` и не содержат `..`; сообщение `push` не может быть пустым.
- `content.*` и `backup.*` — недокументированные веб-endpoints, проверены на
  облаке; на on-prem их доступность нужно проверять отдельно.

## Токен NLP Direct

`WebClient.nlp_token` выпускает и отзывает токен для NLP Direct API:

```python
async def nlp_token_example(client: WebClient) -> None:
    token = await client.nlp_token.get("demo-project")
    # create ротирует действующий токен, delete отзывает его.
    token = await client.nlp_token.create("demo-project")
    await client.nlp_token.delete("demo-project")
```

`get` читает существующий токен или выпускает новый. Ротация и отзыв ломают
параллельные CI-задачи, использующие старый токен.

## Аккаунты

`WebClient.accounts` читает доступные пользователю аккаунты и переключает
активный аккаунт веб-сессии:

```python
async def accounts_example(client: WebClient) -> None:
    accounts = await client.accounts.list()
    current = next(item for item in accounts if item.is_current)
    switched = await client.accounts.switch(current.account_id)
    assert switched.is_current
    assert await client.account_id() == current.account_id
```

- `list()` возвращает `Account` в порядке платформы; активный аккаунт
  помечается `is_current=True`. Если активного аккаунта нет в списке,
  добавляется синтезированная запись. Кэш `accountId` при этом обновляется.
- `switch(account_id, product=...)` отправляет
  `POST /api/accountsadmin/c/authorization/select-account` с
  `{"accountId", "product"}`. По умолчанию `product="jaicp"`; для другого
  продукта или инсталляции значение можно переопределить. Возвращается новый
  активный `Account`; если платформа вернула другой аккаунт, поднимается
  `AccountSwitchError`.
- Если `WebClient` создан с явным `account_id`, `switch()` запрещён
  (`ConfigurationError`): иначе сессия и пути сервисов разошлись бы. `list()`
  при этом всё равно показывает активный аккаунт веб-сессии.
- Переключение — только явное действие. Сессия привязана к последнему
  использованному аккаунту, поэтому не запускайте `switch()` параллельно с
  операциями для прежнего аккаунта. Для автоматизации выделите отдельную
  учётную запись.
- Переключение на другой аккаунт на облаке не проверялось: у тестовой
  учётной записи один аккаунт. На on-prem переход тоже требует проверки.

Git-привязка проекта делается публичным API через `ProjectCreate` и
`ChannelCreate` — см. [Проекты и каналы](projects-channels.md). OAuth-интеграции
GitHub и Bitbucket в клиент не входят.
