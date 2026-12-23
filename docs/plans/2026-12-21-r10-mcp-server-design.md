# R10. MCP-сервер — дизайн

- Статус: approved
- Дата: 2026-12-21
- Ревизия: 5 (по ревью кода: контракт ClientFactory разделён на
  nlp_token/nlp_client, Runtime кэширует NLP-токен под asyncio.Lock,
  строгие числовые типы отклоняют bool, маскирование вынесено в masking.py,
  лог непредвиденных ошибок без значений, readOnly-аннотации reports_download/
  logs_watch, тесты закрытия итератора и валидации до клиента)
- Ревьювер: ревьювер планов (субагент)
- Ревью кода: approved (2026-12-21, независимый субагент)
- Вердикт: approved (2026-12-21, ревизия 5)

## Цель

Реализовать тонкий MCP-сервер поверх публичного API `jaicp_api_client`:
инструменты для проектов, каналов, переменных среды и секретов, NLU,
публикации, логов, отчётов и Chat API. Сервер запускается по stdio (основной
режим) и по streamable HTTP (флаг), настраивается переменными окружения
`JAICP_*`, маскирует секреты в результатах, ошибках и логах, а долгие
операции разделяет на запуск и опрос статуса. Ядро библиотеки от MCP не
зависит.

## Границы (что не входит)

- Полный адаптер каждого публичного метода (варианты `*_by_name`, все
  служебные методы, backup/content/nlp_token/account switch, speller,
  импорт/экспорт файлов интентов, тестовый виджет, все query-методы Reporter
  API) — вне рабочего набора; их можно добавить позже без изменения ядра.
- Аутентификация HTTP-транспорта MCP-сервера: сервер по умолчанию слушает
  `127.0.0.1`; при явном `--host` вне localhost пользователь сам отвечает
  за сетевую изоляцию.
- Публикация в PyPI (отдельный этап после R10) и переписывание истории.
- Изменение существующего публичного API библиотеки; допускаются только
  аддитивные изменения метаданных/конфигурации упаковки.

## Архитектура

Пакет `mcp_server/` в корне репозитория (как описано в `AGENTS.md`),
подключается к wheel и sdist, но не импортируется из `jaicp_api_client`.
Зависимость в extra `[mcp]`: `mcp>=1.30,<2` (проверенная версия — 1.30.0;
нижняя граница поднята, потому что используются `FastMCP` с `lifespan`,
`ToolAnnotations` и транспорт `streamable-http`, которых нет в ранних 1.x).
`uv.lock` обновляется под `mcp>=1.30,<2`.

### Жизненный цикл и сессии

В `mcp==1.30.0` при streamable HTTP `FastMCP` входит в lifespan на каждую
сессию, а при stdio — один раз на процесс. Поэтому `Runtime` должен быть
**сессионным**, а не общим на `create_server`:

- `mcp_server/runtime.py` — `Runtime(settings, factory)`: ленивые клиенты с
  кэшем под `asyncio.Lock` (создание и закрытие без гонок), реестр потоков
  логов, множество известных чувствительных значений для маскирования;
  `async aclose()` закрывает созданные клиенты и очищает кэш.
- `create_server(settings=None, factory=None, *, host="127.0.0.1",
  port=8000) -> SafeFastMCP` создаёт `SafeFastMCP` (подкласс `FastMCP`) с
  `lifespan`-фабрикой: на каждую
  сессию создаётся отдельный `Runtime`, кладётся в `lifespan_context` и
  закрывается при выходе из сессии. Инструменты получают `Runtime` через
  внедряемый параметр `ctx: Context` и `ctx.request_context.lifespan_context`
  (типизированный helper `get_runtime(ctx)`); глобального разделяемого
  состояния между сессиями нет. Две последовательные/параллельные HTTP-сессии
  не закрывают клиенты друг друга.
- Для HTTP-параметров `create_server` передаёт `host`/`port` в `FastMCP`;
  `main` дополнительно выбирает `transport` (`stdio` или `streamable-http`).
