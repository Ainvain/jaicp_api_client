# R4. Проверка и публикация: деплой в канал, Async API, загрузка кода — дизайн

- Статус: approved
- Дата: 2026-12-19
- Ревьювер: ревьювер планов (субагент)
- Вердикт: approved (2026-12-19, ревизия 4)
- Ревизия: 5 (уточнение после E2E: `timeout=0` не отдаёт события; ожидание использует long polling с `timeout >= 1`)
- Ветка: `feat/r4-deploy` (планируется; правки на месте, в корне репозитория)
- Базовая ветка: `main`

## Цель

Замкнуть CI-цикл публикацией бота в канал через публичный `Channel API` с
асинхронным отслеживанием статуса через `Async API`, типизированными ошибками
публикации (синтаксис, провал автотестов, ошибка платформы) и загрузкой кода
локального проекта через недокументированный веб-API. Второй путь CI — проект
во внешнем Git — уже поддержан моделями R1/R2 и описывается в документации
сценария.

## Границы (что не входит)

- Линтер/эндпоинт `/validate`: по roadmap линтер доступен только в редакторе и
  не является публичным API; клиент его не вызывает.
- Публикация через `POST /restapi/botconfig/{channelId}/publish` и чтение
  `/restapi/botconfig/{channelId}/history`: основной контур R4 — публичный
  async deploy + Async API; веб-история остаётся вне клиента.
- Сборка zip из локальной папки и smart-sync/инкрементальная синхронизация:
  для архива используется уже существующий `ProjectBackupService.import_project`
  (R2), для локальных правок — файловые операции `content` и `content/push`.
- Логи (R5), отчёты (R6), выбор аккаунта (R7), чат (R8), MCP (R9).
- Новые runtime-зависимости; версия остаётся `0.0.1`.

## Проверенные факты

Проверено на облачном инстансе 2026-12-19 (временный проект, тестовый канал
`CHAT_API`, веб-сессия с `Product: botadmin`); сырые ответы с идентификаторами
остались вне репозитория.

### Публичная публикация (Channel API + Async API, Bearer)

- `POST /api/v1/async/bot-channels/deploy` — тело `DeployBotChannelDto`:
  `projectShortName`, `botId`, `forceDeploy`, `skipNotifications`, `skipTests`,
  `runTestsInBackground`; обязательны `projectShortName` и `botId`, остальные
  булевы со значением по умолчанию `false`. Ответ `200` с пустым телом и
  заголовками `z-request-id` (UUID), `z-is-ok`, `z-is-async-request`,
  `z-request-time`, `z-response-time`. `requestId` в теле ответа отсутствует. — проверено
- `GET /api/v1/async/events?requestId=<uuid>&timeout=<секунды>&startTime=<epoch-мс>` — long polling;
  `timeout` измеряется в секундах (в пробах `1` → ~1.4 с, `3` → ~3.1 с);
  `timeout=0` возвращает ответ сразу (~0.3 с, `{"response": []}`), но не отдаёт
  даже готовые события: при готовом событии пять опросов с `timeout=0` вернули
  `[]`, а следующий с `timeout=1` — событие; для получения событий нужен
  `timeout >= 1`. Ответ
  `{"response": [...]}`; платформа может прислать `response` как JSON-строку
  (например `"[]"`), поэтому разбор принимает и массив, и строку с JSON-массивом. — проверено
- Элемент ответа Async API: `isOk: bool`, `requestId: str`, `isAsync: bool`,
  `requestTime`, `responseTime`, `payload`, `error`. Время в `requestTime`/
  `responseTime` — строка `YYYY-MM-DD HH:MM:SS.mmm` без смещения. В успешном
  async-ответе деплоя `isOk: true`, `error: null`. — проверено
- Форма непустого `error` на облаке не проверялась. По спецификации Async API
  (`docs/knowledge/public-api.md`, спецификация `async-api`) `error` — объект
  `ErrorDto` с полями `error`, `message`, `args`. — требует проверки; модель
  `AsyncEvent` разбирает `error` защитно (объект или строка, все ключи необязательны).
- `payload` деплоя: `botId`, `taskId` (число — id записи истории деплоя),
  `userId`, `userLogin`, `status`, `refType`, `refValue`, `revisionComment`,
  `revisionHash`, `startDate`/`finishDate` (epoch-мс), `output`. Статусы в
  `payload.status`: `ok`, `deployFailed` (ошибка сборки/парсера), `testFailed`
  (провал автотестов). — проверено
- При `skipTests=true` публикация возвращает `status: "ok"`; при
  `skipTests=false` без включённых тестов в `output` встречается
  `No tests to run (check your chatbot config)`, статус `ok`. — проверено
- Синтаксическая ошибка: `isOk: true`, `payload.status: "deployFailed"`,
  `payload.output` содержит строки вида `src/main.sc:1:1 <сообщение>` и
  завершается `DEPLOY FAILED!`. — проверено
- Провал автотестов: `isOk: true`, `payload.status: "testFailed"`,
  `payload.output` содержит строки вида `test.xml ->`, затем
  `Error in test-case '<id>' at line <n>: <сообщение>`, итог
  `FAILED. <k> errors over <n> test cases. ...` и `DEPLOY FAILED.`. — проверено
