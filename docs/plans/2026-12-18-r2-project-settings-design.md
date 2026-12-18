# R2. Настройки проекта: переменные среды, секреты, экспорт/импорт, Git — дизайн

- Статус: approved
- Дата: 2026-12-18
- Ревьювер: plans-reviewer
- Вердикт: approved (ревизия 2, 2026-12-18)
- Ревизия: 2 (учтены замечания первого ревью и minor второго)

## Цель

Дать клиенту управление переменными среды и секретами проекта через веб-сессию, резервное копирование проекта архивом (экспорт и импорт) и Git-сценарий через публичный API: создание проекта с внешним репозиторием, чтение состояния репозитория и предупреждений, привязка канала к ветке.

## Границы (что не входит)

- OAuth-интеграции GitHub/Bitbucket и веб-поиск/создание репозиториев через `integrationadapter` — требуют браузерного входа и реального GitHub-приложения аккаунта.
- Показ значений секретов (`reveal-secrets`, `reveal-secrets-batch`): клиент работает только с именами и метаданными.
- Публикация и логи — этапы R4–R5; выбор аккаунта и список аккаунтов — этап R7.
- Управление пользователями, ролями и приглашениями.

## Проверенные факты

Получены на облачном инстансе 2026-12-18 веб-сессией, записаны в `docs/knowledge/web-api.md`:

- `accountId` доступен из `GET /api/accountsadmin/c/authorization/check-authorized` (`userData.accountId`, список — `userData.accounts[].accountId`).
- В путях `editorbe` и `integrationadapter` в сегменте проекта принимается `shortName`.
- Переменные среды: `GET/POST/PUT/DELETE /api/editorbe/accounts/{accountId}/projects/{shortName}/envvars[/{name}]`, тело `{"envVarValue": "...", "isExported": true|false}`, `PUT .../envvars/apply` публикует изменения. Список возвращает `envVarName`, `envVarValue` открытым текстом, `creationDate`/`updateDate` (мс), `lastUserId`, `exported`, `published`, `toDelete`. `DELETE` помечает `toDelete: true` до `apply`.
- Секреты: `GET/POST/PUT/DELETE /api/integrationadapter/v1/accounts/{accountId}/projects/{shortName}/secrets[/{name}]`, тело `{"secretValue": "..."}`; список — только метаданные (`secretName`, даты, `lastUserId`, `accountId`, `projectId`); удаление сразу убирает секрет.
- Экспорт: `GET /api/editorbe/accounts/{accountId}/projects/{shortName}/content/export` возвращает zip (`application/octet-stream`) только при `Accept: */*` или `application/octet-stream`; с `Accept: application/json` — 406. В архиве `descriptor.json` (`contentDirectory`, `environmentVariables` — только `isExported: true`) и `project/` с файлами.
- Импорт: `POST /api/editorbe/accounts/{accountId}/projects/{shortName}/content/import?commit={bool}` multipart с полем `file`; ответ `{}`; переменные из `descriptor.json` появляются с `exported: true`, `published: true`.
- Мутирующие веб-запросы требуют `Product: botadmin` и `x-xsrf-token` (обеспечивает `WebSessionAuth` и заголовки по умолчанию).
- `GET .../envvars` и `GET .../secrets` возвращают JSON-массив (не конверт). `envvars`: `creationDate`/`updateDate` — целое число epoch-мс, `projectId`/`lastUserId` — строки, `accountId` — int. `secrets`: `creationDate`/`updateDate` — ISO-8601-строка, `projectId`/`lastUserId` — строки, `accountId` — int.
- `PUT .../envvars/{name}` без поля `isExported` сбрасывает `exported` в `false`; клиент обязан сохранять текущий флаг.

## Варианты и выбор

**Где живут веб-endpoints.** Нестабильные endpoints изолируются в отдельном пакете `web/` и помечаются в docstring и README как недокументированные; публичный API расширяется только фасадом `WebClient` и моделями. `PublicClient` не смешивается с веб-сессией: два контура остаются раздельными, как в R0.

