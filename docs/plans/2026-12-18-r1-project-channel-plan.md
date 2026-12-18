# R1. Project API и Channel API — план

- Статус: done
- Дата: 2026-12-18
- Ревьювер: plans-reviewer
- Вердикт: approved (2026-12-18)
- Ветка: `feat/r1-project-channel` (правки на месте, в корне репозитория)
- Базовая ветка: `main`
- Дизайн: `docs/plans/2026-12-18-r1-project-channel-design.md`
- Команда тестов: `uv run pytest -m "not e2e" -q`

## Цель

Реализовать `Secret`, `ModelDecodeError`, модели Project/Channel DTO, сервисы `ProjectService` и `ChannelService`, фасад `PublicClient`, экспорты и E2E-сценарий CRUD проекта и канала. Вне рамок: публикация и Async API (R4), переменные среды и секреты проекта (R2), NLU (R3), операторские каналы.

## Отклонения от плана и правки по ревью кода

- T6: `Channel.custom_data` типизирована как `BotChannelCustomData | str | None` — облако в ответе отдаёт строку или объект; в запросе (`ChannelCreate`/`ChannelUpdate`) — только `BotChannelCustomData`. Факт записан в `docs/knowledge/public-api.md`.
- T5: `ExtendedProjectSettings.classification_algorithm_version` типизирована как `int | float | str | None` — облако отдаёт версию числом `1.0`, спецификация описывает строку; факт записан в `docs/knowledge/public-api.md`.
- T11: в публичные экспорты добавлен `ProjectSettings` (используется в примере README и E2E).
- Ревью кода: обязательные поля `Project`/`Channel`/`RepositoryReference` приведены к дизайну (без значений по умолчанию); добавлены тесты ключей JSON-схем и маппинга ошибок канала; `ChannelCreate`/`ChannelUpdate`/`GitRepositoryConnection` принимают `Secret` или `str`; сортировка нормализует строковое значение `ProjectSortField` с `ConfigurationError` на неизвестное; пустой `access_token` в `update` — `ConfigurationError` до запроса; `Secret` получил JSON-схему для `model_json_schema`.

## Влияние на публичный API

См. раздел «Влияние на публичный API» дизайна: расширяется `jaicp_api_client.__all__`, `errors.py` дополняется `ModelDecodeError`, ядро R0 не переписывается, зависимости не добавляются, версия остаётся `0.0.1`.

## Задачи

### T1. Маскирующая обёртка `Secret`

- Файлы: `src/jaicp_api_client/secrets.py`, `tests/unit/test_secrets.py`
- Шаги: 1) падающие тесты: `repr`/`str`/f-string дают `<secret>`, для `None`/`""` — `<empty secret>` и `bool` ложен, `reveal()` возвращает значение, сравнение только с `Secret` (с `str` — `NotImplemented`/`False`), присваивание атрибутов запрещено, pydantic-поле `Secret | None` принимает `str`/`None`, `repr(model)` маскирует, `model_dump()` раскрывает значение (зафиксировано); 2) класс `Secret` с `__slots__` и pydantic-схемой.
- Проверка: `uv run pytest tests/unit/test_secrets.py -q`
- Готово, когда: тесты зелёные, `ImportError` до реализации подтверждён, публичные классы и методы имеют русские docstring'и.

### T2. Ошибка разбора модели `ModelDecodeError`

- Файлы: `src/jaicp_api_client/errors.py`, `tests/unit/test_errors.py`
- Шаги: 1) падающие тесты: атрибуты `model`, `field_path`; `str(exc)` содержит имя модели, путь и тип ошибки, но не значение поля; 2) класс `ModelDecodeError(JaicpError)` с русским docstring.
- Проверка: `uv run pytest tests/unit/test_errors.py -q`
- Готово, когда: тесты зелёные, существующие тесты ошибок не сломаны, docstring есть.

### T3. Базовая модель `ApiModel` и разбор ответа