- В пробе тестов `/chatbot.yaml` заменён блок `tests:\n    exclude:\n        - '*.xml'`
  на `tests:\n    exclude: []`, а в `/test/test.xml` записан падающий тест
  `<test><test-case id="fail"><q>/start</q><a state="/NoSuchState"/></test-case></test>`;
  после `content/push` и `deploy(skip_tests=false)` событие вернуло
  `status: "testFailed"`. — проверено
- Флаг `runTestsInBackground=true` с `skipTests=false` принимается, но при
  падающих тестах результат async-события нестабилен: в разных запусках одного
  сценария возвращались и `status: "testFailed"`, и `status: "ok"` (деплой
  завершается до фоновых тестов). Для гарантированного `DeployTestsFailedError`
  используется режим «сначала тесты» (`skip_tests=False,
  run_tests_in_background=False`); в фоновом режиме ошибки тестов могут быть
  доступны только позже/в истории, что в R4 не гарантируется. — проверено (облако)

### Шаблон проекта и загрузка кода локального проекта (веб-сессия, editorbe)

- Создание проекта в облаке сейчас не создаёт автоматически канал:
  `ChannelService.list(project.id)` после `ProjectCreate(name=...)` вернул `[]`;
  канал `CHAT_API` создаётся через `ChannelService.create`. В `docs/knowledge/public-api.md`
  устаревший факт об автоматическом канале должен быть исправлен. — проверено
- Новый проект (шаблон по умолчанию) содержит файлы `/chatbot.yaml`,
  `/src/entryPoint.sc`, `/src/main.sc` (`theme: /`), `/src/params.yaml`,
  `/test/test.xml` (пустой `<test><test-case></test-case></test>`). В
  `/chatbot.yaml` по умолчанию задано `tests:\n    exclude:\n        - '*.xml'`,
  поэтому автотесты не запускаются, пока исключение не убрано. — проверено
- `GET /api/editorbe/accounts/{accountId}/projects/{shortName}/content/tree` →
  `{"mainFile", "files": [{"name", "lastModified", "hasLocalChanges"}], "dependencies", "systemDependencies"}`;
  `lastModified` — epoch-мс; `dependencies`/`systemDependencies` — массивы файлов
  той же формы (в пробе `dependencies: []`, `systemDependencies` — файлы с
  `name`, `lastModified`, `hasLocalChanges`; лишние поля сохраняются). — проверено
- `GET /api/editorbe/accounts/{accountId}/projects/{shortName}/content/file?file={path}` —
  JSON `{"name", "lastModified", "content"}`; `file` обязан начинаться с `/` (иначе
  400 `editorbe.validation.file_path_slash`). — проверено
- `POST .../content/file?file={path}&force={bool}` — JSON-тело
  `{"name": "<path>", "lastModified"?: <epoch-мс>, "content": "<строка>"}`;
  ответ 200 с `{"name", "lastModified", "content"}`; `lastModified` можно опустить. — проверено
- `DELETE .../content/file?file={path}` → 200 `{}`; `POST .../content/push` с
  телом `{"commitMessage": "<сообщение>"}` → 200 `{}`. — проверено

## Варианты и выбор

1. **Один блокирующий `deploy()` или явные `deploy()` + `wait_for_deploy()`.**
   Выбраны явные `deploy(request) -> DeployHandle` и
   `wait_for_deploy(request_id, timeout, poll_interval) -> DeploymentResult`:
   запуск и ожидание разделены, как в R3 (`train` + `wait_for_training`), поэтому
   вызывающий код сам решает, когда и с каким таймаутом ждать; тесты ожидания
   не спят реальное время (инжектируемые `sleep`/`monotonic`). Блокирующий
   convenience-метод не добавляется (YAGNI).
2. **Ожидание через long polling с инжектируемыми часами.**
   `GET /api/v1/async/events` — long polling; `timeout=0` не отдаёт готовые
   события, поэтому `wait_for_deploy` использует
   `get_events(request_id=..., timeout=max(1, ceil(min(poll_interval, remaining))))`
   (секунды, минимум 1 из-за ограничения API) с инжектируемыми `sleep`/`monotonic`:
   после пустого ответа проверяется `remaining <= 0`, затем пауза
   `min(max(0, poll_interval - elapsed), remaining)` (в реальном long polling
   пауза не удваивается, в unit-тестах fake sleep двигает часы).
3. **Async API как отдельный сервис или спрятать внутри DeployService.**
   Выбран отдельный `AsyncEventService` (`PublicClient.async_events`), потому что
   тот же `GET /api/v1/async/events` понадобится в R6 (отчёты); `DeployService`
   использует его для опроса. Публичный API сервиса — `get_events(...)`.
4. **Загрузка кода: минимальный `content`-сервис vs полный smart-sync/zip-билдер.**
   Выбран минимальный `ProjectContentService` в `WebClient.content`:
   `tree`, `read_file`, `write_file`, `delete_file`, `push`. Для загрузки целого
   архива используется существующий `backup.import_project` (R2), для локальных
   правок — файловые операции и `push`. Zip-билдер и инкрементальная синхронизация
   не входят в R4 (YAGNI, отдельный возможный этап).