**Фасад `WebClient`.** По решению R0 веб-контур получает свой фасад. Он требует `WebSessionAuth`, сам добавляет `Product: botadmin`, создаёт транспорт с ретраями и таймаутами из `JaicpConfig` и даёт сервисы `envvars`, `secrets`, `backup`. `from_transport` нужен для тестов и внешнего HTTP-клиента.

**`accountId`.** Определяется лениво из `check-authorized` и кэшируется; явный `account_id` в конструкторе перекрывает автоопределение. Полный выбор аккаунта (R7) не делается, но ручной override уже позволяет работать с другим аккаунтом.

**`auto_apply` переменных среды.** Платформа хранит черновик и публикует изменения только после `PUT /envvars/apply`. По умолчанию `auto_apply_envvars=False`: мутации не отправляют скрытых дополнительных запросов, вызывающий код сам решает, когда публиковать (батч из нескольких переменных — один `apply()`). Флаг `auto_apply_envvars=True` в конструкторе или `auto_apply=True` в вызове включает автоприменение после каждой мутации.

**Секреты — только метаданные.** `list` возвращает имена и метаданные; значения не читаются и не возвращаются. Запись и ротация — `create`/`update`, удаление — `delete`.

**Git через публичный API.** Отдельного сервиса нет: `ProjectCreate.git_repository`/`git_integration` уже описаны в R1, `Project.repository` и `Project.warnings` читаются из ответа, привязка канала к ветке — `ChannelCreate/ChannelUpdate.repository_reference`. R2 добавляет тесты сериализации Git-полей и документацию сценария.

**Импорт архива.** `import_project` принимает `bytes` или `Path`, шлёт `multipart/form-data` с полем `file`, `commit` по умолчанию `False` (менее разрушительное поведение; эффект `commit` на Git-проектах не проверялся). Для multipart транспорт R0 дополняется необязательным параметром `files`.

**Сохранение `isExported` при обновлении.** Платформа сбрасывает флаг, если поле не передано (проверено). Поэтому `EnvVarsService.update` при `is_exported=None` читает список переменных проекта, берёт текущее значение `exported` и отправляет его; если переменной нет — `NotFoundError` до `PUT`.

**Общие проверки аргументов.** Приватные хелперы валидации id и сегментов пути выносятся в `src/jaicp_api_client/validation.py` (`validate_positive_id`, `validate_path_segment`); их используют и сервисы R1 (`projects.py`, `channels.py`), и новые веб-сервисы. Публичный API R1 не меняется.

## Влияние на публичный API

- Новые экспорты `jaicp_api_client`: `WebClient`, `EnvVarsService`, `SecretsService`, `ProjectBackupService`, `EnvVar`, `SecretMetadata`, `AccountResolver`.
- `HttpTransport.request`/`request_json` получают необязательный параметр `files: Mapping[str, tuple[str, bytes, str]] | None = None` (multipart): ключ — имя поля формы, значение — `(filename, content, content_type)`. Одновременная передача `json` и `files` → `ConfigurationError`; при 401-повторе и ретраях запрос пересобирается с теми же `files`; при `files=None` поведение прежнее. `request_json` с `files` разбирает JSON-ответ как обычно.
- `errors`/`validation`: новый приватный модуль `validation.py` с общими проверками (без публичных имён).
- Пакет `jaicp_api_client.web` помечается как обёртка над недокументированными веб-endpoints.
- Зависимостей не добавляется; версия остаётся `0.0.1`; записи — в `[Unreleased]` `CHANGELOG.md`, раздел — в `README.md`.

## Архитектура

```
src/jaicp_api_client/
    http/transport.py       # аддитивно: параметр files для multipart
    validation.py           # общие проверки id и сегментов пути (приватный модуль)
    web/
        __init__.py         # реэкспорт web-моделей и сервисов
        models.py           # EnvVar, SecretMetadata, AuthorizedSession (частичная модель check-authorized)
        account.py          # AccountResolver
        envvars.py          # EnvVarsService
        secrets.py          # SecretsService
        backup.py           # ProjectBackupService
        client.py           # WebClient
    client.py               # PublicClient остаётся как есть
    __init__.py             # публичные экспорты R2
```

