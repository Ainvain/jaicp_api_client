# Журнал изменений

Формат — [Keep a Changelog](https://keepachangelog.com/ru/1.1.0/), версии — [SemVer](https://semver.org/lang/ru/).

## [Unreleased]

### Added

- Каркас проекта: `pyproject.toml`, src-layout, pre-commit, лицензия MIT.
- Соглашения разработки, git-процесс, процесс агентской разработки, система документации.
- Ядро клиента: `JaicpConfig` с валидацией, `from_env`, CA-бандлом и прокси без отключения TLS-проверки.
- Иерархия ошибок `JaicpError` с маппингом HTTP-статусов, маскированием URL и телом ответа только в атрибуте.
- Авторизация: `BearerAuth` для публичного API и `WebSessionAuth` (ленивый вход, `x-xsrf-token`, перелогин после 401, выход).
- `HttpTransport`: раздельные таймауты, ретраи идемпотентных запросов на сетевые ошибки и 502/503/504, повтор после 401, `request_json`.
- Публичные экспорты в `jaicp_api_client` и `NullHandler` для логгера библиотеки.
- E2E-проверки ядра, пропускаемые без переменных `JAICP_*`.
- `Secret` — маскирующая обёртка над секретной строкой с pydantic-схемой; `ModelDecodeError` — ошибка несоответствия ответа модели без раскрытия значений.
- Модели Project API и Channel API по спецификациям платформ (вложенные настройки NLU, виджета, телефонии) с `extra="allow"`, явными алиасами нестандартных ключей и константами перечислимых значений.
- `ProjectService`: список с пагинацией и клиентской сортировкой, чтение по id и short name, создание (в том числе из шаблона), изменение, удаление, клонирование.
- `ChannelService`: список, чтение по id и `botId`, создание, изменение с подстановкой обязательных полей, удаление.
- `PublicClient` — фасад публичного контура с сервисами `projects` и `channels`.
- E2E-сценарии CRUD проекта и канала с очисткой созданных объектов.
- `WebClient` — фасад недокументированного веб-контура (`editorbe`, `integrationadapter`) с заголовком `Product: botadmin` и автоопределением `accountId`.
- `EnvVarsService`: список, создание, изменение и удаление переменных среды проекта; сохранение флага `isExported` при обновлении; публикация изменений через `apply()` и опция `auto_apply`.
- `SecretsService`: запись, ротация и удаление секретов, список только имён и метаданных.
- `ProjectBackupService`: экспорт проекта в zip и импорт архива (multipart).
- `AccountResolver` с кэшированием `accountId`; модели `EnvVar`, `SecretMetadata`; общий модуль `validation.py`; `parse_list_into`; multipart-параметр `files` в транспорте.
- Тесты Git-полей публичных моделей и E2E-сценарии веб-контура.
- NLP Direct API: `NlpDirectClient` с сервисами `intents`, `entities`, `training`, `inference`, `speller`, `project`; модели и константы NLP; read-merge-write для интентов и сущностей; размещение `clientId` по спецификации; экспорт/импорт NLU-данных и файлов интентов; словарь опечаток; `NlpTrainingError` и `wait_for_training` с инжектируемыми `sleep`/`monotonic`.
- `NlpTokenService` в `WebClient` (`nlp_token`): идемпотентное чтение/выпуск, ротация и отзыв токена через веб-сессию; голый UUID в ответе проверяется и возвращается как `Secret`.
- Маскирование токена в пути: `HttpTransport(sensitive_url_values=...)`, `add_sensitive_url_values`, повторяющиеся query-параметры `params`, `secrets` в `mask_url` и исключениях (`ApiError`, `RateLimitError`, `TransportError`, `ResponseDecodeError`), `validate_intent_path`.
- База знаний `docs/knowledge/nlp-direct-api.md`, раздел README по NLP Direct API и E2E-сценарии R3.
- `AsyncEventService` (`PublicClient.async_events`): `GET /api/v1/async/events` с long polling, разбор `response` массивом и JSON-строкой, подъём только read-таймаута с запасом 5 с.
- `DeployService` (`PublicClient.deploy`): запуск `POST /api/v1/async/bot-channels/deploy`, ожидание через Async API, типизированные ошибки `DeploySyntaxError`, `DeployTestsFailedError`, `DeployPlatformError`, `DeployTimeoutError`; разбор ошибок синтаксиса и автотестов из `output`.
- `ProjectContentService` (`WebClient.content`): `tree`, `read_file`, `write_file`, `delete_file`, `push` для локальной загрузки кода через веб-API; модели `ContentTree`, `ContentFileInfo`, `ContentFile`; `validate_file_path`.
- `HttpTransport`: поддержка `httpx.Timeout` в `request`/`request_json` и метод `timeout_with_read`; общий `epoch_ms_to_datetime` для моделей R3/R4.
- База знаний `docs/knowledge/deploy.md` с фактами по публикации, Async API и `content/*`, исправления `public-api.md`/`platform.md`, раздел README «Проверка и публикация» и E2E-сценарии R4.
- `ServerLogsService` (`WebClient.logs`): `watch` запускает поток серверных логов проекта, `iter_logs` — асинхронный итератор с серверным курсором и продолжением по сохранённому `log_stream_url`, штатным завершением по `idle_timeout` и отменой активного запроса на стороне клиента (`aclose`, `async with`).
- Модели `ServerLogStream` и `ServerLogEntry` со скрытыми в `repr`/`str` путём потока и сообщениями; `validate_log_stream_path` для проверки относительного пути потока `/restapi/serverLogs/v2/...`.
- База знаний `docs/knowledge/logs.md`, раздел README «Логи» и E2E-сценарии R5.
- `TestWidgetService` (`WebClient.test_widget`): `publish` для тестовой публикации проекта в чат-виджете без создания публичного канала, режимы `skip_tests`/`force_deploy` и типизированные ошибки `DeploySyntaxError`/`DeployTestsFailedError` по маркерам R4.
- `TestWidgetChat` и `open_chat`: сессия диалога через `messaging-api` (`start`, `send`, `receive`, `ask`), пропуск служебных конвертов, общий дедлайн и `TestWidgetTimeoutError`; изолированный транспорт хоста виджета без cookie веб-сессии.
- Модели `TestWidget` и `TestWidgetMessage` со скрытыми в `repr`/`str` `script_url` и содержимым сообщений; `validate_test_widget_script_url`; `HttpTransport.derive` с маскированием токена в URL.
- База знаний `docs/knowledge/test-widget.md` и раздел README «Тестовый чат-виджет».
- `ReporterService` (`PublicClient.reporter`): справочники фильтров и их опции, выборки сессий/сообщений/клиентов, статистика (`session_stats`, `message_stats`, `switched_sessions`, `unique_clients`), `automation_report`, асинхронные отчёты (`create_sessions_report`, `create_messages_report`, `create_clients_report`, `create_daily_report`), `wait_for_report`, задачи отчётов, метки сессий/сообщений и эксперименты.
- `ReportFilesService` (`WebClient.report_files`): скачивание файла отчёта веб-сессией по задаче или `fileUrl`; `ReportFile`, `ReportTable` и `parse_report` — разбор CSV и XLSX на стандартной библиотеке без новых зависимостей; `ReportFile`/`ReportTable` скрывают содержимое в `repr`/`str`.
- Модели и константы Reporter API (типизированные фильтры, настройки и задачи отчётов, данные сессий/сообщений/клиентов, метки, эксперименты), ошибки `ReportError`, `ReportGenerationError`, `ReportPlatformError`, `ReportTimeoutError`, `ReportParseError`, валидаторы `validate_report_file_url`/`build_report_file_url`.
- База знаний `docs/knowledge/reports.md`, раздел README «Отчёты и аналитика» и E2E-сценарии R7; отчёт по автоматизации считается через `TRANSFER_TO_OPERATOR`, разметка `AUTOMATION_STATUS` доступна фильтром.
- `AccountService` (`WebClient.accounts`): `list()` — список доступных аккаунтов из `check-authorized` с отметкой активного `is_current` и обновлением кэша резолвера; `switch()` — явное переключение через `select-account` с `product`, возвратом нового активного аккаунта и `AccountSwitchError` при несовпадении.
- Модель `Account` (совместимый алиас `AccountRef`), расширение `AccountResolver` кэшем `AuthorizedSession` с защитой от устаревшего кэша, ошибка `AccountSwitchError`, документация веб-аккаунтов в базе знаний и E2E-сценарий R8.
- `ChatClient` (`jaicp_api_client.chat`): `send`, `send_async`, `get_events` (long polling), `history`, `get_state`, `save_state`; channel-режим (токен в пути на `chat_base_url`) и unified-режим (`BearerAuth` `MESSAGING_API` + `CHAT-API-TOKEN` на `base_url`).
- Модели Chat API (`ChatClientInfo`, `ChatResponse`, `ChatResponseData`, `ChatRequest`, `ChatQuestion`, `ChatEvent`, `ChatEventsPage`, `ChatHistoryMessage`, `ChatHistoryPage`, `ChatState`) с безопасными `repr`/`str`, ошибки `ChatError`, `ChatChannelNotFoundError`, `ChatStateNotFoundError`, `ChatValidationError`, `ChatPlatformError`, перевод кодов `chatadapter.*`.
- База знаний `docs/knowledge/chat.md`, раздел README «Chat API» и E2E-сценарии R9 (channel и unified режимы).
- CI GitHub Actions (Python 3.12/3.13): format, lint, mypy, unit-тесты, pre-commit и сборка пакета; `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`.
- MCP-сервер `mcp_server` (extra `mcp>=1.30,<2`, CLI `jaicp-mcp` и `python -m mcp_server`): stdio и streamable HTTP, сессионный `Runtime`, безопасная сериализация и маскирование секретов, инструменты проектов, каналов, переменных/секретов, NLP Direct, публикации, логов, отчётов и Chat API; глава руководства `docs/manual/mcp-server.md`.
- Workflow публикации в PyPI по тегу `vX.Y.Z` (`.github/workflows/publish.yml`): Trusted Publishing без секретов, environment `pypi` с ручным подтверждением, разделение job `build` и `publish`, SHA-пины actions, PEP 740 attestations, проверка соответствия тега версии и состава артефактов.

### Changed

- Пакет `jaicp-api-client` опубликован в PyPI; README и руководство переведены на установку из PyPI, служебные настройки Trusted Publisher перенесены из README в `docs/conventions/git.md`.
- Публичный URL репозитория в установке/README/`pyproject.toml` (`[project.urls]`), закреплённая версия Ruff в dev-зависимостях и pre-commit, `uv.lock` в индексе; sdist исключает `docs/` и внутренние md-файлы, оставляя запускаемые тесты.

- Пользовательская документация вынесена из README в `docs/manual/`: главы по модулям и сценариям с примерами, полный справочник методов, моделей, перечислений и ошибок; README сокращён до обзора и ссылок; добавлены тесты примеров, ссылок и полноты справочника.

### Fixed

- Пробелы и `\r` по краям значений `JAICP_*` и учётных данных больше не ломают запросы: значения обрезаются, пробельные считаются незаданными.
