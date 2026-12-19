# R4. Проверка и публикация: деплой, Async API и загрузка кода — план

- Статус: done
- Дата: 2026-12-19
- Ревизия: 4 (уточнение после E2E: `get_events(timeout=0)` не отдаёт события; фоновые тесты нестабильны в async-событии, typed-провал тестов проверяется в режиме «сначала тесты»)
- Ревьювер: ревьювер планов (субагент)
- Ревью кода: approved (2026-12-19, отдельный субагент)
- Вердикт: approved (2026-12-19, ревизия 2)
- Ветка: `feat/r4-deploy` (правки на месте, в корне репозитория)
- Базовая ветка: `main`
- Дизайн: `docs/plans/2026-12-19-r4-deploy-design.md`
- Команда тестов: `uv run pytest -m "not e2e" -q`

## Цель

Реализовать публичный деплой в канал через `POST /api/v1/async/bot-channels/deploy`
и `AsyncEventService` (`GET /api/v1/async/events`), ожидание с типизированными
ошибками (`DeploySyntaxError`, `DeployTestsFailedError`, `DeployPlatformError`,
`DeployTimeoutError`), загрузку кода локального проекта через
`WebClient.content` (`tree`, `read_file`, `write_file`, `delete_file`, `push`),
экспорты, документацию и E2E. Вне рамок: линтер/`validate`, веб-`publish/history`,
zip-билдер и smart-sync, логи R5, отчёты R6, выбор аккаунта R7, чат R8, MCP R9.

## Влияние на публичный API

Новые экспорты `jaicp_api_client`: `AsyncEventService`, `DeployService`,
`DeployRequest`, `DeployHandle`, `DeploymentResult`, `AsyncEvent`,
`DeploySyntaxIssue`, `DeployTestError`, `DeployError`, `DeploySyntaxError`,
`DeployTestsFailedError`, `DeployPlatformError`, `DeployTimeoutError`,
`ContentTree`, `ContentFileInfo`, `ContentFile`, `ProjectContentService`.
Аддитивно: `PublicClient.async_events`/`deploy`, `WebClient.content`,
`HttpTransport.request(..., timeout: httpx.Timeout)` и
`HttpTransport.timeout_with_read(read_timeout)`, `validate_file_path`,
`epoch_ms_to_datetime` в `models/base.py` (используется `nlp/models.py`).
R0–R3 по поведению не переписываются; новых зависимостей нет; версия `0.0.1`;
записи в `[Unreleased]` `CHANGELOG.md`.

## Архитектура (кратко)

- `models/deploy.py` — модели запроса/результата деплоя, Async API и ошибок разбора.
- `services/async_events.py` — `AsyncEventService` (транспорт публичного контура).
- `services/deploy.py` — `DeployService`: запуск, ожидание, классификация и парсеры.
- `web/content.py` — `ProjectContentService` (транспорт веб-контура + `AccountResolver`).
- `client.py`/`web/client.py` привязывают сервисы, `__init__.py`/подпакеты реэкспортируют.

## Задачи

### T1. Транспорт: `httpx.Timeout` и `timeout_with_read`

- Файлы: `src/jaicp_api_client/http/transport.py`, `tests/unit/test_transport.py`
- Шаги: 1) падающие тесты: `request`/`request_json` принимают `httpx.Timeout`
  (например, read-таймаут передаётся в запрос; MockTransport/`request.extensions`
  или проверка сборки запроса); `timeout_with_read(read_timeout)` возвращает
  `httpx.Timeout`, у которого изменён только `read`, а `connect`/`write`/`pool`
  взяты из `JaicpConfig`; неположительные/неверные float или фазы `httpx.Timeout`
  дают `ConfigurationError`; прежнее поведение float `timeout` сохранено;
  2) реализация: тип `timeout: float | httpx.Timeout | None`, проверка в
  `_validate_request_args` (float > 0; все фазы `httpx.Timeout` > 0),
  `_send_once` передаёт значение в `build_request`, метод `timeout_with_read`.
- Проверка: `uv run pytest tests/unit/test_transport.py -q`
- Готово, когда: тесты зелёные, существующие тесты транспорта не изменены.

### T2. Общий помощник `epoch_ms_to_datetime`

