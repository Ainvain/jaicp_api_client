# R2. Настройки проекта — план

- Статус: done
- Дата: 2026-12-18
- Ревьювер: plans-reviewer
- Вердикт: approved (2026-12-18)
- Ветка: `feat/r2-project-settings` (правки на месте, в корне репозитория)
- Базовая ветка: `main`
- Дизайн: `docs/plans/2026-12-18-r2-project-settings-design.md`
- Команда тестов: `uv run pytest -m "not e2e" -q`

## Цель

Реализовать общий модуль валидации, `parse_list_into`, multipart в транспорте, модели и сервисы веб-контура (`EnvVarsService`, `SecretsService`, `ProjectBackupService`, `AccountResolver`), фасад `WebClient`, публичные экспорты, Git-тесты, E2E-сценарии и документацию. Вне рамок: OAuth-интеграции Git, `reveal-secrets`, публикация и логи (R4–R5), выбор аккаунта (R7).

## Отклонения от плана

- T1: в `validation.py` добавлена функция `reveal_secret_value(value, field)` — общая проверка и раскрытие `Secret | str` для `EnvVarsService` и `SecretsService`, чтобы не дублировать её в двух сервисах.
- T7: при отсутствии переменной в `update(is_exported=None)` сервис возбуждает `NotFoundError` с `status_code=404` и путём списка (без HTTP-запроса к платформе).
- T10: проверка заголовка `Product: botadmin` смотрит в `_default_headers` транспорта, созданного `WebClient.__init__`.
- Правки по ревью кода: `WebClient.__init__` проверяет тип `JaicpConfig` → `ConfigurationError`; локальный `_reveal` в `services/channels.py` заменён на `validation.reveal_secret_value`; в тестах backup добавлены 406 для экспорта и ошибки импорта; E2E проверяет файлы архива (`project/nlu.json`, `project/src/*`) до и после импорта, а `logout` защищён `try/finally` с обязательным закрытием внешнего клиента; README дополнен (статус, переменные E2E, путь импорта Git-моделей).

## Влияние на публичный API

См. раздел дизайна: новые экспорты `WebClient`, `EnvVarsService`, `SecretsService`, `ProjectBackupService`, `EnvVar`, `SecretMetadata`, `AccountResolver`; аддитивный параметр `files` в `HttpTransport.request`/`request_json`; `parse_list_into` реэкспортируется только из `models/__init__.py` (как `parse_into`), в `jaicp_api_client.__all__` не входит; внутренний перенос проверок в `validation.py` без изменения публичного API R1; версия `0.0.1`, `[Unreleased]` в CHANGELOG. <!-- pragma: allowlist secret -->

## Задачи

### T1. Общий модуль проверок аргументов