- Файлы: `src/jaicp_api_client/models/__init__.py`, `src/jaicp_api_client/models/base.py`, `tests/unit/test_models_base.py`
- Шаги: 1) падающие тесты: `ApiModel` принимает snake_case и camelCase, сохраняет лишние поля, `parse_into` разбирает словарь и превращает `pydantic.ValidationError` в `ModelDecodeError` (путь через точки, без значений; для строки/списка/`None` вместо объекта — `field_path=None`); 2) `ApiModel` и `parse_into`, реэкспорт из `models/__init__.py`.
- Проверка: `uv run pytest tests/unit/test_models_base.py -q`
- Готово, когда: тесты зелёные, docstring'и есть.

### T4. Константы перечислений и пагинация

- Файлы: `src/jaicp_api_client/models/enums.py`, `src/jaicp_api_client/models/pagination.py`, `src/jaicp_api_client/models/__init__.py`, `tests/unit/test_models_pagination.py`
- Шаги: 1) падающие тесты: константы перечислений (`KNOWN_CHANNEL_TYPES`, `REPOSITORY_AUTH_TYPES`, `BOT_CHANNELS_TYPES`, `CALLS_BOT_CHANNEL_TYPES`, `CLASSIFICATION_ALGORITHMS`, `PROJECT_CATEGORIES`, `ENVIRONMENTS`, `LOCALES`, `PROJECT_WARNINGS`) содержат ожидаемые значения; `ProjectSortField` — `StrEnum` со значениями `short_name`, `name`, `last_modification_time`; `Pagination` разбирается из `{"pageNum", "pageSize", "totalCount"}`; 2) реализация, реэкспорт из `models/__init__.py`.
- Проверка: `uv run pytest tests/unit/test_models_pagination.py -q`
- Готово, когда: тесты зелёные, docstring'и есть.

### T5. Модели Project DTO

- Файлы: `src/jaicp_api_client/models/project.py`, `src/jaicp_api_client/models/__init__.py`, `tests/unit/fixtures/project.json`, `tests/unit/fixtures/project_list.json`, `tests/unit/test_models_project.py`
- Шаги: 1) фикстуры — санитизированные ответы облака с синтетическими значениями; падающие тесты: разбор `project.json` и `project_list.json`, недокументированные поля сохраняются, `repository`, `project_settings_data`, `extended_settings`, `jaicf` разбираются во вложенные модели; секреты `GitRepositoryConnection.password`, `MlpSettings.mlp_access_key`, `JaicfParams.external_bot_token` — `Secret` (в `Project.repository` типа `GitRepositoryConnectionRead` поля `password` нет, только `url`, `login`, `auth_type`, `just_ai_key`); `ProjectCreate` без необязательных полей даёт только `{"name": ...}`; `ProjectCreate`/`ProjectUpdate` с `project_settings` дампит ключ `projectSettingsData`; явные алиасы `classicMLSettings`, `kernel_sizes`, `C`; ключи `model_json_schema(by_alias=True)` сверяются с эталонным списком; ответ без обязательного поля `projects` или `paging` даёт `ModelDecodeError` с путём поля; 2) модели `GitRepositoryConnection`, `GitRepositoryConnectionRead`, `ProjectTemplate`, `GitIntegration`, `Cleanup`, `TelephonyParams`, `SoftValidationSettings`, `StsSettings`, `CnnSettings`, `ClassicMLSettings`, `LogregSettings`, `MlpSettings`, `NluActionDescription`, `ExternalNluSettings`, `ExtendedProjectSettings`, `ProjectSettings`, `TagLabel`, `ProjectChannelLink`, `JaicfParams`, `Project`, `ProjectCreate`, `ProjectUpdate`, `ProjectList`; реэкспорт из `models/__init__.py`.
- Проверка: `uv run pytest tests/unit/test_models_project.py -q`
- Готово, когда: тесты зелёные, docstring'и есть.

### T6. Модели Channel DTO и телефонии