- Уровень логирования не настраивается пользователем выше `WARNING`: CLI не
  принимает `--log-level`/`DEBUG`. `main` и `create_server` фиксируют
  `log_level="WARNING"` у FastMCP, а после создания сервера принудительно
  ставят `WARNING` (или выше) логгерам `httpx`, `httpcore`,
  `mcp.server.lowlevel.server`, `mcp.server.fastmcp` и корневому `mcp`.
  Логи пишутся только в stderr (stdio-протокол использует stdout).

### Конфигурация

- `mcp_server/config.py` — `MCPSettings` (frozen dataclass) с `JaicpConfig`
  из `JaicpConfig.from_env()` и секретами из окружения; `repr` не раскрывает
  значения. Переменные:
  - `JAICP_BASE_URL`, `JAICP_WEB_BASE_URL`, `JAICP_CHAT_BASE_URL`,
    `JAICP_CA_BUNDLE` — через `JaicpConfig.from_env()`;
  - `JAICP_TOKEN` — Bearer публичного API (и unified Chat API);
  - `JAICP_EMAIL`, `JAICP_PASSWORD` — веб-сессия;
  - `JAICP_NLP_TOKEN` + `JAICP_NLP_PROJECT` — необязательная пара для одного
    проекта: токен NLP Direct действителен только для указанного проекта.
    Если задан только один из пары — ошибка конфигурации при первом
    NLP-вызове; если оба не заданы — токен получается через
    `WebClient.nlp_token.get(project_short_name)` (нужна веб-сессия);
  - `JAICP_CHAT_TOKEN` — токен канала Chat API;
  - `JAICP_CHAT_UNIFIED` — `true/false`, `1/0`, `yes/no` (регистр не важен);
    иное значение — `ConfigurationError` при первом Chat-вызове; при `true`
    нужен `JAICP_TOKEN`.
- Отсутствие `JAICP_BASE_URL` — ошибка старта (stderr, код 2); секреты
  проверяются лениво при первом обращении к домену и дают `ConfigurationError`
  с именем недостающей переменной, без значений.

### Клиенты и NLP-токен

- `mcp_server/clients.py` — `ClientFactory` (протокол: `public()`, `web()`,
  `async nlp_token(project_short_name)`, `nlp_client(token)`, `chat()`) и
  `DefaultClientFactory(config, settings)`:
  - `public()` и `web()` — клиенты из `JaicpConfig` и соответствующих
    секретов;
  - `nlp_token(project_short_name)`: если задана пара `JAICP_NLP_TOKEN` +
    `JAICP_NLP_PROJECT`, проверяет точное совпадение
    `project_short_name == JAICP_NLP_PROJECT` и иначе поднимает
    `ConfigurationError` **до сетевого запроса**; токен — из env. Если пара
    не задана, получает токен через `WebClient.nlp_token.get(project)` и
    кэширует его в фабрике под `asyncio.Lock` (общий для сессий);
  - `nlp_client(token)` создаёт `NlpDirectClient`; `chat()` — `ChatClient`
    из `JAICP_CHAT_TOKEN`, при `JAICP_CHAT_UNIFIED` с
    `BearerAuth(JAICP_TOKEN)`.
- `Runtime` кэширует токен NLP по проекту и клиенты по
  `(project_short_name, token)` под своим `asyncio.Lock` (весь цикл
  «получить/закэшировать токен + создать клиент»), добавляет токены в
  множество чувствительных значений и закрывает клиенты в `aclose()`.

### Безопасная сериализация и ошибки