5. **Разбор ошибок публикации.** Платформа сообщает об ошибке деплоя не HTTP-статусом
   (ответ запуска всегда 200), а полем `payload.status` и текстом `output`.
   Клиент классифицирует `deployFailed` → `DeploySyntaxError` (структурированные
   `issues`, если строки соответствуют формату `file:line:col message`),
   `testFailed` → `DeployTestsFailedError` (структурированные `test_errors` по
   строкам `Error in test-case ... at line ...`), `isOk=false`/любой `error is not None`/
   отсутствующий или не-dict `payload`/неизвестный статус → `DeployPlatformError`
   (`payload`-словарь, не прошедший `DeploymentResult`, → `ModelDecodeError`),
   истечение `timeout` → `DeployTimeoutError`. Сырой `output`, `payload` и
   `userLogin` доступны для диагностики, но не попадают в `str`/`repr` исключений
   и моделей (см. «Безопасность данных»).
6. **Даты.** Для новых моделей добавляется общий помощник
   `epoch_ms_to_datetime` в `models/base.py` (epoch-мс → UTC `datetime`, `0`/отсутствие
   → `None`; aware `datetime` возвращается как есть, naive `datetime` получает
   UTC, `bool` и нечисловые значения отклоняются). На него переводится приватный
   `_epoch_ms_to_datetime` из `nlp/models.py` без изменения поведения R3
   (naive-дата получает UTC, как раньше; тесты R3 остаются зелёными).
   `web/models.py` R2 не меняется: `EnvVar` требует обязательный `datetime` и
   трактует `0` как epoch, это иной контракт; `SecretMetadata._ensure_utc` также
   остаётся на месте.
7. **Документация знаний.** Детальные факты R4 (deploy, Async API, content,
   шаблон проекта) переносятся в новый `docs/knowledge/deploy.md`. В
   `docs/knowledge/public-api.md` исправляются устаревшие/противоречивые пункты
   (автосоздание канала, `requestId` в теле) и заменяется дублирующий раздел
   Async API ссылкой на `deploy.md`; в `platform.md` раздел «Деплой» дополняется
   ссылкой на `deploy.md` без дублирования фактов.

## Влияние на публичный API

- Новые экспорты `jaicp_api_client`: `AsyncEventService`, `DeployService`,
  `DeployRequest`, `DeployHandle`, `DeploymentResult`, `AsyncEvent`,
  `DeploySyntaxIssue`, `DeployTestError`, `DeployError`, `DeploySyntaxError`,
  `DeployTestsFailedError`, `DeployPlatformError`, `DeployTimeoutError`,
  `ContentTree`, `ContentFileInfo`, `ContentFile`, `ProjectContentService`.
- `PublicClient` получает `async_events: AsyncEventService` и `deploy: DeployService`.
- `WebClient` получает `content: ProjectContentService` (в `jaicp_api_client.web`).
- Реэкспорты: модели деплоя/Async API — в `jaicp_api_client.models` (`models/__init__.py`);
  `AsyncEventService`/`DeployService` — в `jaicp_api_client.services` (`services/__init__.py`);
  `ProjectContentService` и content-модели — в `jaicp_api_client.web` (`web/__init__.py`);
  все перечисленные имена — в корневом `jaicp_api_client.__init__`.
- `validation.py`: новая `validate_file_path`.
- `models/base.py`: внутренний `epoch_ms_to_datetime`; `nlp/models.py` использует его.
- `http/transport.py`: `request`/`request_json` принимают `timeout: float | httpx.Timeout | None`
  (float-поведение прежнее), новый метод `timeout_with_read(read_timeout) -> httpx.Timeout`,
  сохраняющий connect/write/pool из `JaicpConfig` и переопределяющий только read;
  `_validate_request_args` проверяет положительность float и всех фаз `httpx.Timeout`
  (`ConfigurationError`).
- Аддитивные изменения; R0–R3 не переписываются по поведению. Новых зависимостей нет;
  версия остаётся `0.0.1`, записи — в `[Unreleased]` `CHANGELOG.md`.

## Архитектура