- Файлы: `src/jaicp_api_client/models/base.py`, `src/jaicp_api_client/nlp/models.py`, `tests/unit/test_models_base.py`
- Шаги: 1) падающие тесты в `test_models_base.py`: `epoch_ms_to_datetime` переводит
  epoch-мс в UTC `datetime`, `None`/отсутствие и `0` → `None`, aware `datetime`
  возвращает как есть, naive `datetime` получает UTC (поведение R3),
  `bool`/строка/нечисловое → `ValueError`;
  2) реализация в `models/base.py`; `nlp/models.py` использует её вместо
  приватного `_epoch_ms_to_datetime` без изменения поведения R3.
- Проверка: `uv run pytest tests/unit/test_models_base.py tests/unit/test_nlp_models.py tests/unit/test_nlp_training.py -q`
- Готово, когда: тесты зелёные, тесты R3 не изменены.

### T3. Валидация пути файла

- Файлы: `src/jaicp_api_client/validation.py`, `tests/unit/test_validation.py`
- Шаги: 1) падающие тесты: `validate_file_path` принимает `"/src/main.sc"` и
  возвращает строку без кодирования; отклоняет не-строку, пустой/пробельный путь,
  `"/"`, путь без ведущего `/`, завершающий `/` (`"/src/"`), `//`, сегменты `.`
  и `..`, обратный слэш `\` и управляющие символы (`\x00`, `\n`); 2) реализация с
  русским docstring.
- Проверка: `uv run pytest tests/unit/test_validation.py -q`
- Готово, когда: тесты зелёные, существующие проверки валидации не изменены.

### T4. Модели деплоя и Async API

- Файлы: `src/jaicp_api_client/models/deploy.py`, `src/jaicp_api_client/models/__init__.py`, `tests/unit/test_deploy_models.py`
- Шаги: 1) падающие тесты: `DeployRequest.model_dump(by_alias=True)` содержит все
  шесть camelCase-полей (`projectShortName`, `botId`, `forceDeploy`,
  `skipNotifications`, `skipTests`, `runTestsInBackground`) с `false` по умолчанию;
  `DeploymentResult` разбирает `startDate`/`finishDate` epoch-мс → UTC, `0` → `None`,
  `bool`/строка → `ModelDecodeError`, сохраняет `userId`/`userLogin` в `model_extra`,
  `repr` и `str` не содержат `output`/`userLogin`; `AsyncEvent` разбирает даты
  `requestTime`/`responseTime` (ISO с пробелом/`T`, naive → UTC, пустая строка →
  `None`, неверная строка → `ModelDecodeError`), `error` словарём/строкой/`None`,
  неверный тип `error` → `ModelDecodeError`, `payload` любого типа допускается,
  `repr` и `str` не содержат `payload`/`error`; `DeployHandle`,
  `DeploySyntaxIssue`, `DeployTestError`; модели реэкспортированы из
  `jaicp_api_client.models`; 2) реализация моделей с `extra="allow"`.
- Проверка: `uv run pytest tests/unit/test_deploy_models.py -q`
- Готово, когда: тесты зелёные, `repr`/`str` не раскрывают `output`/`payload`/`error`.

### T5. Типизированные ошибки публикации

- Файлы: `src/jaicp_api_client/errors.py`, `tests/unit/test_errors.py`
- Шаги: 1) падающие тесты: `DeployError`, `DeploySyntaxError`
  (`issues`, `status="deployFailed"`), `DeployTestsFailedError`
  (`test_errors`, `status="testFailed"`), `DeployPlatformError` (`error_code`,
  `error_message`), `DeployTimeoutError` (`timeout`); `DeployError` и наследники
  (кроме таймаута) принимают `request_id`/`task_id`/`status`/`output`,
  `DeployTimeoutError` — `request_id` и `timeout`; последовательности копируются
  в список;
  `str(exc)`/`repr(exc)` содержат только общее сообщение, не содержат `output`,
  `error_message`, `issues`; 2) реализация; импорт `DeploySyntaxIssue`/`DeployTestError`
  только под `TYPE_CHECKING` (без цикла).
- Проверка: `uv run pytest tests/unit/test_errors.py -q`
- Готово, когда: тесты зелёные, циклов импорта нет, прежние ошибки не изменены.

### T6. `AsyncEventService`

- Файлы: `src/jaicp_api_client/services/async_events.py`, `src/jaicp_api_client/services/__init__.py`, `tests/unit/test_async_events.py`
- Шаги: 1) падающие тесты через `HttpTransport` + `MockTransport`: `get_events`
  шлёт `GET /api/v1/async/events` только с заданными query `requestId`/`timeout`/
  `startTime`; `request_id=None` допустим, пустой/пробельный/не-строковый →
  `ConfigurationError`; `timeout`/`start_time` — только неотрицательные `int`
  (не `bool`) → иные `ConfigurationError`; при `timeout` задан HTTP-таймаут
  запроса с `read=max(config.read_timeout, timeout + 5.0)` и сохранёнными
  connect/write/pool, при `None` — обычный; `response` массив и JSON-строка
  (`"[]"`, строка с событиями) разбираются в `list[AsyncEvent]`; несколько
  событий; отсутствие `response`/`null`/не-массив/битый JSON → `ModelDecodeError`
  без сырых значений; 2) реализация сервиса и экспорт в `services/__init__.py`.
- Проверка: `uv run pytest tests/unit/test_async_events.py -q`
- Готово, когда: тесты зелёные, `AsyncEventService` доступен из `jaicp_api_client.services`.

### T7. `DeployService`: запуск публикации

- Файлы: `src/jaicp_api_client/services/deploy.py`, `tests/unit/test_deploy_service.py`
- Шаги: 1) падающие тесты: `DeployService.deploy(DeployRequest(...))` шлёт
  `POST /api/v1/async/bot-channels/deploy` с JSON из `model_dump(by_alias=True)`,
  возвращает `DeployHandle` из заголовка `Z-Request-id` (регистронезависимо);
  отсутствие/пустой заголовок → `ResponseDecodeError` с относительным URL
  endpoint; пустые/пробельные `project_short_name`/`bot_id` → `ConfigurationError`
  до запроса; 2) реализация `DeployService.__init__` с инжектируемыми
  `sleep`/`monotonic` и `deploy`.
- Проверка: `uv run pytest tests/unit/test_deploy_service.py -q`
- Готово, когда: тесты зелёные, запрос публикации соответствует контракту.

### T8. `DeployService`: ожидание и классификация ошибок

- Файлы: `src/jaicp_api_client/services/deploy.py`, `src/jaicp_api_client/services/__init__.py`, `tests/unit/test_deploy_service.py`
- Шаги: 1) падающие тесты с фейковыми `sleep`/`monotonic`: `wait_for_deploy`
  валидирует `request_id`, `timeout > 0`, `poll_interval > 0`; пустые ответы
  опрашивает с `timeout=max(1, ceil(min(poll_interval, remaining)))` (long polling,
  минимум 1 с), после пустого ответа проверяет `remaining <= 0` и спит
  `min(max(0, poll_interval - elapsed), remaining)`, где `elapsed` — время запроса
  по инжектируемым часам; при `remaining <= 0` — `DeployTimeoutError` до сна;
  чужие события
  игнорируются; при нескольких совпадениях берётся первое; `ok` → результат;
  `deployFailed` → `DeploySyntaxError` с `issues` (формат
  `file:line:column message`, дедупликация по кортежу, прочие строки игнорируются,
  пустой список при ином формате); `testFailed` → `DeployTestsFailedError` с
  `test_errors` (файл из `"<file> ->"`, строка `"Error in test-case ... at line ..."`,
  дедупликация, строки без соответствия игнорируются); `isOk=false`/любой
  `error is not None` (словарь, строка, `{}`, `""`; не-строковые поля →
  `None`)/`payload=None`/не-dict → `DeployPlatformError`; dict-payload без
  `status` → `ModelDecodeError`; неизвестный статус → `DeployPlatformError`;
  событие без `isAsync` разбирается; проверяются атрибуты поднятых ошибок
  (`request_id`, `task_id`, `status`, `output`) и извлечение `error_code`/
  `error_message` из словаря/строки `error` (не-строковые значения → `None`);
  2) реализация `wait_for_deploy`, внутренних парсеров и экспорт `DeployService`
  в `services/__init__.py`.
- Проверка: `uv run pytest tests/unit/test_deploy_service.py -q`
- Готово, когда: тесты зелёные, ожидание не спит реальное время, ошибки типизированы.

### T9. Content-модели

- Файлы: `src/jaicp_api_client/web/models.py`, `tests/unit/test_web_content.py`
- Шаги: 1) падающие тесты: `ContentTree` разбирает `mainFile`, `files`,
  `dependencies`, `systemDependencies`, `lastModified` epoch-мс → UTC, `0` →
  `None`, `hasLocalChanges`, сохраняет неизвестные поля (`storageType`) в
  `model_extra`; отсутствующие массивы/`mainFile` → `[]`/`None`; `ContentFile`
  разбирает `name`, `lastModified`, `content` (пустая строка допустима),
  `bool`/строка в дате → `ModelDecodeError`; 2) реализация моделей в
  `web/models.py` с использованием `epoch_ms_to_datetime`.
- Проверка: `uv run pytest tests/unit/test_web_content.py -q`
- Готово, когда: тесты зелёные, неизвестные поля не теряются.

### T10. `ProjectContentService`

- Файлы: `src/jaicp_api_client/web/content.py`, `src/jaicp_api_client/web/__init__.py`, `tests/unit/test_web_content.py`
- Шаги: 1) падающие тесты через `HttpTransport` + `MockTransport` и
  `AccountResolver(transport, account_id=...)`: `tree` (`GET .../content/tree`),
  `read_file` (`GET .../content/file` query `file`), `write_file`
  (`POST .../content/file` query `file`, `force=true/false`, JSON
  `{"name": file_path, "content": content}`), `delete_file` (`DELETE .../content/file`,
  query `file`), `push` (`POST .../content/push`, `{"commitMessage": message}`);
  project short name кодируется и проверяется; `file_path` проверяется
  `validate_file_path` до запроса и не кодируется вручную; пустое/пробельное
  `message` у `push` → `ConfigurationError`; пустой `content` у `write_file`
  допустим; `tree`/`read_file`/`write_file` возвращают разобранные `ContentTree`/
  `ContentFile`/`ContentFile`; в docstring `write_file`/`delete_file`/`push` есть
  предупреждение об изменении проекта; ошибки 400/404/500 маппятся;
  2) реализация сервиса; экспорт `ProjectContentService` и content-моделей из
  `jaicp_api_client.web`.
- Проверка: `uv run pytest tests/unit/test_web_content.py -q`
- Готово, когда: тесты зелёные, пути/query/тела соответствуют проверенным формам.

### T11. Интеграция в `PublicClient`

- Файлы: `src/jaicp_api_client/client.py`, `tests/unit/test_client.py`
- Шаги: 1) падающие тесты: `PublicClient.__init__` и `from_transport` привязывают
  `async_events: AsyncEventService` и `deploy: DeployService` с тем же транспортом;
  через `from_transport` можно вызвать `async_events.get_events` и
  `deploy.deploy`; 2) реализация привязки.
- Проверка: `uv run pytest tests/unit/test_client.py -q`
- Готово, когда: тесты зелёные, прежние сервисы `PublicClient` не изменены.

### T12. Интеграция `ProjectContentService` в `WebClient`

- Файлы: `src/jaicp_api_client/web/client.py`, `src/jaicp_api_client/web/__init__.py`, `tests/unit/test_web_client.py`
- Шаги: 1) падающие тесты: `WebClient.__init__` и `from_transport` привязывают
  `content: ProjectContentService` с тем же транспортом и `AccountResolver`;
  `ProjectContentService` и content-модели экспортируются из `jaicp_api_client.web`;
  2) реализация привязки и реэкспортов.
- Проверка: `uv run pytest tests/unit/test_web_client.py -q`
- Готово, когда: тесты зелёные, прежние сервисы `WebClient` не изменены.

### T13. Публичные экспорты верхнего уровня

- Файлы: `src/jaicp_api_client/__init__.py`, `tests/unit/test_package.py`
- Шаги: 1) падающие тесты: все новые имена R4 в `__all__` и доступны из
  `jaicp_api_client`; модели деплоя — в `jaicp_api_client.models`, сервисы — в
  `jaicp_api_client.services`, content-модели/сервис — в `jaicp_api_client.web`;
  имена R0–R3 на месте; 2) импорт из уже обновлённых подпакетов `models`/`services`/`web`
  (правки самих подпакетов сделаны в T4/T6/T8/T10/T12, в T13 не входят).
- Проверка: `uv run pytest tests/unit/test_package.py -q`
- Готово, когда: тесты зелёные, прежние экспорты не потеряны.

### T14. База знаний: deploy.md и индекс

- Файлы: `docs/knowledge/deploy.md`, `docs/knowledge/README.md`
- Шаги: 1) новый `deploy.md` с проверенными фактами дизайна (deploy/Async API,
  контент-эндпоинты, шаблон проекта, статусы/ошибки, ограничения и статусы
  `проверено`/`требует проверки`); 2) строка индекса в `docs/knowledge/README.md`.
- Проверка: `uv run pre-commit run --all-files`
- Готово, когда: хуки зелёные, `deploy.md` соответствует дизайну и не содержит
  секретов/реальных идентификаторов.

### T15. База знаний: исправление противоречий

- Файлы: `docs/knowledge/public-api.md`, `docs/knowledge/platform.md`
- Шаги: 1) в `public-api.md` исправить устаревшие пункты (автосоздание канала,
  `requestId` в теле), заменить дублирующий раздел Async API ссылкой на
  `deploy.md`; 2) в `platform.md` в разделе «Деплой» добавить ссылку на
  `deploy.md` без дублирования фактов.
- Проверка: `uv run pre-commit run --all-files`
- Готово, когда: хуки зелёные, противоречий и дублей между файлами знаний нет.

### T16. README и CHANGELOG

- Файлы: `README.md`, `CHANGELOG.md`
- Шаги: 1) раздел «Проверка и публикация»: публикация через `deploy()` +
  `wait_for_deploy()`, режимы тестов (`skip_tests`/`run_tests_in_background`),
  типизированные ошибки, загрузка кода локального проекта через `content` и
  архив через `backup.import_project`, второй путь CI через внешний Git,
  предупреждения об изменении проекта, long polling и HTTP-таймаут с запасом;
  2) записи в `[Unreleased]` `CHANGELOG.md`.
- Проверка: `uv run pre-commit run --all-files`
- Готово, когда: хуки зелёные, примеры соответствуют API.

### T17. E2E-сценарии R4

- Файлы: `tests/e2e/test_r4_e2e.py`
- Шаги: 1) общие хелперы: внешний `httpx.AsyncClient`, `WebSessionAuth`,
  `HttpTransport.from_config(..., contour="web", default_headers={"Product": "botadmin"},
  client=external_client)`, тот же `external_client` для `logout`/закрытия,
  `WebClient.from_transport`, `PublicClient`, создание проекта `e2e-r4-` и канала
  `CHAT_API`, очистка проектов в `finally`, `logout` и закрытие клиента; 2) успех:
  `content.tree` содержит `/chatbot.yaml`, `/src/main.sc`, `/test/test.xml`;
  `write_file`/`read_file`/`delete_file` временного файла, `content.tree`,
  `content.push`; `deploy(skip_tests=True, force_deploy=True)` →
  `wait_for_deploy` → `status == "ok"`; 3) синтаксическая ошибка (отдельный
  проект): записать некорректный `/src/main.sc`, `content.push`,
  `deploy(skip_tests=True)` → `DeploySyntaxError` с непустыми `issues`;
  4) провал тестов (отдельный проект): прочитать `/chatbot.yaml`, заменить
  точный многострочный блок `tests:\n    exclude:\n        - '*.xml'` на
  `tests:\n    exclude: []`, записать; записать падающий `/test/test.xml`;
  `content.push`; `deploy(skip_tests=False, run_tests_in_background=False)` →
  `DeployTestsFailedError` с непустыми `test_errors`; если платформа вернёт иное
  поведение, E2E падает с понятным сообщением, а отличие фиксируется в
  `docs/knowledge/deploy.md` (не маскируется). Фоновый режим
  (`run_tests_in_background=True`) проверяется unit-тестами сериализации; в E2E
  typed-ошибка тестов в нём не гарантируется (событие может вернуть `ok` до
  завершения фоновых тестов); 5) проверить, что проектов `e2e-r4-` не
  осталось; без переменных `JAICP_*` тесты пропускаются.
- Проверка: задать `JAICP_BASE_URL`, `JAICP_TOKEN`, `JAICP_EMAIL`, `JAICP_PASSWORD`
  (и при необходимости `JAICP_CA_BUNDLE`, `JAICP_WEB_BASE_URL`), выполнить
  `uv run pytest tests/e2e/test_r4_e2e.py -m e2e -q` (полный E2E — в T18)
- Готово, когда: все E2E прошли на облаке, временных проектов не осталось.

### T18. Финальная проверка

- Файлы: `docs/plans/roadmap.md`, `docs/plans/2026-12-19-r4-deploy-plan.md`
  (правки по замечаниям ревью кода — отдельными коммитами до обновления статуса).
- Шаги: 1) `uv run ruff format --check .`; 2) `uv run ruff check .`; 3) `uv run mypy`;
  4) `uv run pytest -m "not e2e" -q`; 5) E2E-прогон; 6) `uv run pre-commit run --all-files`;
  7) новое ревью кода отдельным субагентом; 8) после аппрува — статус R4 «готов»
  и дата в `docs/plans/roadmap.md`, статус плана `done`.
- Проверка: все команды из шагов 1–6.
- Готово, когда: все проверки зелёные, ревью кода `approved`, план и roadmap обновлены.