- `mcp_server/serialization.py`:
  - `to_jsonable(value)`: примитивы, `datetime`/`date` → ISO, `Enum` →
    значение, `Secret` → `"<secret>"` (без `reveal()`), `BaseModel` — только
    объявленные поля (python-имена, рекурсивно, без `model_extra`),
    dataclass/словари/списки. Явные исключения (не выводятся в MCP-ответы):
    `DeploymentResult.output`, `AsyncEvent.payload`/`error`,
    `TrainingStatus.last_error`, `ReportTask.file_url`, а также сырая строка
    `Channel.custom_data` (вместо неё `"<скрыто>"`, если поле — `str`;
    типизированный `BotChannelCustomData` сериализуется по объявленным
    полям без `model_extra`).
  - `mask_sensitive_text` живёт в `mcp_server/masking.py` без импорта `mcp`;
    `serialization.py` реэкспортирует её и импортирует `ToolError`.
  - `tool_error(exc)`: `JaicpError` → `ToolError` (из
    `mcp.server.fastmcp.exceptions`) с русским сообщением и allowlist
    безопасных атрибутов. Для `ApiError`/`TransportError`/
    `ResponseDecodeError` **не используется `str(exc)`/`url`** (там может быть
    путь логов/токен): сообщение строится по типу и `status_code`, например
    «Ошибка API (HTTP 403)». Для остальных `JaicpError` (включая
    `ConfigurationError`) текст проходит `mask_sensitive_text`; значения
    аргументов в сообщения не добавляются. Без `body`, `headers`, `output`,
    `error_message`, `url`, `payload`. Для `DeploySyntaxError`/
    `DeployTestsFailedError` включаются структурные `issues`/`test_errors`
    (`file`, `line`, `column`, `message` / `file`, `test_case`, `line`,
    `message`). Для `NlpTrainingError` — `timed_out` и сводка статуса без
    `last_error`. `ValidationError` → `ToolError` с `loc`/`type` ошибки,
    полученными через `errors(include_input=False)`, без значений.
    Неожиданные исключения → `ToolError` с типом ошибки и записью типа в
    stderr-лог (`logger = logging.getLogger("mcp_server")`) без аргументов и
    тел.
  - `validate_model(model_cls, data)` и `validate_type(type_, data)` (через
    `TypeAdapter` для `list[AnalyticsFilter]`, `list[EntityRecordInput]`,
    `list[int]`, ISO-дат и т. п.) — ошибки преобразуются в `ToolError` без
    значений: список ошибок берётся через `exc.errors(include_input=False,
    include_url=False)`, форматируются только `loc` и `type`.
  - **Схема и JSON-строки FastMCP.** В `mcp==1.30.0` `FuncMetadata.pre_parse_json`
    пытается `json.loads` для любого параметра, кроме `annotation is str`
    (включая `Any`). Поэтому секретосодержащие строковые параметры
    (`value`, `access_token`) объявляются как
    `Annotated[str, Field(description=...)]`: Pydantic сохраняет
    `annotation is str` (проверено), FastMCP не перепарсивает JSON-подобные
    строки `'{"a": 1}'`, а JSON Schema получает `type: string` и описание.
    Остальные параметры объявляются типизированными (`int`, `bool`,
    `str`-идентификаторы, `Annotated[dict[str, Any], Field(...)]`,
    `list[dict[str, Any]]` и т. п.) и валидируются внутри через
    `validate_model`/`validate_type`; для словарей/списков FastMCP корректно
    разбирает JSON-строку в объект/массив, а неверный тип приводит к
    ошибке валидации.
  - **Строгие числовые типы.** `StrictInt`/`StrictFloat` и их варианты
    (`StrictIntOptional`, `StrictIntList`, `StrictIntOrStrOptional`) с
    `BeforeValidator` отклоняют `bool` в целочисленных и дробных параметрах
    до входа в тело инструмента (иначе Pydantic lax-режим превращает `true`
    в `1`).
  - **Санитизация ошибок валидации FastMCP.** Аргументы валидируются
    `Tool.run` до входа в тело инструмента, и стандартный `ToolError`
    содержит `input_value` с переданным значением. `create_server` использует
    подкласс `SafeFastMCP(FastMCP)` с переопределённым `async call_tool`:
    `FastMCP._setup_handlers` регистрирует метод `self.call_tool` низкоуровневым
    обработчиком, поэтому переопределение вызывается и по MCP-протоколу.
    Он перехватывает `ToolError`, проверяет цепочку `__cause__`/`__context__`
    на `pydantic.ValidationError` (и, как запасной вариант, текст сообщения
    `Input should`/`validation error`/`input_value=`) и заменяет такую
    ошибку на `ToolError("Неверные параметры инструмента: проверьте типы
    аргументов")` без значений; остальные `ToolError` от наших инструментов
    раскрываются из обёртки `Error executing tool ...` без изменения
    безопасного текста. Тесты: `envvars_create`/`secrets_create` с
    `value='{"a": 1}'` сохраняют JSON-строку; `channels_create` с
    `access_token='{"a": 1}'` сохраняет токен строкой; передача dict/списка в
    `value`/`access_token`/`state` даёт `ToolError` без секрета; безопасный
    `ToolError` инструмента с похожим текстом («validation error» в сообщении
    об ошибке платформы) не перетирается эвристикой.
  - `mask_sensitive_text(text, secrets)`: заменяет все известные значения
    секретов (`JAICP_TOKEN`, `JAICP_PASSWORD`, `JAICP_NLP_TOKEN`,
    `JAICP_CHAT_TOKEN`, полученные NLP-токены) на `***`. Применяется к
    сообщениям в `logs_read` и к безопасным полям ошибок; URL потока логов
    и путь `/restapi/serverLogs/...` не возвращаются.