```text
src/jaicp_api_client/
    errors.py               # + DeployError и типизированные ошибки публикации
    validation.py           # + validate_file_path
    models/base.py          # + epoch_ms_to_datetime
    http/transport.py       # + timeout: float | httpx.Timeout, timeout_with_read()
    models/deploy.py        # DeployRequest, DeployHandle, DeploymentResult,
                            # AsyncEvent, DeploySyntaxIssue, DeployTestError
    models/__init__.py      # + реэкспорт моделей деплоя
    nlp/models.py           # использует epoch_ms_to_datetime (без смены поведения)
    services/
        __init__.py         # + реэкспорт сервисов R4
        async_events.py     # AsyncEventService (GET /api/v1/async/events)
        deploy.py           # DeployService: launch, wait, парсеры ошибок
    web/
        models.py           # + ContentTree, ContentFileInfo, ContentFile
        content.py          # ProjectContentService
        __init__.py         # + реэкспорт content-сервиса и моделей
        client.py           # + self.content
    client.py               # PublicClient + async_events, deploy
    __init__.py             # публичные экспорты R4
tests/
    unit/test_deploy_models.py, test_async_events.py, test_deploy_service.py,
    test_web_content.py, дополнения test_validation.py, test_client.py,
    test_web_client.py, test_package.py
    e2e/test_r4_e2e.py
README.md                   # раздел «Проверка и публикация»: оба пути CI и примеры
docs/
    knowledge/deploy.md     # проверенные факты публикации, Async API, template и content
    knowledge/public-api.md # исправление устаревших пунктов, ссылка на deploy.md
    knowledge/platform.md   # ссылка на deploy.md в разделе «Деплой»
    knowledge/README.md     # + строка индекса
```

`PublicClient` создаёт транспорт публичного контура (Bearer) и привязывает
`async_events = AsyncEventService(transport)`, `deploy = DeployService(transport)`;
`DeployService` использует `AsyncEventService` для опроса. `WebClient` создаёт
транспорт веб-контура с `Product: botadmin` и привязывает `content` с `AccountResolver`.
Транспорт не знает доменов; повторные запросы/ретраи — как в R0 (POST деплоя не
ретраится).

## Интерфейсы

### Модели деплоя и Async API

```python
class DeployRequest(ApiModel):
    project_short_name: str
    bot_id: str
    force_deploy: bool = False
    skip_notifications: bool = False
    skip_tests: bool = False
    run_tests_in_background: bool = False

class DeployHandle(ApiModel):
    request_id: str

class AsyncEvent(ApiModel):
    is_ok: bool
    request_id: str
    is_async: bool | None = None
    request_time: datetime | None = None   # UTC; строка платформы без смещения
    response_time: datetime | None = None  # считается UTC
    payload: Any = None                    # Any: dict разбирает DeployService; не-dict — platform error
    error: dict[str, Any] | str | None = None

class DeploymentResult(ApiModel):
    bot_id: str | None = None
    task_id: int | None = None
    status: str
    ref_type: str | None = None
    ref_value: str | None = None
    revision_comment: str | None = None
    revision_hash: str | None = None
    start_date: datetime | None = None   # epoch-мс -> UTC
    finish_date: datetime | None = None  # epoch-мс -> UTC
    output: str | None = None            # repr=False, не попадает в __repr__

class DeploySyntaxIssue(ApiModel):
    file: str
    line: int
    column: int
    message: str

class DeployTestError(ApiModel):
    file: str | None = None
    test_case: str
    line: int | None = None
    message: str
```

- `DeployRequest.model_dump(by_alias=True)` даёт все шесть camelCase-полей
  (включая явные `false`).
- `AsyncEvent.request_time`/`response_time`: `field_validator` принимает `None` и
  пустую строку → `None`, иначе разбирает строку (ISO с пробелом/`T`), при
  отсутствии смещения ставит UTC, приводит к UTC; некорректная строка — ошибка
  валидации (`ModelDecodeError`), значения в сообщение не попадают.
- `DeploymentResult` разбирает `startDate`/`finishDate` через
  `epoch_ms_to_datetime` (`0`/отсутствие → `None`, `bool`/строка — ошибка
  валидации); лишние поля (`userId`, `userLogin` и др.) сохраняет в `model_extra`.
  `__repr__` показывает только `bot_id`, `task_id`, `status`, `start_date`,
  `finish_date` (без `output` и `model_extra`), `__str__` возвращает `__repr__`.
- `AsyncEvent` разбирает `error` только как словарь, строку или `None`; иной
  тип — ошибка валидации (`ModelDecodeError`) (форма непустой ошибки на облаке
  не проверена). `__repr__` показывает только `is_ok`, `request_id`,
  `request_time`, `response_time` (без `payload`/`error`), `__str__` возвращает
  `__repr__`.
- `DeploySyntaxIssue`/`DeployTestError` — результат best-effort разбора `output`;
  при несовпадении форматов списки могут быть пустыми, сырой `output` остаётся в
  исключении.

### Content-модели (веб-контур)

```python
class ContentFileInfo(ApiModel):
    name: str
    last_modified: datetime | None = None   # epoch-мс -> UTC, 0/None -> None
    has_local_changes: bool | None = None

class ContentTree(ApiModel):
    main_file: str | None = None
    files: list[ContentFileInfo] = Field(default_factory=list)
    dependencies: list[ContentFileInfo] = Field(default_factory=list)
    system_dependencies: list[ContentFileInfo] = Field(default_factory=list)

class ContentFile(ApiModel):
    name: str
    last_modified: datetime | None = None   # epoch-мс -> UTC, 0/None -> None
    content: str
```

- `ContentTree` требует только объект-ответ; отсутствующие `mainFile`/массивы
  допустимы и дают `None`/`[]`; неизвестные поля (`storageType` и др.) сохраняются
  в `model_extra`.