Сервисы принимают `HttpTransport` контура `web` и `AccountResolver`. Пути строятся из `accountId` и `quote(project_short_name, safe="")`/`quote(name, safe="")`. Транспорт не знает доменов; таймауты и ретраи — из `JaicpConfig`.

## Интерфейсы

### Модели

- `EnvVar`: `account_id: int`, `project_id: str`, `env_var_name: str`, `env_var_value: Secret`, `creation_date: datetime`, `update_date: datetime`, `last_user_id: str`, `exported: bool`, `published: bool`, `to_delete: bool`. Платформа присылает даты целым числом epoch-мс; `field_validator` переводит их в `datetime` UTC (`datetime.fromtimestamp(ms / 1000, tz=UTC)`), нечисловое значение → ошибка валидации → `ModelDecodeError`.
- `SecretMetadata`: `account_id: int`, `project_id: str`, `secret_name: str`, `creation_date: datetime`, `update_date: datetime`, `last_user_id: str`. Даты приходят ISO-8601-строкой; pydantic разбирает её сам, `field_validator` достраивает UTC, если смещение не указано.
- `AuthorizedSession` (частичная модель для `check-authorized`): `user_data: UserData` с `account_id: int`; `accounts: list[AccountRef] = Field(default_factory=list)` (`AccountRef.account_id: int`); `extra="allow"`.
- Для списочных ответов в `models/base.py` добавляется хелпер `parse_list_into(model_cls, data) -> list[T]`: ожидает JSON-массив, при не-массиве — `ModelDecodeError(model=f"list[{model_cls.__name__}]", field_path=None)`, при ошибке элемента — путь вида `[i].field`. `parse_into` для объектов не меняется.

### Сервисы

```python
class AccountResolver:
    def __init__(self, transport: HttpTransport, *, account_id: int | None = None) -> None: ...
    async def resolve(self) -> int: ...

class EnvVarsService:
    def __init__(self, transport: HttpTransport, account: AccountResolver,
                 *, auto_apply: bool = False) -> None: ...
    async def list(self, project_short_name: str) -> list[EnvVar]: ...
    async def create(self, project_short_name: str, name: str, value: Secret | str, *,
                     is_exported: bool = False, auto_apply: bool | None = None) -> None: ...
    async def update(self, project_short_name: str, name: str, value: Secret | str, *,
                     is_exported: bool | None = None, auto_apply: bool | None = None) -> None: ...
    # is_exported=None: читает текущий список и сохраняет прежний exported; нет переменной → NotFoundError
    async def delete(self, project_short_name: str, name: str, *,
                     auto_apply: bool | None = None) -> None: ...
    async def apply(self, project_short_name: str) -> None: ...

class SecretsService:
    def __init__(self, transport: HttpTransport, account: AccountResolver) -> None: ...
    async def list(self, project_short_name: str) -> list[SecretMetadata]: ...
    async def create(self, project_short_name: str, name: str, value: Secret | str) -> None: ...
    async def update(self, project_short_name: str, name: str, value: Secret | str) -> None: ...
    async def delete(self, project_short_name: str, name: str) -> None: ...

class ProjectBackupService:
    def __init__(self, transport: HttpTransport, account: AccountResolver) -> None: ...
    async def export_project(self, project_short_name: str) -> bytes: ...
    async def export_to_file(self, project_short_name: str, path: Path) -> Path: ...
    async def import_project(self, project_short_name: str, archive: bytes | Path, *,
                             commit: bool = False) -> None: ...
```