- `Runtime` хранит множество чувствительных значений; инструменты
  `envvars_create/update`, `secrets_create/update` и `channels_create/update`
  (при переданном `access_token`) регистрируют новые секретные значения в
  `Runtime.add_sensitive(...)`. `logs_read` маскирует сообщения и не
  возвращает `log_stream_url`/`client_id`.

### Регистрация инструментов

- `mcp_server/tools/__init__.py` — `register_tools(mcp)`: инструменты не
  захватывают `factory` и не создают `Runtime`; `factory` используется только
  в lifespan `create_server` для создания сессионного `Runtime`, а инструменты
  получают его исключительно через `ctx.request_context.lifespan_context`.
- `mcp_server/tools/projects.py`, `channels.py`, `settings.py`, `nlp.py`,
  `deploy.py`, `logs.py`, `reports.py`, `chat.py` — регистрируют
  `@mcp.tool(...)` с русскими описаниями. Все инструменты возвращают
  `dict[str, Any]` (structured output), даже списки оборачиваются
  (`{"items": [...]}` или доменные ключи). Аннотации:
  `readOnlyHint=True` для чтения (включая `reports_download`, `logs_watch`,
  `logs_read`, `reports_status`, `deploy_status`), `destructiveHint=True` для
  удаления, `deploy_start`/`reports_start`/`training_start` — запуск без
  ожидания. Аргументы инструментов валидируются до создания клиента.
- Каждый инструмент принимает `ctx: Context` и получает `Runtime` через
  `get_runtime(ctx)`.

### CLI и отсутствие extra `mcp`

- `mcp_server/cli.py` — единственный модуль без импорта `mcp` на верхнем
  уровне: разбирает argparse `--transport {stdio,streamable-http}` (по
  умолчанию `stdio`), `--host` (по умолчанию `127.0.0.1`), `--port` (8000),
  затем лениво импортирует `mcp_server.server`; при `ImportError` печатает в
  stderr понятное сообщение с командой установки
  `pip install "jaicp-api-client[mcp]"` и возвращает код 2.
- `mcp_server/server.py` — `create_server(...)` и вспомогательная функция
  запуска; точка входа `jaicp-mcp = "mcp_server.cli:main"`, сам `main(argv)`
  живёт в `mcp_server/cli.py` (без дублирования); `mcp_server/__main__.py`
  вызывает `raise SystemExit(cli.main())` (важно для кода 2 при отсутствии
  extra). `mcp_server/__init__.py` не импортирует `mcp`.
- `mcp_server/config.py`, `runtime.py` тоже не импортируют `mcp` на верхнем
  уровне; инструменты/сериализация (`ToolError`) импортируются только после
  успешного импорта SDK.

## Инструменты (рабочий набор)

Параметры-словари валидируются моделями/TypeAdapter библиотеки внутри
инструмента; простые случаи — плоские аргументы. Результаты — словари через
`to_jsonable`, ошибки — `tool_error`.

