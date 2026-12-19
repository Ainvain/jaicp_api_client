# jaicp-api-client

Python-клиент и MCP-сервер для платформы [JAICP](https://help.cloud.just-ai.com/jaicp/) (Just AI).

## Что покрывает

- Публичный API платформы `/api/v1/*`: проекты, каналы, чат, отчёты.
- API веб-интерфейса (editorbe, restapi): публикация кода, деплой с автотестами, логи. Без него часть операций платформы недоступна.
- NLP Direct API: интенты, сущности и словари, обучение, экспорт/импорт, разбор фраз, словарь опечаток.
- Проверка и публикация: публикация в канал через Channel API + Async API и загрузка кода локального проекта через веб-API.
- MCP-сервер: те же операции как инструменты для AI-агентов.

Клиент рассчитан на облачную JAICP и на on-prem без доступа в интернет: адрес платформы, CA-бандл, прокси и таймауты настраиваются, телеметрии нет.

## Статус

Pre-alpha (0.0.1): зафиксированы соглашения, реализованы ядро клиента, проекты и каналы (Project API, Channel API), а также веб-контур: переменные среды, секреты и резервная копия проекта. Планы этапов — в `docs/plans/`, принятые решения — в `docs/adr/`.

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

## Веб-контур: переменные среды, секреты и резервная копия

Веб-сессия открывает недокументированные endpoints (`editorbe`, `integrationadapter`), которые могут меняться между сборками. Их изолирует фасад `WebClient`:

```python
from pathlib import Path

from jaicp_api_client import JaicpConfig, Secret, WebClient, WebSessionAuth

config = JaicpConfig(base_url="https://<host>")
auth = WebSessionAuth("<email>", "<password>")
async with WebClient(config=config, auth=auth) as client:  # Product: botadmin добавляется сам
    # Переменные среды: по умолчанию изменения публикуются только после apply().
    await client.envvars.create(
        "demo-project", "API_URL", Secret("https://example.invalid/api"), is_exported=True
    )
    await client.envvars.create("demo-project", "DEBUG", "false")
    await client.envvars.apply("demo-project")
    envvars = await client.envvars.list("demo-project")
    await client.envvars.update("demo-project", "DEBUG", "true")  # isExported сохраняется
    await client.envvars.delete("demo-project", "API_URL", auto_apply=True)

    # Секреты: читаются только имена и метаданные, значения не возвращаются.
    await client.secrets.create("demo-project", "API_KEY", Secret("<secret>"))
    await client.secrets.update("demo-project", "API_KEY", Secret("<secret>"))  # ротация
    secrets = await client.secrets.list("demo-project")
    await client.secrets.delete("demo-project", "API_KEY")

    # Резервная копия: zip; импорт заменяет содержимое проекта.
    archive = await client.backup.export_project("demo-project")
    await client.backup.export_to_file("demo-project", Path("backup.zip"))
    await client.backup.import_project("demo-project", archive, commit=False)
```

Особенности:

- `auto_apply_envvars` по умолчанию `False`: `create`/`update`/`delete` меняют черновик, публикация — `apply()`. Включить автоприменение можно `WebClient(..., auto_apply_envvars=True)` или `auto_apply=True` в вызове.
- `envvars.update` без `is_exported` сохраняет текущий флаг: платформа при пропуске поля сбрасывает его в `false`, поэтому сервис сам читает список.
- `accountId` определяется лениво из `check-authorized` и кэшируется; можно задать явно `account_id=...` в `WebClient`.
- Значения переменных и секретов принимают `Secret` или строку, в моделях хранятся как `Secret` и маскируются в `repr`/`str`; `model_dump()` раскрывает значения — дампы не логируйте.
- Экспортированный архив не шифруется и содержит значения переменных с `is_exported=True` — храните его как секрет.
- Это нестабильные endpoints: для автоматизации используйте отдельную учётную запись, сессия привязана к последнему использованному аккаунту.
- Git через публичный API: `PublicClient` + `ProjectCreate(git_repository=GitRepositoryConnection(...), template=ProjectTemplate(...))` (`GitRepositoryConnection` и `ProjectTemplate` импортируются из `jaicp_api_client.models`), предупреждения в `Project.warnings`, привязка канала к ветке — `ChannelCreate/ChannelUpdate(repository_reference=RepositoryReference(type="BRANCH", value="main"))`. OAuth-интеграции GitHub/Bitbucket в клиент не входят.

## NLP Direct API: интенты, сущности, обучение и разбор

Фасад `NlpDirectClient` работает с NLP Direct API проекта по токену в пути запроса. Токен — UUID: его можно получить через веб-сессию (`WebClient.nlp_token`) или задать вручную. Базовый URL берётся из `config.base_url` (`<host>/cailapub/api/caila/p/<token>/...`); для нестандартной маршрутизации используйте `NlpDirectClient.from_transport(transport, token=...)`.

```python
import logging
import os

from jaicp_api_client import (
    EntityRecordInput,
    IntentCreate,
    IntentUpdate,
    JaicpConfig,
    NamedEntityCreate,
    NlpDirectClient,
    PhraseMarkup,
    WebClient,
    WebSessionAuth,
)

# httpx 0.29 пишет полный URL (с токеном) на уровне INFO — поднимите уровень логгера.
logging.getLogger("httpx").setLevel(logging.WARNING)

config = JaicpConfig.from_env()
web_auth = WebSessionAuth(os.environ["JAICP_EMAIL"], os.environ["JAICP_PASSWORD"])
async with WebClient(config=config, auth=web_auth) as web:
    # get — идемпотентно читает или выпускает токен; create ротирует, delete отзывает.
    token = await web.nlp_token.get("demo-project")

async with NlpDirectClient(config=config, token=token) as nlp:
    entity = await nlp.entities.create(NamedEntityCreate(name="menu", type="dictionary"))
    await nlp.entities.create_record(
        entity.id,
        EntityRecordInput(type="synonyms", rule=["пицца", "пиццы"], value="pizza"),
    )
    intent = await nlp.intents.create(
        IntentCreate(
            path="/order",
            phrases=[PhraseMarkup(text="заказать пиццу")],
            answer="Готовим заказ",
        )
    )
    await nlp.intents.update(intent.id, IntentUpdate(answer="Заказ принят"))
    await nlp.training.train(incremental=False)
    await nlp.training.wait_for_training(timeout=60, poll_interval=1.0)
    result = await nlp.inference.simple_inference("заказать пиццу")
    assert result.intent is not None and result.intent.path == "/order"
```

Особенности:

- Сервисы: `intents` (CRUD, поиск, экспорт/импорт файлов), `entities` (сущности, записи словарей, CSV), `training` (`train`, `status`, `wait_for_training`), `inference` (markup, inference GET/POST, inference-multiple, analyze, entities, conform, inflect, detect_language), `speller` (`get`/`upload`), `project` (`export`/`import_data`).
- `intents.update` и `entities.update` работают по схеме read-merge-write: читают объект, накладывают переданные поля и отправляют полное тело с `id`. Read-only поля ответа (`shared`, `hidden`, `itemsCount`) и неизвестные поля не отправляются. Между чтением и записью возможна гонка «последний пишущий побеждает»; удаление объекта в этот момент даёт `NotFoundError`. `recursive-update` на платформе — полная замена, поэтому непереданные поля клиент сохраняет из прочитанного объекта.
- `clientId` передаётся туда, где его ждёт платформа: в query у `entities_lookup`, `simple_inference`, списка записей и удаления записей; в теле у POST `inference`, `analyze` (внутри `data`), создания/обновления/замены записей. У `inference_multiple` поля `clientId` нет. Заголовки `Z-timezone`/`Z-refTime` необязательны.
- Ожидание обучения не встроено в `train()`: используйте `wait_for_training(timeout=..., poll_interval=...)`, которое опрашивает `status()`, возвращает `READY`/`NONE` и поднимает `NlpTrainingError` при `FAILED` или таймауте (`last_error` доступен атрибутом, но не входит в `str(exc)`).
- Токен хранится в `Secret` и маскируется в `repr`/`str`, собственных логах и URL/исключениях библиотеки (`TransportError`, `ApiError`, `ResponseDecodeError`). `httpx` 0.29 логирует URL запроса на INFO, поэтому поднимите логгер `httpx` до `WARNING` или выше.
- Разрушительные операции: `project.import_data` заменяет NLU-данные проекта, `speller.upload` заменяет словарь опечаток, `nlp_token.create`/`delete` отзывают действующий токен (ломает параллельные CI), `entities.replace_records([])` очищает словарь, импорт интентов зависит от `strategy`. Предупреждайте пользователя или делайте резервную копию.
- `NlpTokenService` использует недокументированный веб-endpoint `/cailapub/api/caila/accounts/{accountId}/projects/{shortName}/...`, проверенный на облаке; на on-prem его доступность нужно проверять отдельно. Для нестандартного транспорта используйте `NlpDirectClient.from_transport(transport, token=...)` — внешний транспорт клиент не закрывает.

## Проверка и публикация

R4 закрывает два пути CI к публикации бота в канал.

**Внешний Git.** Проект создаётся с внешним репозиторием и веткой (`ProjectCreate` с
`git_repository`/`git_integration`), канал привязывается к ветке
(`ChannelCreate/ChannelUpdate(repository_reference=RepositoryReference(type="BRANCH", value="main"), is_auto_deploy=True)`);
при `git push` в ветку платформа публикует бота автоматически. Для ручного запуска
из CI используйте `PublicClient.deploy` (ниже) — он работает и для Git-, и для
локального проекта.

**Локальный проект.** Код загружается через `WebClient.content` или архивом через
`WebClient.backup.import_project`, затем фиксируется `content.push` и публикуется
через `PublicClient.deploy`:

```python
import os

from jaicp_api_client import (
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
    BearerAuth,
)

config = JaicpConfig.from_env()
web_auth = WebSessionAuth(os.environ["JAICP_EMAIL"], os.environ["JAICP_PASSWORD"])

async with WebClient(config=config, auth=web_auth) as web:
    tree = await web.content.tree("demo-project")
    main = await web.content.read_file("demo-project", "/src/main.sc")
    await web.content.write_file("demo-project", "/src/main.sc", "theme: /\n", force=True)
    await web.content.delete_file("demo-project", "/src/old.sc")
    await web.content.push("demo-project", "update scenario")
    # Целиком архивом: await web.backup.import_project("demo-project", archive, commit=True)

async with PublicClient(config=config, auth=BearerAuth(os.environ["JAICP_TOKEN"])) as public:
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
        print("Ошибки синтаксиса:", [(i.file, i.line, i.column, i.message) for i in exc.issues])
    except DeployTestsFailedError as exc:
        print("Провал тестов:", [(e.file, e.test_case, e.line, e.message) for e in exc.test_errors])
    except (DeployPlatformError, DeployTimeoutError) as exc:
        print("Публикация не завершилась:", str(exc))
    except DeployError as exc:
        print("Ошибка публикации:", exc.request_id, exc.status)
```

Режимы тестов: `skip_tests=True` — без автотестов; `skip_tests=False,
run_tests_in_background=False` — сначала тесты, затем публикация; `skip_tests=False,
run_tests_in_background=True` — тесты в фоне (при падающих тестах async-событие
может вернуть как `testFailed`, так и `ok`: деплой завершается до фоновых тестов;
для гарантированной ошибки `DeployTestsFailedError` используйте режим «сначала
тесты»). Запуск и ожидание разделены: `deploy()` возвращает `DeployHandle`, а
`wait_for_deploy()` опрашивает `GET /api/v1/async/events` с инжектируемыми часами.
Типизированные ошибки: `DeploySyntaxError` (`deployFailed`), `DeployTestsFailedError`
(`testFailed`), `DeployPlatformError` (ошибка платформы/неизвестный статус),
`DeployTimeoutError` (истёк `timeout`). Сырой `output`, `payload` и `userLogin` не
попадают в `str`/`repr` моделей и исключений, но `model_dump()`/`model_dump_json()`
их раскрывают — дампы не логируйте.

`PublicClient.async_events.get_events(request_id=..., timeout=..., start_time=...)`
даёт доступ к Async API напрямую: `timeout` — секунды long polling; для запроса с
заданным `timeout` read-таймаут HTTP поднимается до
`max(read_timeout конфигурации, timeout + 5.0)`, остальные фазы таймаута не меняются.

Особенности локальной загрузки:

- `content.write_file`, `content.delete_file` и `content.push` изменяют проект; путь
  файла проверяется (`/src/main.sc`, без `..` и завершающего `/`), сообщение `push`
  не может быть пустым. Веб-эндпоинты `content/*` недокументированы и проверены на
  облаке; на on-prem их доступность нужно проверять отдельно.
- `write_file` отправляет `{"name": file_path, "content": content}` и query `force`;
  `delete_file` — `DELETE` с query `file`; `push` — `POST content/push` с
  `commitMessage`.
- Линтер и `/validate` в клиент R4 не входят: проверка в CI — это публикация,
  автотесты и разбор `DeploySyntaxError`/`DeployTestsFailedError`.

## Логи

Серверные логи проекта читаются через веб-сессию: `watch` запускает поток, а
`iter_logs` опрашивает этот поток как асинхронный итератор записей.

```python
import os

from jaicp_api_client import JaicpConfig, WebClient, WebSessionAuth

config = JaicpConfig.from_env()
web_auth = WebSessionAuth(os.environ["JAICP_EMAIL"], os.environ["JAICP_PASSWORD"])
async with WebClient(config=config, auth=web_auth) as web:
    stream = await web.logs.watch("demo-project")
    # Путь потока можно сохранить и передать в следующий запуск,
    # чтобы продолжить чтение с серверного курсора без повторов.
    saved_url = stream.log_stream_url
    async with web.logs.iter_logs(saved_url, idle_timeout=60.0) as logs:
        async for entry in logs:
            # entry.message может содержать токены/PII — не логируйте без необходимости
            text = entry.message
            print(entry.timestamp.isoformat())

    # Продолжение чтения: iter_logs(saved_url, ...) или iter_logs(stream, ...).
```

Особенности:

- Курсор чтения хранится на сервере для каждого потока: повторный `iter_logs` по
  тому же `log_stream_url` (в том числе после перелогина) отдаёт только новые
  записи. Новый `watch` создаёт новый поток, первый опрос которого может
  повторить накопленный сервером буфер старых записей.
- `idle_timeout` (по умолчанию 60 секунд) — допустимый простой без новых записей;
  по его истечении итератор штатно завершается без исключения. Поток может
  «залипнуть» дольше серверного окна, поэтому таймаут на стороне клиента задан
  всегда.
- `aclose()` или выход из `async with` закрывают итератор на стороне клиента:
  активный запрос отменяется, новые не отправляются. API закрытия потока на
  сервере нет; при остановке посреди уже полученной пачки необработанные записи
  этой пачки теряются, так как курсор уже сдвинут сервером.
- Осторожно при остановке во время ожидания: `idle_timeout`/`aclose` закрывают
  соединение клиента, но сервер может ещё удерживать long-poll до своего окна
  (~30 с). Следующая пачка может уйти в этот отменённый запрос и сдвинуть
  курсор, поэтому повторный `GET` по сохранённому `log_stream_url` её уже не
  вернёт. Для надёжного продолжения без потерь останавливайте чтение между
  пачками (после получения нужных записей).
- Сообщения логов могут содержать токены и персональные данные, поэтому
  `ServerLogEntry` скрывает `message` из `repr`/`str`; `model_dump()` и
  `model_dump_json()` его раскрывают — дампы не логируйте. `ServerLogStream`
  также скрывает `log_stream_url` и `client_id` из `repr`/`str`.
- `log_stream_url` содержит идентификатор аккаунта и потока: он попадает в
  debug-лог транспорта и в `ApiError.url`/`str(ApiError)`.
- Доступна только веб-сессия (`WebClient`): Bearer-токен публичного API на
  `/restapi/serverLogs/*` получает 401. Endpoint недокументирован и может
  меняться между сборками; на on-prem его наличие и формат не проверялись.

## Тестовый чат-виджет

Тестовый чат-виджет («Тестировать бота») публикует проект в тестовом режиме, не
создавая основной публичный канал, и позволяет пройти диалог с ботом через
веб-сессию:

```python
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

# httpx 0.29 пишет полный URL (с токеном виджета) на уровне INFO — поднимите уровень логгера.
logging.getLogger("httpx").setLevel(logging.WARNING)

config = JaicpConfig.from_env()
web_auth = WebSessionAuth(os.environ["JAICP_EMAIL"], os.environ["JAICP_PASSWORD"])
async with WebClient(config=config, auth=web_auth) as web:
    try:
        widget = await web.test_widget.publish("demo-project", skip_tests=False, force_deploy=True)
    except DeploySyntaxError as exc:
        print("Ошибки синтаксиса:", [(i.file, i.line, i.column, i.message) for i in exc.issues])
    except DeployTestsFailedError as exc:
        print("Провал тестов:", [(e.file, e.test_case, e.line, e.message) for e in exc.test_errors])
    else:
        # script_url содержит токен виджета — не логируйте его.
        try:
            async with web.test_widget.open_chat(widget) as chat:
                await chat.start()
                reply = await chat.receive(timeout=10)
                # Текст диалога (reply.text/answer.text) может содержать пользовательские
                # данные — не логируйте его; безопасно выводить только метаданные.
                print("Ответ на /start:", len(reply.text), reply.timestamp)
                answer = await chat.ask("hello", timeout=10)
                print("Ответ на hello:", len(answer.text), answer.timestamp)
        except TestWidgetTimeoutError as exc:
            print("Бот не ответил за отведённое время:", exc.timeout)
```

Особенности:

- `publish` не создаёт основной публичный канал (платформа использует служебный
  `TEST_WIDGET`) и возвращает `TestWidget` с URL скрипта `script_url`. Режимы
  `skip_tests`: `skip_tests=False` запускает автотесты синхронно, `skip_tests=True`
  пропускает их; синтаксис проверяется в обоих случаях. `force_deploy=True`
  принудительно выполняет публикацию.
- Провал автотестов и синтаксическая ошибка поднимают типизированные
  `DeployTestsFailedError` (`test_errors`) и `DeploySyntaxError` (`issues`);
  `output` в них ограничен лимитом тела ответа `ApiError.body` (4096 символов).
- `receive` и `ask` ограничены общим `timeout` (по умолчанию 60 с); по его
  истечении поднимается `TestWidgetTimeoutError`. Long polling платформы может
  длиться ~31 с и присылать служебные конверты `state`/`empty`/`heartbeat` —
  они пропускаются до первого сообщения бота (`text`).
- `start()` отправляет скрытый `/start`; `send()` только отправляет текст,
  `receive()` ждёт ответ; `ask()` объединяет `send` и `receive`. Повторный
  `open_chat` открывает новую сессию с новыми идентификаторами.
- Cookie веб-сессии изолированы: транспорт чата создаётся с отдельным
  HTTP-клиентом и пустым cookie jar, поэтому cookie веб-сессии и заголовок
  `Product: botadmin` на хост виджета не уходят, а `Set-Cookie` виджета не
  меняет cookie jar веб-сессии.
- `script_url` и токен виджета находятся в URL и в поле `channelId`; `TestWidget`
  и `TestWidgetMessage` скрывают `script_url`, текст и `model_extra` из
  `repr`/`str`, токен маскируется в ошибках транспорта. `model_dump()` и
  `model_dump_json()` раскрывают значения, а сообщения диалога могут содержать
  пользовательские данные — дампы и диалоги не логируйте. `httpx` 0.29 на уровне
  INFO пишет полный URL с токеном — поднимите логгер `httpx` до `WARNING`.
- Ограничение по `data`: протокол тестового виджета не передаёт метаданные
  запроса. Виджет технически доступен во всех проектах, но сценарии,
  завязанные на `data`, через него работают некорректно — это ограничение
  применимости сценария, а не ошибка API. Для таких сценариев используйте
  тестовый канал.
- Сохранённый URL скрипта не содержит `accountId` и открывается в текущем
  аккаунте веб-сессии; для другого аккаунта нужен `WebClient` с явным
  `account_id`.
- Тестовый виджет не заменяет публикацию в боевой канал (R4) и Chat API (R9).
  Голосовой виджет, история переписки, состояние виджета и загрузка файлов
  (`fileRequest`/`uploadError`) в этап не входят.
- Веб-endpoints `testwidget/*` и `messaging-api` недокументированы и могут
  меняться между сборками; проверены на облаке, на on-prem не проверялись
  (возможны отличия хоста/префикса URL скрипта, `accountId` и служебных
  конвертов).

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

E2E-тесты обращаются к реальному инстансу и пропускаются без переменных окружения: Bearer-проверки требуют `JAICP_BASE_URL` и `JAICP_TOKEN`, веб-проверки — `JAICP_BASE_URL`, `JAICP_EMAIL` и `JAICP_PASSWORD` (отдельная тестовая учётная запись), а E2E веб-настроек R2 дополнительно — `JAICP_TOKEN` для создания и удаления тестовых проектов через публичный API. Для корпоративного TLS — `JAICP_CA_BUNDLE`, для отдельного веб-контура — `JAICP_WEB_BASE_URL`.

## Документация

`docs/README.md` — индекс: соглашения разработки, ADR, база знаний о платформе, планы.

## Лицензия

MIT, см. `LICENSE`.