- `auto_apply` в методе перекрывает значение сервиса; при `True` после `POST`/`PUT`/`DELETE` переменной вызывается `PUT /envvars/apply`.
- `update` переменной: если `is_exported` задан — шлёт его; если `None` — предварительно читает `GET .../envvars`, находит переменную (нет → `NotFoundError`) и шлёт её текущее `exported`. `create` всегда шлёт `isExported` (`False` по умолчанию).
- `value` в `EnvVarsService`/`SecretsService` принимает `Secret` или `str`; в тело уходит `envVarValue`/`secretValue` строкой.
- `export_project` шлёт `Accept: application/octet-stream` и возвращает `bytes`; `export_to_file` пишет файл и возвращает путь.
- `import_project`: поле формы `file`, имя части — `project.zip` для `bytes` и `archive.name` для `Path`, MIME-тип `application/zip`; параметр запроса `commit` — строка `"true"` или `"false"`.

### Фасад

```python
class WebClient:
    def __init__(self, *, config: JaicpConfig, auth: WebSessionAuth,
                 account_id: int | None = None,
                 auto_apply_envvars: bool = False) -> None: ...
    @classmethod
    def from_transport(cls, transport: HttpTransport, *, account_id: int | None = None,
                       auto_apply_envvars: bool = False) -> WebClient: ...
    envvars: EnvVarsService
    secrets: SecretsService
    backup: ProjectBackupService
    async def account_id(self) -> int: ...
    async def aclose(self) -> None: ...   # закрывает транспорт, только если создал его сам
    async def __aenter__(self) -> WebClient: ...
    async def __aexit__(self, *exc: object) -> None: ...
```

`WebClient.__init__` создаёт транспорт `web` с `auth` и `default_headers={"Product": "botadmin"}`; не-`WebSessionAuth` → `ConfigurationError`.

## Ошибки и граничные случаи