- `ContentFile.content` обязателен и может быть пустой строкой; `lastModified` —
  число epoch-мс или отсутствие/`0` → `None`, иное → `ModelDecodeError` без значений.

### Ошибки

```python
class DeployError(JaicpError):
    def __init__(self, message: str, *, request_id: str | None = None,
                 task_id: int | None = None, status: str | None = None,
                 output: str | None = None) -> None: ...
    request_id: str | None
    task_id: int | None
    status: str | None
    output: str | None

class DeploySyntaxError(DeployError):
    def __init__(self, message: str, *, request_id: str | None = None,
                 task_id: int | None = None, status: str | None = "deployFailed",
                 output: str | None = None,
                 issues: Sequence[DeploySyntaxIssue] = ()) -> None: ...
    issues: list[DeploySyntaxIssue]

class DeployTestsFailedError(DeployError):
    def __init__(self, message: str, *, request_id: str | None = None,
                 task_id: int | None = None, status: str | None = "testFailed",
                 output: str | None = None,
                 test_errors: Sequence[DeployTestError] = ()) -> None: ...
    test_errors: list[DeployTestError]

class DeployPlatformError(DeployError):
    def __init__(self, message: str, *, request_id: str | None = None,
                 task_id: int | None = None, status: str | None = None,
                 output: str | None = None, error_code: str | None = None,
                 error_message: str | None = None) -> None: ...
    error_code: str | None
    error_message: str | None

class DeployTimeoutError(DeployError):
    def __init__(self, message: str, *, request_id: str | None = None,
                 timeout: float) -> None: ...
    timeout: float
```

- Модели `DeploySyntaxIssue`/`DeployTestError` импортируются в `errors.py` только
  под `TYPE_CHECKING` (как `TrainingStatus`), чтобы не создавать цикл
  `errors -> models.deploy -> models.base -> errors`.
- `issues`/`test_errors` копируются в список (по умолчанию пустые).
- `str(exc)` и `repr(exc)` содержат только общее русское сообщение; `output`,
  `error_message`, `payload`, `userLogin` в них не входят.
- `DeploySyntaxError`/`DeployTestsFailedError` содержат `task_id`, `status`
  (`"deployFailed"`/`"testFailed"`) и `output` как атрибуты.
- `DeployPlatformError` поднимается при `isOk == false`, любом `error is not None`
  (включая `""`/`{}`), `payload` не-словаре/`None` и неизвестном `payload.status`;
  `error_code`/`error_message` берутся из `AsyncEvent.error` (словарь: только
  строковые `error`/`message`, не-строки игнорируются/`None`; строка →
  `error_message` (пустая строка → `None`); иначе `None`).
- `DeployTimeoutError` поднимается по истечении `timeout` ожидания.

### Сервисы

```python
class AsyncEventService:
    def __init__(self, transport: HttpTransport) -> None: ...
    async def get_events(
        self,
        *,
        request_id: str | None = None,  # None допустим; ""/пробелы запрещены
        timeout: int | None = None,     # секунды long polling, int >= 0, не bool
        start_time: int | None = None,  # epoch-мс, int >= 0, не bool
    ) -> list[AsyncEvent]: ...

class DeployService:
    def __init__(
        self,
        transport: HttpTransport,
        *,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None: ...
    async def deploy(self, request: DeployRequest) -> DeployHandle: ...
    async def wait_for_deploy(
        self,
        request_id: str,
        *,
        timeout: float = 300.0,
        poll_interval: float = 1.0,
    ) -> DeploymentResult: ...

class ProjectContentService:
    def __init__(self, transport: HttpTransport, account: AccountResolver) -> None: ...
    async def tree(self, project_short_name: str) -> ContentTree: ...
    async def read_file(self, project_short_name: str, file_path: str) -> ContentFile: ...
    async def write_file(self, project_short_name: str, file_path: str, content: str,
                         *, force: bool = False) -> ContentFile: ...
    async def delete_file(self, project_short_name: str, file_path: str) -> None: ...
    async def push(self, project_short_name: str, message: str) -> None: ...
```

- `AsyncEventService.get_events` шлёт `GET /api/v1/async/events` с query
  `requestId`/`timeout`/`startTime` (только заданные); валидирует типы
  (`bool` для `timeout`/`start_time` отклоняется), неотрицательность, непустой
  `request_id` (если задан). Ответ: объект с ключом `response`; `response` —
  массив или JSON-строка с массивом; отсутствие ключа/`null`/неверный тип/битый
  JSON внутри строки → `ModelDecodeError` без раскрытия сырых значений; элементы
  разбираются `parse_list_into(AsyncEvent, ...)`.
- Связь с HTTP-таймаутом транспорта: если задан `timeout` (секунды long polling),
  `get_events` собирает `self._transport.timeout_with_read(read_timeout=max(
  read_timeout_конфигурации, timeout + 5.0))` и передаёт его в
  `request_json(..., timeout=...)`: read-таймаут не уменьшается ниже настроенного
  и получает запас 5 с на сеть/обработку, а connect/write/pool остаются из
  `JaicpConfig` (раздельные таймауты не перекрываются). При `timeout=None`
  используется обычный таймаут транспорта. Это документируется в docstring/README;
  `wait_for_deploy` передаёт long-poll `timeout >= 1`, поэтому read-таймаут
  не меньше настроенного и покрывает серверное ожидание с запасом.