- Файлы: `src/jaicp_api_client/models/telephony.py`, `src/jaicp_api_client/models/channel.py`, `src/jaicp_api_client/models/__init__.py`, `tests/unit/fixtures/channel.json`, `tests/unit/fixtures/channel_list.json`, `tests/unit/test_models_channel.py`
- Шаги: 1) фикстуры — санитизированные ответы облака; падающие тесты: разбор `channel.json`/`channel_list.json`, `access_token`/`verify_token`/`application_token` — `Secret` и не видны в `repr`; `chatWidgetParams` и вложенные объекты разбираются; `custom_data` разбирается в `BotChannelCustomData` с `chat_api`; `ChannelCreate` и `ChannelUpdate` дампят только заданные поля, `is_block` → `isBlock`, `hide_powered_by_just_ai` → `hidePoweredByJustAI`; `RepositoryReference` и `ChannelList`; ключи `model_json_schema(by_alias=True)`; 2) модели `RepositoryReference`, `ChatWidgetParams`, `ChatWidgetOptions` и вложенные, `BotChannelCustomData`, `ChatApiCustomData`, `AudioToken`, `AsrConfig`, `SpeechProvider` и варианты, `TtsConfig` и варианты, `NoiseConfig`, `AsrTtsDiagnosticModeConfig`, `InternalTrunkConfig`, `TelephonyConfig`, `BotChannelTelephonyParams`, `Channel`, `ChannelCreate`, `ChannelUpdate`, `ChannelList`; реэкспорт из `models/__init__.py`.
- Проверка: `uv run pytest tests/unit/test_models_channel.py -q`
- Готово, когда: тесты зелёные, docstring'и есть.

### T7. `ProjectService`