### Проекты (`projects_*`)

- `projects_list(page=0, size=20, sort_by=None, descending=False)` →
  `{"projects": [...], "paging": {...}}`
- `projects_get(project_id)`; `projects_get_by_short_name(short_name)`
- `projects_create(name, default_branch=None, content_directory=None,
  template_name=None, project_settings=None, git_repository=None,
  git_integration=None, cleanup=None, bot_channels_type=None,
  telephony_params=None, jaicf=None)` — `template_name` преобразуется в
  `ProjectTemplate(name=template_name)`; остальные словари — в
  `ProjectSettings`, `GitRepositoryConnection`, `GitIntegration`, `Cleanup`,
  `TelephonyParams`, `JaicfParams`.
- `projects_update(project_id, name, description=None, project_settings=None)`
- `projects_clone(project_id, name)`; `projects_delete(project_id)`

### Каналы (`channels_*`)

- `channels_list(project_id)`; `channels_get(channel_id)`;
  `channels_get_by_bot_id(bot_id)`
- `channels_create(project_id, channel_type, channel_name=None,
  access_token: Annotated[str, Field(description=...)] = "",
  repository_reference=None, is_auto_deploy=None, operator_channel_id=None,
  chat_widget_params=None, telephony_params=None, custom_data=None,
  jaicf_channel_id=None)` — словари валидируются соответствующими моделями
  `ChannelCreate`. `access_token` — `str` с sentinel `""` («не передан»), а
  не `Optional[str]`: иначе `annotation` становится `str | None`, FastMCP
  перепарсит JSON-подобную строку токена в `dict`. Непустое значение
  оборачивается в `Secret`; пустая строка означает отсутствие токена.
  Аналогично для необязательных строковых секретов в других инструментах.
- `channels_update(channel_id, channel_name=None,
  access_token: Annotated[str, Field(description=...)] = "",
  repository_reference=None, is_auto_deploy=None, operator_channel_id=None,
  chat_widget_params=None, telephony_params=None, custom_data=None,
  is_block=None)` — только переданные поля; пустой `access_token`
  означает «не менять», непустой оборачивается в `Secret`; `ChannelUpdate`.
- `channels_delete(channel_id)`

### Переменные и секреты

- `envvars_list(project_short_name)`;
  `envvars_create(project_short_name, name, value, is_exported=False,
  auto_apply=None)`; `envvars_update(project_short_name, name, value,
  is_exported=None, auto_apply=None)`; `envvars_delete(project_short_name,
  name, auto_apply=None)`; `envvars_apply(project_short_name)`
- `secrets_list(project_short_name)`;
  `secrets_create(project_short_name, name, value)`;
  `secrets_update(project_short_name, name, value)`;
  `secrets_delete(project_short_name, name)`
- `value` объявлен как `Annotated[str, Field(description=...)]`, проверяется
  как строка и преобразуется в `Secret`; JSON-подобные строки сохраняются
  (FastMCP не перепарсивает их, т. к. `annotation is str`); значения никогда
  не возвращаются (`<secret>`), результаты создания/обновления —
  `{"ok": true}`. Сложные параметры (`payload`, `records`, `filters`,
  `state`, `data`, `client_info` и т. п.) типизированы как
  `Annotated[dict[str, Any]/list[dict[str, Any]], Field(...)]` и
  валидируются внутри; голый `Any` в сигнатурах параметров не используется.

### NLU (`nlp_*`)

Все инструменты принимают `project_short_name`; токен выбирается по правилам
раздела «Клиенты и NLP-токен».

- Интенты: `intents_list(project_short_name)` → `{"items": [...]}`,
  `intents_get(project_short_name, intent_id)`,
  `intents_create(project_short_name, payload)` (`IntentCreate`),
  `intents_update(project_short_name, intent_id, payload)` (`IntentUpdate`),
  `intents_delete(project_short_name, intent_ids)` (int или список int),
  `intents_search(project_short_name, criteria)` (`IntentSearchCriteria`)