- `DeployService.deploy` валидирует непустые `project_short_name`/`bot_id`
  (пробельные отклоняются), отправляет POST с `DeployRequest.model_dump(by_alias=True)`
  и берёт `Z-Request-id` из заголовка ответа; отсутствие/пустое значение →
  `ResponseDecodeError` (URL — относительный путь endpoint, как у speller).
- `DeployService.wait_for_deploy`: валидирует непустой `request_id`,
  `timeout > 0`, `poll_interval > 0`; опрашивает `get_events(request_id=...,
  timeout=max(1, ceil(min(poll_interval, remaining))))` с инжектируемыми
  `sleep`/`monotonic`; берёт первое событие с совпадающим `request_id` из ответа
  (события с другим `request_id` игнорируются; остальные события того же ответа
  не обрабатываются). После пустого ответа проверяется
  `remaining = deadline - monotonic()`; при `remaining <= 0` —
  `DeployTimeoutError` до `sleep`; иначе пауза
  `min(max(0, poll_interval - elapsed), remaining)`, где
  `elapsed = monotonic() - started`, и сон только при положительной паузе.
  Классификация события:

  | Состояние события | Результат |
  |---|---|
  | события с нашим `request_id` нет | продолжить опрос (сон до `min(poll_interval, remaining)`) |
  | `isOk == false` | `DeployPlatformError` (поля из `error`, если есть) |
  | `isOk == true` и `error is not None` (включая `""`/`{}`) | `DeployPlatformError` (поля из `error`, если применимо) |
  | `payload` отсутствует/`None`/не словарь | `DeployPlatformError` (payload нечитаем) |
  | `payload` — словарь, не проходит `DeploymentResult` | `ModelDecodeError` |
  | `status == "ok"` | вернуть `DeploymentResult` |
  | `status == "deployFailed"` | `DeploySyntaxError` (`issues` из `output`) |
  | `status == "testFailed"` | `DeployTestsFailedError` (`test_errors` из `output`) |
  | иной `status` | `DeployPlatformError(status=..., task_id=..., output=...)` |
  | истёк `timeout` | `DeployTimeoutError` |

  Поле `isAsync` информационное: отсутствие/значение не влияет на классификацию
  (в облаке приходит `true`).
- Парсеры `parse_deploy_syntax_issues` и `parse_deploy_test_errors` — внутренние
  функции `services/deploy.py`:
  - синтаксис: строки `file:line:column message` (non-greedy `file`), остальные
    строки игнорируются; дубликаты по точному кортежу `(file, line, column, message)`
    удаляются с сохранением первого вхождения;
  - тесты: строка `"<file> ->"` задаёт текущий файл, строка
    `"Error in test-case '<case>' at line <n>: <message>"` создаёт
    `DeployTestError`; дубликаты по точному кортежу удаляются; строки без
    соответствия игнорируются.
- `ProjectContentService` строит базу
  `/api/editorbe/accounts/{accountId}/projects/{projectSegment}/content`; `projectSegment` —
  `validate_path_segment`, `file_path` — `validate_file_path`. `tree`/`read_file` —
  `GET`, `write_file` — `POST /content/file` с query `file` и `force` (`"true"`/`"false"`)
  и JSON `{"name": file_path, "content": content}` (без `lastModified`), `delete_file` — `DELETE
  /content/file` с query `file`, `push` — `POST /content/push` с
  `{"commitMessage": message}`. Ответы `parse_into(ContentTree/ContentFile)`;
  `lastModified` (epoch-мс) → UTC `datetime`. `push` отклоняет пустое `message`
  (`ConfigurationError`). `write_file` возвращает `ContentFile`,
  `delete_file`/`push` — `None`.

## Ошибки и граничные случаи

- До запроса (`ConfigurationError`): пустые/пробельные `project_short_name`,
  `bot_id`, `request_id` (если задан), `message`; `timeout <= 0`,
  `poll_interval <= 0`; `timeout < 0`, `start_time < 0`, `bool` или нецелые для
  них; `file_path` не строка, пустой/пробельный, корень `/`, не начинается с `/`,
  содержит `\`, управляющий символ, пустой сегмент (`//` или завершающий `/`,
  например `/src/`), `.` или `..`.
- `validate_file_path` возвращает исходную строку без URL-кодирования: query
  кодирует `httpx` через `params`.
- `ResponseDecodeError`: отсутствует/пуст `Z-Request-id` в ответе запуска деплоя.
- `ModelDecodeError`: неверная форма `response` Async API, отсутствие ключа
  `response`/`null`, элементы не соответствуют `AsyncEvent`, битый JSON внутри
  строки, `payload`-словарь не соответствует `DeploymentResult` (включая
  отсутствие `status`), неверные даты/`lastModified`; сообщение не содержит
  сырых значений.