- Файлы: `src/jaicp_api_client/validation.py`, `tests/unit/test_validation.py`
- Шаги: 1) падающие тесты: `validate_positive_id` отклоняет `0` и отрицательные с `ConfigurationError`, принимает положительные; `validate_path_segment` отклоняет пустую строку и строку из одних пробелов, `.`, `..`, `/`, `\`, а внутренние пробелы кодирует через `quote(..., safe="")` (пробел → `%20`); 2) реализация функций с русскими docstring'ами.
- Проверка: `uv run pytest tests/unit/test_validation.py -q`
- Готово, когда: тесты зелёные, `ImportError` до реализации подтверждён.

### T2. Переиспользование проверок в сервисах R1

- Файлы: `src/jaicp_api_client/services/projects.py`, `src/jaicp_api_client/services/channels.py`
- Шаги: 1) заменить приватные `_validate_id`/`_validate_segment` на импорт из `validation.py`, убрать дубли; 2) прогнать существующие тесты сервисов.
- Проверка: `uv run pytest tests/unit/test_projects_service.py tests/unit/test_channels_service.py -q`
- Готово, когда: тесты R1 зелёные без изменений в них, дублирования проверок нет.

### T3. Разбор JSON-массивов

- Файлы: `src/jaicp_api_client/models/base.py`, `tests/unit/test_models_base.py`, `src/jaicp_api_client/models/__init__.py`
- Шаги: 1) падающие тесты: `parse_list_into(Model, [dict, dict])` возвращает список моделей; не-массив (`dict`, строка, `None`) → `ModelDecodeError(model="list[Model]", field_path=None)`; ошибка элемента → `model="list[Model]"`, путь `[i].field` и тип ошибки, без значения; 2) реализация и реэкспорт из `models/__init__.py`.
- Проверка: `uv run pytest tests/unit/test_models_base.py -q`
- Готово, когда: тесты зелёные, `parse_into` не изменён.

### T4. Multipart в транспорте

- Файлы: `src/jaicp_api_client/http/transport.py`, `tests/unit/test_transport.py`
- Шаги: 1) падающие тесты: `request("POST", path, files={"file": ("a.zip", b"data", "application/zip")})` даёт `Content-Type: multipart/form-data; boundary=...`, тело содержит имя поля `file`, filename `a.zip`, `application/zip` и байты; `json` вместе с `files` → `ConfigurationError`; `request_json` с `files` разбирает JSON-ответ; при 401-повторе multipart-запрос пересобирается с теми же файлами; при ретрае идемпотентного метода (`PUT` с `files`, ответ 503 → 200) запрос пересобирается с теми же байтами; при `files=None` прежнее поведение; 2) реализация параметра `files: Mapping[str, tuple[str, bytes, str]] | None = None` в `request` и `request_json`, docstring'и обоих методов дополнены описанием `files`.
- Проверка: `uv run pytest tests/unit/test_transport.py -q`
- Готово, когда: тесты зелёные, существующие тесты транспорта не сломаны.

### T5. Модели веб-контура

- Файлы: `src/jaicp_api_client/web/__init__.py`, `src/jaicp_api_client/web/models.py`, `tests/unit/test_web_models.py`
- Шаги: 1) падающие тесты: `EnvVar` разбирает элемент из `web-api.md` (`creationDate`/`updateDate` — epoch-мс → `datetime` UTC, `env_var_value` — `Secret`, не виден в `repr`); `SecretMetadata` разбирает ISO-дату (с `Z` и без смещения → UTC), нечисловая дата envvar → `ModelDecodeError`; `AuthorizedSession` читает `userData.accountId`, `accounts` необязателен, лишние поля сохраняются; ключи `model_json_schema(by_alias=True)` совпадают с ожидаемыми; 2) реализация моделей и реэкспорт из `web/__init__.py`.
- Проверка: `uv run pytest tests/unit/test_web_models.py -q`
- Готово, когда: тесты зелёные, docstring'и есть.

### T6. Резолвер аккаунта

- Файлы: `src/jaicp_api_client/web/account.py`, `tests/unit/test_web_account.py`
- Шаги: 1) падающие тесты через `MockTransport`: первый `resolve()` шлёт `GET /api/accountsadmin/c/authorization/check-authorized` и возвращает `userData.accountId`; повторный вызов запросов не делает; явный `account_id` возвращается без запроса, `account_id <= 0` → `ConfigurationError`; параллельные `resolve()` делают один запрос; ошибка сети/формы не кэшируется и следующий вызов повторяет запрос; ответ без `accountId` → `ModelDecodeError`; 2) реализация с `asyncio.Lock`.
- Проверка: `uv run pytest tests/unit/test_web_account.py -q`
- Готово, когда: тесты зелёные, docstring'и есть.

### T7. Сервис переменных среды

- Файлы: `src/jaicp_api_client/web/envvars.py`, `tests/unit/test_web_envvars.py`
- Шаги: 1) падающие тесты через `MockTransport` и `AccountResolver` с явным `account_id`: `list` шлёт `GET /api/editorbe/accounts/{accountId}/projects/{short}/envvars` и разбирает массив; `create` шлёт `POST .../envvars/{name}` с `{"envVarValue": ..., "isExported": false}`; `update` с заданным `is_exported` шлёт его; `update` с `is_exported=None` делает `GET` списка, находит переменную и шлёт её текущий `exported`, а при отсутствии — `NotFoundError` до `PUT`; `delete` шлёт `DELETE .../envvars/{name}`; `apply` шлёт `PUT .../envvars/apply`; `auto_apply` по умолчанию `False` (нет `apply`), `True` у сервиса и `auto_apply=True/False` в вызове (перекрытие); имя и short name кодируются; пустые `project_short_name`/`name`/`value` → `ConfigurationError`; ошибки 400/404/500 пробрасываются; значения не попадают в `caplog`; 2) реализация с русскими docstring'ами.
- Проверка: `uv run pytest tests/unit/test_web_envvars.py -q`
- Готово, когда: тесты зелёные, docstring'и есть.

### T8. Сервис секретов

- Файлы: `src/jaicp_api_client/web/secrets.py`, `tests/unit/test_web_secrets.py`
- Шаги: 1) падающие тесты через `MockTransport`: `list` шлёт `GET /api/integrationadapter/v1/accounts/{accountId}/projects/{short}/secrets` и разбирает метаданные; `create` шлёт `POST .../secrets/{name}` с `{"secretValue": ...}`; `update` шлёт `PUT`; `delete` шлёт `DELETE`; значения не видны в `repr`/логах; валидация пустых аргументов и кодирование сегментов; ошибки маппятся; 2) реализация без методов раскрытия секретов.
- Проверка: `uv run pytest tests/unit/test_web_secrets.py -q`
- Готово, когда: тесты зелёные, docstring'и есть.

### T9. Сервис резервной копии

- Файлы: `src/jaicp_api_client/web/backup.py`, `tests/unit/test_web_backup.py`
- Шаги: 1) падающие тесты через `MockTransport`: `export_project` шлёт `GET /api/editorbe/accounts/{accountId}/projects/{short}/content/export` с `Accept: application/octet-stream` и возвращает байты ответа; `export_to_file` пишет файл и возвращает путь, ошибка ОС пробрасывается; `import_project` шлёт `POST /api/editorbe/accounts/{accountId}/projects/{short}/content/import`, с `bytes` — multipart с именем `project.zip` и `application/zip`, с `Path` — имя файла из пути; query `commit=false` по умолчанию и `commit=true`; отсутствующий `Path` → `ConfigurationError` до запроса; пустой short name → `ConfigurationError`; ошибки 406/404/500 пробрасываются; 2) реализация с русскими docstring'ами.
- Проверка: `uv run pytest tests/unit/test_web_backup.py -q`
- Готово, когда: тесты зелёные, docstring'и есть.

### T10. Фасад `WebClient`

- Файлы: `src/jaicp_api_client/web/client.py`, `src/jaicp_api_client/web/__init__.py`, `tests/unit/test_web_client.py`
- Шаги: 1) падающие тесты: `__init__` требует `JaicpConfig` и `WebSessionAuth` (иначе `ConfigurationError`), создаёт сервисы `envvars`/`secrets`/`backup`; `auto_apply_envvars` по умолчанию `False` (передан в `EnvVarsService`), явный `account_id` доходит до сервисов; созданный в `__init__` транспорт шлёт заголовок `Product: botadmin`; `from_transport` не закрывает внешний транспорт и не добавляет заголовки сам; `aclose`/контекст закрывают только собственный транспорт; `account_id()` возвращает значение резолвера; 2) реализация. <!-- pragma: allowlist secret -->
- Проверка: `uv run pytest tests/unit/test_web_client.py -q`
- Готово, когда: тесты зелёные, docstring'и есть.

### T11. Публичные экспорты R2

- Файлы: `src/jaicp_api_client/__init__.py`, `tests/unit/test_package.py`
- Шаги: 1) падающий тест: `WebClient`, `EnvVarsService`, `SecretsService`, `ProjectBackupService`, `EnvVar`, `SecretMetadata`, `AccountResolver` в `__all__` и импортируются; имена R0/R1 на месте; 2) экспорты.
- Проверка: `uv run pytest tests/unit/test_package.py -q`
- Готово, когда: тесты зелёные.

### T12. Git-поля публичного API

- Файлы: `tests/unit/test_git_models.py`
- Шаги: 1) тесты: `ProjectCreate` с `git_repository` (`url`, `login`, `password`, `auth_type`, `just_ai_key`) и `git_integration` дампит `gitRepository`/`gitIntegration` с раскрытым паролем и без не переданных полей; пароль и ключ маскируются в `repr`; `Project` разбирает `repository` и `warnings` (`GITHUB_WRONG_ACCOUNT_TOKEN`); `ChannelCreate`/`ChannelUpdate` с `repository_reference` дампят `repositoryReference`; 2) если тест падает — это отклонение от дизайна: правка плана до правки кода (файлы задачи — только тест). <!-- pragma: allowlist secret -->
- Проверка: `uv run pytest tests/unit/test_git_models.py -q`
- Готово, когда: тесты зелёные.

### T13. E2E-сценарии R2

- Файлы: `tests/e2e/test_r2_e2e.py`
- Шаги: 1) фикстура собирает внешний `httpx.AsyncClient`, `WebSessionAuth`, `HttpTransport.from_config(config, contour="web", auth=web_auth, default_headers={"Product": "botadmin"}, client=client)` и `WebClient.from_transport(transport)`; в `finally` — удаление проектов через `PublicClient`, `logout` и закрытие клиента; 2) envvars: создать с `is_exported=True` и `auto_apply=False` → `published=False`; `apply()` → `published=True`; `update` без `is_exported` → значение изменилось, `exported=True` сохранилось; `update`/`delete` с `auto_apply=True`; 3) secrets: создать, список метаданных, ротация, удаление; значение не выводится; 4) backup: экспорт zip (проверить `descriptor.json` с переменной), импорт в новый проект с `commit=False`, проверить переменную и файлы.
- Проверка: экспортировать `JAICP_BASE_URL`, `JAICP_TOKEN`, `JAICP_EMAIL`, `JAICP_PASSWORD` (отдельная тестовая учётная запись); `uv run pytest tests/e2e -m e2e -q`
- Готово, когда: все E2E прошли на облачном инстансе, `e2e-` проектов не осталось.

### T14. Документация

- Файлы: `README.md`, `CHANGELOG.md`, `docs/knowledge/web-api.md`
- Шаги: 1) в `README.md` — раздел о веб-контуре: `WebClient`, переменные среды (пример с `auto_apply`/`apply`), секреты, экспорт/импорт, сценарий Git через `PublicClient`, предупреждения про нестабильные endpoints, незашифрованный архив и `model_dump()`; 2) `CHANGELOG.md` — записи в `[Unreleased]`; 3) `docs/knowledge/web-api.md` — снять «требует проверки» по подтверждённым E2E фактам и дополнить, если пробы что-то уточнили.
- Проверка: `uv run pre-commit run --all-files`
- Готово, когда: хуки зелёные, примеры соответствуют API.

### T15. Финальная проверка

- Файлы: `docs/plans/roadmap.md`, `docs/plans/2026-12-18-r2-project-settings-plan.md`; при необходимости — правки кода по замечаниям ревью.
- Шаги: 1) `uv run ruff format --check .`; 2) `uv run ruff check .`; 3) `uv run mypy`; 4) `uv run pytest -m "not e2e" -q`; 5) E2E-прогон; 6) `uv run pre-commit run --all-files`; 7) новое ревью кода субагентом; 8) после аппрува — статус R2 «готов» и дата в `docs/plans/roadmap.md`, статус плана `done`.
- Проверка: все команды из шагов 1–6.
- Готово, когда: все проверки зелёные, ревью кода `approved`, план и roadmap обновлены.