- Сущности: `entities_list(project_short_name, with_records_count=False)`,
  `entities_get(project_short_name, entity_id=None, name=None)` — ровно один
  из `entity_id`/`name`, иначе `ToolError` до запроса;
  `entities_create(project_short_name, payload)` (`NamedEntityCreate`),
  `entities_update(project_short_name, entity_id, payload)`
  (`NamedEntityUpdate`), `entities_delete(project_short_name, entity_ids)`,
  `entity_records_list(project_short_name, entity_id, page=0, size=20,
  search_query=None, client_id=None)`,
  `entity_records_replace(project_short_name, entity_id, records,
  client_id=None)` (`records` → `list[EntityRecordInput]`)
- Обучение: `training_status(project_short_name)` (без `last_error`),
  `training_start(project_short_name, incremental=True)`
- Разбор: `inference_simple(project_short_name, query, client_id=None,
  timezone=None)`, `inference_run(project_short_name, request,
  timezone=None)` (`InferenceRequest`), `inference_analyze(
  project_short_name, request, timezone=None)` (`AnalyzeRequest`),
  `entities_lookup(project_short_name, text, show_all=False, client_id=None,
  timezone=None)`

### Публикация (`deploy_*`)

- `deploy_start(project_short_name, bot_id, skip_tests=False,
  run_tests_in_background=False, force_deploy=False,
  skip_notifications=False)` → `{"request_id": ...}` без ожидания.
- `deploy_status(request_id)` — короткий `wait_for_deploy(request_id,
  timeout=1.0, poll_interval=0.2)`: при успехе возвращает безопасные поля
  `DeploymentResult` (без `output`), при `DeployTimeoutError` в течение
  1 секунды — `{"request_id": ..., "status": "pending"}`; при
  `DeploySyntaxError`/`DeployTestsFailedError`/`DeployPlatformError`
  поднимает `ToolError` с `issues`/`test_errors`/кодами. Публичный API
  ядра не меняется; используется только `DeployService.wait_for_deploy`.

### Логи (`logs_*`)

- `logs_watch(project_short_name)` — запускает поток, сохраняет его в
  `Runtime` и возвращает непрозрачный `stream_id` (URL потока и `client_id`
  не покидают сервер).
- `logs_read(stream_id, idle_timeout=15.0)` — читает через `iter_logs`,
  `idle_timeout` ограничен диапазоном `0 < x <= 25`; итератор закрывается в
  `finally` (включая отмену/ошибку). Возвращает
  `{"entries": [{"timestamp": ..., "message": ...}]}`, сообщения проходят
  `mask_sensitive_text`; ошибки не содержат путь потока/URL. Описание
  инструмента и руководство предупреждают о чувствительности логов, потере
  пачки при отмене long-poll и о том, что при отсутствии записей вызов может
  ждать до `idle_timeout` (задайте таймаут MCP-клиента не меньше 30 с; см.
  `docs/knowledge/logs.md`).

### Отчёты (`reports_*`)

- `reports_automation(period_from, period_to, project_short_name=None,
  filters=None)` — ISO-даты валидируются в `datetime` (naive → UTC),
  `filters` → `list[AnalyticsFilter]`.
- `reports_start(kind, project_short_name=None, filters=None,
  file_type="XLSX", with_header=True, delimiter=None,
  date_time_format=None, report_date=None)` — `kind` ∈ `sessions`,
  `messages`, `clients`, `daily`; для `daily` обязателен `report_date`
  (ISO-дата), остальные с `ReportRequest`; возвращает
  `{"request_id": ...}`.
- `reports_status(request_id)` — короткий опрос события через
  `AsyncEventService.get_events(timeout=1)` и безопасная сводка
  `ReportTask` (без `file_url` и сырых `payload`/`error`), либо
  `{"request_id": ..., "status": "pending"}`; ошибки события — `ToolError`.
- `reports_download(request_id, file_type=None, with_header=None,
  delimiter=None)` — требует завершённую задачу (иначе `ToolError`),
  скачивает через `WebClient.report_files`, разбирает `parse()`, возвращает
  `{"file_name": ..., "headers": [...], "rows": [...]}`; описание
  предупреждает о персональных данных в строках.