- HTTP-ошибки платформы (400/401/403/404/429/5xx) маппятся существующим
  транспортом; `ApiError.body` остаётся атрибутом и не логируется.
- `DeploySyntaxError`/`DeployTestsFailedError` возникают только после получения
  async-события с `isOk: true` и соответствующим `payload.status`.
- `isOk: false`, любой `error is not None`, отсутствующий/не-dict `payload` и
  неизвестный `status` → `DeployPlatformError` (см. таблицу классификации);
  `error` не-dict/не-строка/не-`None` → `ModelDecodeError`.
- Безопасность данных: `DeploymentResult` и `AsyncEvent` переопределяют и
  `__repr__`, и `__str__` (скрыты `output`, `payload`, `error`, `model_extra`;
  `userLogin` хранится в `model_extra`, не как отдельный атрибут); `model_dump()`
  и `model_dump_json()` раскрывают значения — дампы не логировать.
  `str(exc)`/`repr(exc)` ошибок публикации — только общее сообщение;
  `output`/`error_message` доступны атрибутами. `DeploySyntaxIssue`/`DeployTestError`
  не маскируют `file`/`message` (фрагменты `output`) — не логировать `exc.issues`/
  `exc.test_errors`. Токены/пароли не логируются.
- Загрузка кода и `push` меняют проект: предупреждения в docstring/README;
  E2E работает только на временном проекте и удаляет его в `finally`.
- `content/import` (R2 `backup.import_project`) и `content/file` не смешиваются;
  оба используют один транспорт веб-контура и `AccountResolver`.

## Тестирование

Unit (через `HttpTransport` с `httpx.MockTransport`, без сети):

- `test_deploy_models.py`: разбор `DeploymentResult` с epoch-мс → UTC, `0` → `None`,
  `bool`/строка в дате → `ModelDecodeError`, сохранение `userId`/`userLogin` в
  `model_extra`, `repr` и `str` не содержат `output`/`userLogin`;
  `epoch_ms_to_datetime` возвращает aware `datetime` как есть, naive-дату
  приводит к UTC и отклоняет `bool`/строку; `AsyncEvent` даты (UTC, пустая строка → `None`,
  неверная строка → ошибка), `error` словарём/строкой/`None` и неверный тип →
  `ModelDecodeError`; `repr` и `str` без `payload`/`error`; `DeployRequest` dump со
  всеми полями и camelCase; валидация моделей и ошибки без значений.
- `test_async_events.py`: `get_events` метод/путь/query (`requestId`, `timeout`,
  `startTime`), при заданном `timeout` HTTP read-таймаут `max(read_timeout,
  timeout + 5.0)` с сохранением connect/write/pool из конфигурации (и обычный
  таймаут при `None`),
  оба формата `response` (массив и `"[]"`-строка/строка с событиями), несколько
  событий, валидация `timeout`/`start_time` (`bool`, отрицательные, нецелые),
  `request_id=None` допустим, пустой/пробельный `request_id` → ошибка; отсутствие
  `response`/`response: null`/не-массив/битый JSON в строке → `ModelDecodeError`
  без раскрытия строки.
- `test_deploy_service.py`: `deploy` отправляет все поля тела, берёт `Z-Request-id`,
  отсутствие заголовка → `ResponseDecodeError`, валидация пустых полей;
  `wait_for_deploy` с фейковыми `sleep`/`monotonic`: пустые ответы → сон,
  событие с чужим `request_id` игнорируется, при нескольких событиях с нашим
  `request_id` берётся первое, `ok` → результат, `deployFailed` →
  `DeploySyntaxError` с разобранными `issues` (дедупликация, строки без координат
  игнорируются, пустой список при ином формате), `testFailed` →
  `DeployTestsFailedError` с `test_errors` (файл из строки `test.xml ->`, дедупликация),
  `isOk=false`/любой `error is not None` (словарь, строка, `{}`, `""`, не-строковые
  поля error игнорируются)/`payload=None`/не-dict → `DeployPlatformError` (нет
  `output`/`error_message` в `str`/`repr`), payload без
  `status` → `ModelDecodeError`, неизвестный статус, таймаут без пересыпания;
  событие без `isAsync`; валидация до запросов.