- Ошибки платформы пробрасываются через иерархию ядра; 400 `editorbe.envvar.env_var_already_exists` остаётся `ApiError` с телом в `body`.
- До запроса проверяются: пустые `project_short_name`, `name`, `value` → `ConfigurationError`; сегменты пути: непустые, не `.`/`..`, без `/` и `\`, кодируются `quote(..., safe="")`; `account_id <= 0` → `ConfigurationError` в `AccountResolver`; в `import_project` отсутствующий файл `Path` → `ConfigurationError` до запроса. `export_to_file` пишет через `Path.write_bytes`, ошибки ОС (`OSError`) пробрасываются как есть.
- `AccountResolver.resolve` выполняет `check-authorized` один раз: параллельные вызовы ждут `asyncio.Lock`, успешный результат кэшируется, ошибка сбрасывает состояние и может быть повторена.
- `check-authorized` без `userData.accountId` или неверной формы → `ModelDecodeError`.
- `WebClient.from_transport` не закрывает внешний транспорт; `aclose` закрывает только собственный.
- `Secret` в `EnvVar.env_var_value` маскируется в `repr`/`str`; значения не логируются; `ApiError.body` может содержать тело ответа платформы и не логируется (документируется).
- Импорт заменяет содержимое проекта — предупреждение в docstring и README.

## Тестирование

Unit (через `HttpTransport` с `httpx.MockTransport`, синтетические данные):

- `EnvVarsService`: список и разбор `EnvVar` (миллисекунды → `datetime`, значение — `Secret`), `create`/`update`/`delete` с `auto_apply=False` (нет `apply`), `auto_apply=True` и переопределением в вызове, `is_exported` в теле, кодирование имён, валидация аргументов, ошибки 400/404/500.
- `SecretsService`: список метаданных, `create`/`update`/`delete`, тело `secretValue`, отсутствие значений в `repr` моделей и логах, валидация.
- `ProjectBackupService`: `Accept`-заголовок экспорта и возврат байтов, запись файла, multipart-запрос импорта (заголовок `multipart/form-data`, поле `file`, query `commit`), путь к файлу как источник архива, ошибки.
- `AccountResolver`: ленивый запрос, кэш, явный override, сбой с возможностью повтора, параллельные вызовы без дублирования запроса, ошибка формы ответа, `account_id <= 0` → `ConfigurationError`.
- `parse_list_into` и `ModelDecodeError` для массивов: не-массив, ошибка элемента с путём `[i].field`.
- `EnvVarsService.update` с `is_exported=None` сохраняет текущий флаг (два запроса: GET и PUT) и даёт `NotFoundError`, если переменной нет; `SecretMetadata` разбирает ISO-дату, `EnvVar` — epoch-мс.
- `WebClient`: требования к `auth`, `Product: botadmin`, сервисы, `from_transport`/`aclose`, дефолт `auto_apply_envvars=False`.
- `HttpTransport`: параметр `files` (multipart) и сохранение прежнего поведения при `None`: `Content-Type` начинается с `multipart/form-data; boundary=`, тело содержит имя поля, filename, content-type и байты; `json` вместе с `files` → `ConfigurationError`; повтор после 401 пересобирает multipart-запрос.
- Git: `ProjectCreate` с `git_repository`/`git_integration` сериализует `gitRepository`/`gitIntegration`, пароль — `Secret`; `Project.warnings` и `repository` читаются.
- Экспорт публичных имён в `test_package.py`.

E2E (облачный инстанс, временный проект `e2e-r2-`; нужны `JAICP_BASE_URL`, `JAICP_TOKEN`, `JAICP_EMAIL`, `JAICP_PASSWORD`, отдельная тестовая учётная запись; тест сам создаёт внешний `httpx.AsyncClient`, транспорт `HttpTransport.from_config(config, contour="web", auth=web_auth, default_headers={"Product": "botadmin"}, client=client)` и `WebClient.from_transport(transport)`; в `finally` — удаление проектов, `logout` сессии и закрытие внешнего `httpx.AsyncClient`):

- envvars: создать с `is_exported=True` и `auto_apply=False` — проверить `published=False`; `apply()` — `published=True`; `update` без `is_exported` — значение изменилось, `exported` осталось `True`; `auto_apply=True` при обновлении; `delete` с `auto_apply=True` — переменная исчезает.
- secrets: создать, получить метаданные, ротировать, удалить; проверить, что значение не выводится.
- backup: экспортировать проект с экспортируемой переменной, проверить zip (`descriptor.json` содержит переменную), импортировать в новый проект с `commit=False`, проверить переменную и файлы.
- Git E2E без реального репозитория не делается (нужен тестовый репозиторий и токен) — Git проверяется unit-тестами и документацией, отмечается в отчёте.

## Риски

- **Нестабильность веб-endpoints**: изолированы в `web/`, помечены как недокументированные; при изменении правится один пакет.
- **Изменение транспорта R0**: параметр `files` аддитивен, покрыт тестами; существующие вызовы не меняются.
- **Секреты и значения переменных**: значения маскируются моделями и не попадают в `repr`/`str`, но `model_dump()`/`model_dump_json()` раскрывают `Secret` (документировано ещё в R1); сырое тело ошибок платформы может содержать значения — `body` не логируется. Экспортированный zip-архив не шифруется и содержит значения переменных с `isExported: true` — хранить как секрет.
- **Импорт разрушителен**: заменяет содержимое проекта; `commit=False` по умолчанию, предупреждение в документации; E2E импортирует только в отдельный временный проект.
- **Git через публичный API не проверен на реальном репозитории**: покрыт unit-тестами сериализации и документацией; E2E-проба требует тестовый репозиторий и токен.
- **Сессия привязана к последнему аккаунту**: автоопределение `accountId` отражает текущую сессию; для автоматизации нужна отдельная учётная запись (R7).

## Критерии успеха

- Переменные среды и секреты создаются, изменяются и удаляются на тестовом проекте; значения не попадают в `repr`, логи и вывод тестов.
- Экспорт скачивается как zip и импортируется обратно в новый проект с переменной среды.
- Unit-тесты покрывают сервисы, фасад, резолвер, multipart и Git-сериализацию; E2E-сценарии envvars, secrets и backup проходят на облачном инстансе и убирают за собой проекты; Git проверен unit-тестами и документацией.
- `ruff format`, `ruff check`, `mypy`, `pytest -m "not e2e"` и `pre-commit` зелёные; README, CHANGELOG и `docs/knowledge/` обновлены.