- `reports_list_tasks()` → `{"items": [...]}` без `file_url`.

### Chat API (`chat_*`)

Клиент строится из `JAICP_CHAT_TOKEN` (и `JAICP_TOKEN` при
`JAICP_CHAT_UNIFIED=true`); channel-режим требует `JAICP_CHAT_BASE_URL`.

- `chat_send(client_id, query=None, event=None, data=None, client_info=None,
  timestamp=None, cid=None)`; `chat_send_async(...)` (возвращает
  `question_id`); `data`/`client_info`/`timestamp` валидируются внутри.
- `chat_events(client_id, all=True, cid=None, ts=None)` — описание
  предупреждает, что long polling может занимать до `read_timeout` (30 с по
  умолчанию), и клиенту стоит задать достаточный таймаут вызова.
- `chat_history(client_id, date_from=None, date_to=None, page_size=10,
  page_num=0)`
- `chat_get_state(client_id)`; `chat_save_state(client_id, state)` —
  `state` проверяется как JSON-объект внутри.

## Тестирование

- MCP-тесты (`tests/unit/test_mcp_*.py`) на верхнем уровне делают
  `pytest.importorskip("mcp")` (или проверяют импортом существование SDK):
  в распакованном sdist без extra `mcp` они пропускаются, в dev-окружении с
  `--all-extras` выполняются.
- Без сети, с фейковой фабрикой клиентов и `ClientSession`/
  `create_connected_server_and_client_session` из `mcp.shared.memory` для
  реального входа в lifespan:
  - `MCPSettings.from_env`: env/`repr` без секретов, ошибки обязательных
    переменных, парсер `JAICP_CHAT_UNIFIED`, пара
    `JAICP_NLP_TOKEN`+`JAICP_NLP_PROJECT`;
  - `Runtime`: ленивое создание/кэширование, защита от гонки при
    параллельных вызовах, закрытие; две последовательные и две параллельные
    сессии не ломают клиенты друг друга;
  - `to_jsonable`: маскирование `Secret`, отсутствие `model_extra`,
    рекурсия, даты/Enum, исключение `output`/`payload`/`error`/
    `last_error`/`file_url`;
  - `tool_error`: `ApiError` без URL/тела, `DeploySyntaxError`/
    `DeployTestsFailedError` с `issues`/`test_errors`,
    `NlpTrainingError` без `last_error`, `ValidationError` без значений;
  - регистрация: `await mcp.list_tools()` содержит все имена, описания,
    аннотации; возвраты — structured output (`dict`);
  - контрактные вызовы `ClientSession.call_tool(...)` внутри
    `create_connected_server_and_client_session` (этот путь входит в lifespan
    и даёт инструментам `ctx.request_context.lifespan_context`; прямой
    `FastMCP.call_tool` для контрактных тестов не используется):
    успешные ответы по доменам, `ToolError` без секретов, `value='{"a": 1}'`
    сохраняет строку, неверные типы `value`/`state`/`payload` не раскрывают
    значение (в т. ч. ошибка валидации FastMCP),
    `entities_get` с обоими или без аргументов; несовпадение
    `project_short_name` с `JAICP_NLP_PROJECT` отклоняется до обращения к
    фабрике; `deploy_start` → `deploy_status` pending/успех/`deployFailed`/
    `testFailed`; `logs_watch` → `logs_read` маскирует токены (включая
    значения, созданные инструментами) и не содержит путь потока, закрывает
    итератор при отмене; логи на любом допустимом уровне не содержат
    секретов/аргументов;
  - CLI и отсутствие extra: `python -m mcp_server --help`; для проверки
    отсутствия extra subprocess запускается с временным каталогом в начале
    `PYTHONPATH`, в котором лежит stub-модуль `mcp.py`, поднимающий
    `ImportError` (перекрывает установленный в dev-окружении пакет `mcp`):
    `python -m mcp_server` печатает сообщение об установке extra и
    возвращает код 2 (`raise SystemExit`); `create_server(host=..., port=...)`
    передаёт параметры в FastMCP;
  - ядро: `import jaicp_api_client` не импортирует `mcp`/`mcp_server`.