- `test_web_content.py`: `tree`/`read_file`/`write_file`/`delete_file`/`push` —
  методы, пути, query (`file`, `force`), JSON-тела, `AccountResolver`, даты
  epoch-мс → UTC, сохранение неизвестных полей `ContentTree`, кодирование project
  short name, `validate_file_path` (не строка, пустой/пробельный, без `/`, `/`,
  `/src/`, `..`, `.`, `\`, управляющие символы, `//`), тело `write_file` содержит
  `"name": file_path`, пустое `message` у `push`, пустой `content` у `write_file`,
  ошибки 400/404/500; `write_file` с `force=True/False`.
- `test_transport.py`: прежнее поведение float `timeout`; принят `httpx.Timeout`;
  `timeout_with_read` меняет только read, сохраняя connect/write/pool из
  конфигурации; неположительные/неверные float/фазы `httpx.Timeout` →
  `ConfigurationError`.
- `test_validation.py`: `validate_file_path`; `test_client.py`: `deploy`/
  `async_events` привязаны в `PublicClient`; `test_web_client.py`: `content`
  привязан в `WebClient`; `test_package.py`: экспорты R4 в корне, `models`,
  `services`, `web` и отсутствие потерь R0–R3.

E2E (`tests/e2e/test_r4_e2e.py`, маркер `e2e`, облако; нужны
`JAICP_BASE_URL`, `JAICP_TOKEN`, `JAICP_EMAIL`, `JAICP_PASSWORD`; опционально
`JAICP_CA_BUNDLE`, `JAICP_WEB_BASE_URL`; отдельная тестовая учётная запись;
проекты `e2e-r4-` удаляются в `finally`, токены не печатаются):

- Каждый сценарий (успех, синтаксическая ошибка, провал тестов) получает
  отдельный временный проект и канал `CHAT_API`, создаваемый через
  `ChannelService.create`; проект удаляется в `finally`.
- Успех: веб-сессией прочитать `content.tree` (есть `/chatbot.yaml`, `/src/main.sc`,
  `/test/test.xml`), создать/прочитать/удалить временный файл через
  `content.write_file`/`read_file`/`delete_file`, проверить `content.tree`,
  выполнить `content.push`; `DeployService.deploy(DeployRequest(..., skip_tests=True,
  force_deploy=True))` → `wait_for_deploy` → `status == "ok"`.
- Синтаксическая ошибка: записать некорректный `/src/main.sc`, `content.push`,
  `deploy(skip_tests=True)` → `wait_for_deploy` поднимает `DeploySyntaxError`
  с непустыми `issues`.
- Провал автотестов: через `content.read_file` прочитать `/chatbot.yaml`, заменить
  `tests:\n    exclude:\n        - '*.xml'` на `tests:\n    exclude: []`, записать
  обратно; записать падающий `/test/test.xml`
  (`<test><test-case id="fail"><q>/start</q><a state="/NoSuchState"/></test-case></test>`),
  `content.push`, `deploy(skip_tests=False, run_tests_in_background=False)` →
  `wait_for_deploy` поднимает `DeployTestsFailedError` с непустыми `test_errors`;
  в фоновом режиме те же падающие тесты могут дать `ok` или `testFailed`,
  поэтому typed-ошибка тестов проверяется в режиме «сначала тесты» (фоновый
  режим — unit-сериализация и факт в `docs/knowledge/deploy.md`).
- Проверить, что после сценариев не осталось проектов `e2e-r4-`; при отсутствии
  переменных тесты пропускаются.

## Риски

- **Нестабильность веб-эндпоинтов `content/*`**: изолированы в `web/content.py`,
  документированы как недокументированные; проверены на облаке 2026-12-19, на
  on-prem 2026.1/2026.2 не проверялись.
- **Изменчивость формата `payload.status`/`output`/`error`**: классификация
  построена на проверенных статусах и best-effort парсерах; неизвестный статус
  даёт `DeployPlatformError`, сырой `output` сохраняется для диагностики; форма
  непустого `AsyncEvent.error` требует проверки, модель защитная. Поведение
  фоновых тестов отмечено как нестабильное (событие может вернуть `ok` до
  завершения тестов; typed-ошибка тестов гарантируется в режиме «сначала тесты»).
- **Долгие тесты/деплой**: ожидание только через явный `wait_for_deploy` с
  таймаутом и инжектируемыми часами; используется long polling `timeout >= 1`
  (ограничение API: `timeout=0` не отдаёт события); `get_events` поднимает только
  read-таймаут до `max(read_timeout, timeout + 5.0)`
- **Разрушительные изменения кода**: `write_file`/`delete_file`/`push` меняют
  проект; предупреждения в docstring/README; E2E только на временном проекте.
- **Секреты/PII**: `userLogin`/`payload`/`output` скрыты из `repr` и
  `str`/`repr` исключений, но `model_dump()` раскрывает `Secret` и PII — дампы
  не логировать; веб-сессия — отдельная тестовая учётная запись.
- **Документация знаний**: `public-api.md`/`platform.md`/`deploy.md` обновляются
  в том же PR; устаревшие пункты заменяются, дубли не создаются.

## Критерии успеха

- На облачном тестовом проекте проходит публикация в канал через
  `POST /api/v1/async/bot-channels/deploy` + `GET /api/v1/async/events`: успех,
  синтаксическая ошибка и провал автотестов дают `ok`, `DeploySyntaxError` и
  `DeployTestsFailedError` соответственно.
- Локальная загрузка кода через `WebClient.content` (`tree`, `read_file`,
  `write_file`, `delete_file`, `push`) работает на тестовом проекте; архив
  загружается существующим `backup.import_project`.
- `ruff format`, `ruff check`, `mypy`, `pytest -m "not e2e"`, E2E и `pre-commit`
  зелёные; README (раздел «Проверка и публикация» с двумя путями CI — внешний Git
  и локальный проект), CHANGELOG, `docs/knowledge/deploy.md`, `public-api.md`,
  `platform.md` и план обновлены.