- Файлы: `src/jaicp_api_client/services/__init__.py`, `src/jaicp_api_client/services/projects.py`, `tests/unit/test_projects_service.py`
- Шаги: 1) падающие тесты через `HttpTransport` + `httpx.MockTransport`: `list` передаёт `page`/`size` и не передаёт `sortingField`; клиентская сортировка по каждому полю и направлению, строки — `casefold`, `descending` без `sort_by` → `ConfigurationError`; валидация `page < 0`, `size < 1`, `project_id <= 0`, пустого `short_name` и `name` в `clone` → `ConfigurationError`; `get`, `get_by_short_name` (кодирование сегмента, отказ для `/`, `\`, `.`, `..`), `create`, `update` (тело содержит `projectSettingsData`), `delete` возвращает `Project`, `clone` передаёт `name`; ошибки 400 → `ApiError`, 404 → `NotFoundError`, 401 → `AuthenticationError`, 500 → `ServerError` пробрасываются; 2) реализация, реэкспорт сервисов из `services/__init__.py`.
- Проверка: `uv run pytest tests/unit/test_projects_service.py -q`
- Готово, когда: тесты зелёные, docstring'и есть.

### T8. `ChannelService`: список, чтение, создание, удаление

- Файлы: `src/jaicp_api_client/services/channels.py`, `tests/unit/test_channels_service.py`
- Шаги: 1) падающие тесты через `MockTransport`: `list(project_id)` передаёт `projectId` и разбирает конверт `{"items": [...]}`; неверный конверт → `ModelDecodeError(model="ChannelList", field_path="items")`; `get`, `get_by_bot_id` (проверка и кодирование сегмента), `create(project_id, payload)` передаёт `projectId` и тело, `delete`; валидация `project_id <= 0`, `channel_id <= 0`, пустого `bot_id` и `bot_id` с `/`, `\`, `.`, `..` → `ConfigurationError`; 400/404/401/500 маппятся; 2) реализация.
- Проверка: `uv run pytest tests/unit/test_channels_service.py -q`
- Готово, когда: тесты зелёные, docstring'и есть.

### T9. `ChannelService.update` со слиянием

- Файлы: `src/jaicp_api_client/services/channels.py`, `tests/unit/test_channels_service.py`
- Шаги: 1) падающие тесты: `update` делает `GET`, затем `PUT` с телом, где `accessToken` и `channelName` взяты из текущего канала; поля payload перекрывают их; `channel_name=None` и `access_token=None` не меняют значения; явно переданное `None` в остальных полях уходит как `null`; read-only и недокументированные поля в тело не попадают; `channel_id <= 0` → `ConfigurationError`; 2) реализация слияния по дизайну.
- Проверка: `uv run pytest tests/unit/test_channels_service.py -q`
- Готово, когда: тесты зелёные, docstring'и есть.

### T10. Фасад `PublicClient`

- Файлы: `src/jaicp_api_client/client.py`, `tests/unit/test_client.py`
- Шаги: 1) падающие тесты: `__init__` требует `JaicpConfig` и `BearerAuth`, при `WebSessionAuth` (или другом не-`BearerAuth`) — `ConfigurationError`; создаёт транспорт и сервисы; `from_transport` использует внешний транспорт и не закрывает его; `aclose` закрывает только созданный транспорт; контекстный менеджер; при вызовах сервисов через фасад с `caplog` на DEBUG в логах нет ни значения `access_token`, ни секрета из `extra`-ключа `custom_data`; 2) реализация.
- Проверка: `uv run pytest tests/unit/test_client.py -q`
- Готово, когда: тесты зелёные, docstring'и есть.

### T11. Публичные экспорты

- Файлы: `src/jaicp_api_client/__init__.py`, `tests/unit/test_package.py`
- Шаги: 1) падающий тест: новые имена в `__all__` импортируются из `jaicp_api_client`, существующие имена R0 на месте; 2) экспорты (реэкспорты в `models/__init__.py` и `services/__init__.py` уже сделаны в T4–T8).
- Проверка: `uv run pytest tests/unit/test_package.py -q`
- Готово, когда: тесты зелёные.

### T12. E2E-сценарий проекта и канала

- Файлы: `tests/e2e/test_r1_e2e.py`
- Шаги: 1) тест проекта: создать `e2e-<uuid>` с `project_settings` (проверить, что язык/настройки применились; при отказе платформы зафиксировать факт в `docs/knowledge/public-api.md` и скорректировать модель/тест, отразив отклонение в плане), прочитать по id и по short name, изменить описание, клонировать, найти в списке обходом страниц, удалить оба проекта через `delete` с разбором ответа в `Project` в `finally`; 2) тест канала: создать `CHAT_API` в тестовом проекте, прочитать по id и по `botId`, `update` (имя, ветка `main`, `is_auto_deploy`), убедиться, что недокументированные поля сохранились, удалить канал через `delete`, разобрать ответ в `Channel` и проверить `is_removed is True`, затем удалить проект в `finally`; полный разбор каждого ответа.
- Проверка: экспортировать в окружение `JAICP_BASE_URL` и `JAICP_TOKEN` (и `JAICP_CA_BUNDLE`, если нужен); `uv run pytest tests/e2e -m e2e -q`
- Готово, когда: 2 новых E2E и 2 старых bearer E2E прошли на облачном инстансе (web-тест проходит с `JAICP_EMAIL`/`JAICP_PASSWORD` или пропускается без них), в аккаунте не осталось `e2e-` проектов.

### T13. Документация: README и CHANGELOG

- Файлы: `README.md`, `CHANGELOG.md`
- Шаги: 1) в `README.md` — раздел «Проекты и каналы» с примером `PublicClient(config=..., auth=BearerAuth(...))` и оговорками про `model_dump()` и `custom_data`; 2) в `CHANGELOG.md` — записи в `[Unreleased]`.
- Проверка: `uv run pre-commit run --all-files`
- Готово, когда: хуки зелёные, пример в README соответствует фактическому API.

### T14. Документация: база знаний

- Файлы: `docs/knowledge/public-api.md`
- Шаги: 1) снять статусы «требует проверки» по фактам, подтверждённым E2E (включая `projectSettingsData` в `POST`, если проба прошла).
- Проверка: `uv run pre-commit run --all-files`
- Готово, когда: хуки зелёные, все факты R1 имеют дату и статус проверки.

### T15. Финальная проверка

- Файлы: без изменений кода; при необходимости правки по замечаниям ревью.
- Шаги: 1) `uv run ruff format --check .`; 2) `uv run ruff check .`; 3) `uv run mypy`; 4) `uv run pytest -m "not e2e" -q`; 5) E2E-прогон (переменные `JAICP_BASE_URL`, `JAICP_TOKEN` в окружении); 6) `uv run pre-commit run --all-files`; 7) новое ревью кода субагентом; 8) после аппрува ревью кода — статус R1 «готов» и дата «Обновлён» в `docs/plans/roadmap.md`, статус плана `done`.
- Проверка: все команды из шагов 1–6.
- Готово, когда: все проверки зелёные, ревью кода `approved`, план и roadmap обновлены.