- Проверки: `ruff format --check`, `ruff check`, `mypy` (включая
  `mcp_server/`), `pytest -m "not e2e"`, `pre-commit`, `uv build` и
  проверка состава wheel/sdist; в распакованном sdist без extra `mcp`
  `pytest -m "not e2e"` проходит с пропусками MCP- и manual-тестов.

## Документация

- `docs/manual/mcp-server.md` (≤ 150 строк; при объёме — два файла
  `mcp-server.md` + `mcp-tools.md`): установка `pip install
  "jaicp-api-client[mcp] @ git+https://github.com/Ainvain/jaicp_api_client"`,
  запуск stdio и streamable HTTP, пример конфигурации MCP-клиента,
  переменные окружения (включая `JAICP_NLP_PROJECT`,
  `JAICP_CHAT_UNIFIED`), таблица инструментов по доменам, предупреждения о
  безопасности (секреты в env, маскирование, чувствительность логов и
  отчётов, HTTP только на localhost), длинные операции.
- Обновить `README.md` (статус R10 реализован, ссылка на главу),
  `docs/manual/README.md` (ссылка), `CHANGELOG.md` (Added), `roadmap.md`
  (R10 готов; адаптер проверен unit-контрактными тестами, облачный E2E
  адаптера не обязателен, т. к. методы ядра уже проверены E2E), при
  необходимости `docs/conventions/development.md` (mcp_server теперь
  существует).
- `pyproject.toml`: `packages`/`include` для `mcp_server`, `src` ruff,
  `files` mypy, `[project.scripts] jaicp-mcp = "mcp_server.cli:main"`,
  extra `mcp>=1.30,<2`; sdist включает `/mcp_server` и `/tests` (см. дизайн
  release-prep).

## Влияние на публичный API

Ядро `jaicp_api_client` не меняет экспорты и поведение. Добавляется
отдельный пакет `mcp_server` с CLI `jaicp-mcp` и extra `mcp`;
`pyproject.toml` получает `[project.scripts]` и пути сборки. Изменения
аддитивные; версия остаётся `0.0.1`.

## Риски и смягчение

- MCP SDK 1.30 — зафиксировать нижнюю границу `>=1.30,<2`; тесты
  регистрации/вызовов/сессий ловят несовместимость.
- Утечка секретов в ответах/ошибках/логах — централизованные
  `to_jsonable`, `tool_error`, `mask_sensitive_text`, фиксированные уровни
  логеров, тесты с секретами.
- Валидация FastMCP до входа в инструмент — строковые секреты через
  `Annotated[str, Field(...)]` (включая sentinel `""` для необязательного
  `access_token`), сложные словари/списки — типизированные
  `dict[str, Any]`/`list[...]` с внутренней валидацией, ошибки валидации
  аргументов санитизируются `SafeFastMCP`; тесты на JSON-строки и неверные
  типы.
- Долгие операции блокируют клиент — запуск/опрос, `deploy_status` с
  таймаутом 1 с, `logs_read` с ограничением `idle_timeout`, предупреждение
  про `chat_events`.
- HTTP без аутентификации — слушать `127.0.0.1` по умолчанию, предупреждать
  в `--help` и руководстве.
- Тесты sdist без extra `mcp` — `pytest.importorskip`, проверка в
  распакованном sdist.

## Критерии успеха

- `mcp_server/` реализован, регистрирует запланированные инструменты, работает
  через stdio и streamable HTTP (unit-тесты, сессионный lifespan, `--help`).
- Секреты не попадают в результаты, ошибки и логи; `jaicp_api_client` не
  зависит от `mcp_server`/`mcp`.
- Все проверки зелёные; wheel/sdist содержат `mcp_server`; тесты sdist без
  extra проходят с пропусками MCP/manual; документация обновлена; независимый
  ревьюер одобрил код и текст.
