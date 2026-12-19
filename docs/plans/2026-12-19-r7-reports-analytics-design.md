# R7. Отчёты и аналитика — дизайн

- Статус: approved
- Дата: 2026-12-19
- Ревизия: 3 (по ревью плана: исключены непроверенные операции, добавлены
  проверенные тела фильтров, форматы дат/типов и данные тестового виджета в
  Reporter, уточнены контракты `ReportFile.parse`, ошибок, моделей,
  размещение валидаторов, `automation_report`, E2E и документация)
- Ревьювер: ревьювер планов (субагент)
- Вердикт: approved (2026-12-19, ревизия 3)
- Ветка: `feat/r7-reports-analytics` (правки на месте, в корне репозитория)
- Базовая ветка: `main`

## Цель

Дать клиенту работу с аналитикой JAICP через Reporter API v2: фильтры и
справочники, выборки сессий, сообщений и клиентов, статистику, метки,
эксперименты и асинхронную генерацию отчётов в XLSX и CSV с ожиданием
готовности через Async API, скачиванием файла и разбором таблицы. Отдельно
закрыть отчёт по автоматизации диалогов за период: доля сессий без перевода
на оператора.

Публичный API:

- `PublicClient.reporter` (`ReporterService`, Bearer-токен): справочник
  фильтров и их опции, выборки и статистика, метки, эксперименты, создание
  отчётов, ожидание готовности, задачи отчётов.
- `WebClient.report_files` (`ReportFilesService`, веб-сессия): скачивание
  готового файла отчёта по `ReportTask` или относительному `fileUrl` и разбор
  CSV/XLSX в `ReportTable`.

## Границы (что не входит)

- Отчёт по телефонии (`/reports/telephony`), отчёт по списку клиентов
  (`/reports/client-list`) и отчёт по реакциям Telegram
  (`/reports/message-reaction`).
- Маршруты состояний (`/state-routes/filter`), страницы сообщений по
  сессии/клиенту (`messages/by-session`, `by-client`, `page-in-*`),
  комментарии к сообщениям (`/comments/{questionId}`).
- Назначение/снятие меток на реальные сессии и сообщения
  (`/session-labels/sessions`, `/message/labels/logs`) и вступление сессии в
  эксперимент (`/scenario-exeperiments/join`): требуют реальной сессии и
  сообщения, отдельно на облаке не проверялись — не входят в этап.
- Управление группами меток сообщений (`POST /message/labels/groups` даёт
  `405`, `GET` списка — `500`) и чтение одной метки сессии по id (`GET`
  даёт `500`): endpoints на облаке неполны/сломаны.
- Отдельный агрегат «Автоматизация сессий» интерфейса через
  `AUTOMATION_STATUS`: статус доступен как обычный фильтр `AUTOMATION_STATUS`;
  отдельный помощник `automation_report` считает долю без перевода на
  оператора через `TRANSFER_TO_OPERATOR` (обоснование ниже).
- Публикация (R4), тестовый виджет (R6), Chat API (R9), выбор аккаунта (R8),
  MCP-сервер (R10), новые runtime-зависимости. Версия остаётся `0.0.1`,
  записи — в `[Unreleased]` `CHANGELOG.md`.

## Влияние на публичный API

Аддитивные экспорты `jaicp_api_client`: `ReporterService`, `ReportFilesService`,
`ReportFile`, `ReportTable`, `parse_report`, модели и константы Reporter API,
ошибки `ReportError`, `ReportGenerationError`, `ReportPlatformError`,
`ReportTimeoutError`, `ReportParseError`. Валидаторы
`validate_report_file_url` и `build_report_file_url` экспортируются из
`jaicp_api_client.validation` (как остальные валидаторы этапов). Аддитивно:
`PublicClient.reporter`, `WebClient.report_files`, реэкспорты в
`jaicp_api_client.services`, `jaicp_api_client.models`,
`jaicp_api_client.web`. R0–R6 по поведению не переписываются; R4-ошибки,
`AsyncEventService` и модели `Pagination` переиспользуются без изменения
контрактов.

## Проверенные факты

Проверено на облачном тестовом инстансе 2026-12-19 unified-токеном с Bearer
и веб-сессией (`WebClient`, `Product: botadmin`) на временном проекте и
тестовом аккаунте; сырые ответы с идентификаторами и содержимым диалогов
остались вне репозитория. Статусы: `проверено`, `требует проверки`.

### Пути и авторизация

- Рабочие пути Reporter API v2 — `/api/v1/reporter/...` и
  `/api/v1/async/reporter/reports/...`; unified-токен передаётся заголовком
  `Authorization: Bearer`. Веб-сессия на `/api/v1/reporter/...` получает
  `403 apigateway.common.missing_access_token`, Bearer на скачивание файла —
  `401 reporter.common.auth_required`. — проверено
- `POST /api/v1/async/reporter/reports/{sessions,messages,clients}` принимает
  query `projectShortName` (необязателен) и JSON `CreateReportDto`
  (`{"filters": [...], "settings": {...}}`); `POST .../reports/daily`
  принимает JSON `{"date": "YYYY-MM-DD", "settings": {...}}`, query
  `projectShortName` не нужен. Тела с `filters`/`settings`/`date` и
  сериализованными фильтрами проверены. — проверено
- Создание отчёта отвечает `200` с **пустым телом** и заголовками
  `z-request-id` (UUID), `z-is-ok`, `z-is-async-request`; `requestId` в теле,
  как в спецификации (`AsyncTaskDto`), отсутствует. — проверено
- `GET /api/v1/async/events?requestId=...` для отчёта возвращает событие
  `isOk: true`, `payload` с полями `taskId`, `accountId`, `creationTime`
  (epoch-мс числом), `status`, `reportType`, `settings`, `projectShortName`,
  `writeCount`, `totalCount`, `fileName`, `isAdminReport`, `launchCount`.
  `error` в успешном событии `null`; `fileUrl` в событии отсутствует. —
  проверено
- `GET /api/v1/reporter/reports/tasks/{taskId}` отдаёт те же поля плюс
  `fileUrl` у завершённой задачи (`COMPLETED`) и `creationTime` строкой ISO
  (`...SSSZ`); `status` принимает `CREATED`, `STARTED`, `STOPPED`,
  `COMPLETED`, `FAILED`, `DELETED`. — проверено
- `GET /api/v1/reporter/reports` отдаёт `{"tasks": [...]}`; `DELETE
  /api/v1/reporter/reports/tasks/{taskId}` отвечает `200`, после чего задача
  читается со статусом `DELETED`. `DELETE /api/v1/reporter/reports` удаляет
  завершённые задачи аккаунта. — проверено
- `GET` отсутствующей задачи — `404` с JSON
  `reporter.common.resource_not_found`. — проверено
- Синхронные ошибки: неизвестный `fileType` и неизвестный ключ фильтра —
  `400` с пустым телом; неверный тип фильтра — `500`; `AUTOMATION_STATUS` со
  значением `NOT_IMPORTANT` — `500 reporter.common.common_error` (нужны
  `YES`/`NO`/`UNDEFINED`). Несуществующий `projectShortName` и обращённый
  период принимаются и дают `COMPLETED` с нулём строк. — проверено
- Отчёт с некорректным `dateTimeFormat` создаётся, но приходит событие с
  `isOk: true`, `error: null` и `payload.status: "FAILED"`. Признак ошибки —
  статус задачи, а не `error` события. — проверено

### Скачивание и форматы файлов

- `fileUrl` из карточки задачи — относительный путь вида
  `/api/reporter/accounts/{accountId}/reports/tasks/{taskId}/download` (без
  `/api/v1`, без query и fragment). — проверено
- Скачивание работает только веб-сессией (cookie + `Product: botadmin`) и
  отвечает `200 application/octet-stream` с заголовком
  `Content-Disposition: attachment; filename*=UTF-8''<имя>.csv|.xlsx`. —
  проверено
- CSV: разделитель из `settings.delimiter` применяется (по умолчанию `,`,
  проверено `;`), строки с `CRLF`, BOM отсутствует, содержимое декодируется
  строго как UTF-8; первая строка — заголовки при `withHeader: true`. Для
  отчёта сообщений 12 колонок. — проверено
- XLSX отчёта сессий содержит 17 колонок в строке заголовков. — проверено
- XLSX: zip-архив с `xl/worksheets/sheet1.xml`, текстовые ячейки
  `t="inlineStr"` (`<is><t>...</t></is>`), числовые — `t="n"`/без `t` с
  `<v>`; `xl/sharedStrings.xml` может быть пустым (`count="0"`). Данные
  реального отчёта содержат и `inlineStr`, и числовые ячейки. — проверено
- `fileName` в задаче и события не содержит расширения (например,
  `messages_<дата>_<дата>`); расширение есть в `Content-Disposition`. —
  проверено

### Фильтры, выборки, статистика

- `GET /api/v1/reporter/filters?analyticsSection=<section>` возвращает массив
  `FilterInfo` (`key`, `type`, `label`, `isDefault`, `isRequired`, `settings`);
  секции: `CLIENTS`, `SESSIONS`, `CLIENTS_DIALOGS`, `REPORTS_ACTIVITY`,
  `REPORTS_EFFICIENCY`, `REPORTS_SESSION_TOPIC`, `REPORTS_SESSION_RESULT`,
  `REPORTS_SCENARIO_ACTION`. В `SESSIONS` 34 фильтра, включая
  `MESSAGE_TIME`, `COMMENT_TEXT`, `NLP_STATE`, `INTENT`, `SESSION_LABELS`,
  `LOG_LABELS`, `CHANNEL_NAME`, `CLIENT_ID_OR_NAME`. — проверено
- Тела фильтров с полем-дискриминатором `type` принимаются
  `POST /api/v1/reporter/sessions/filter` (`200`): — проверено
  - `DATE_TIME_RANGE`: `{"key", "type": "DATE_TIME_RANGE", "from", "to"}`,
    время в формате `YYYY-MM-DDTHH:MM:SS.mmmZ`;
  - `TEXT`: `{"key", "type": "TEXT", "values": [...], "comparisonType":
    "NOT_IMPORTANT", "isCaseSensitive": false}`;
  - `RADIO`: `{"key", "type": "RADIO", "option": "YES"}`;
  - `NUMERIC_RANGE`: `{"key", "type": "NUMERIC_RANGE", "from": 1, "to": 10}`;
  - `CHECKBOX`: `{"key", "type": "CHECKBOX", "options": [...]}` и
    `{"key": "SESSION_LABELS", "type": "CHECKBOX", "options": [],
    "comparisonType": "NOT_EXISTS"}`;
  - `TREE`: `{"key": "NLP_STATE", "type": "TREE", "options": [],
    "comparisonType": "NOT_EXISTS"}`;
  - `COMPOSITE_FILTER`: `{"key": "COMMENT_TEXT", "type": "COMPOSITE_FILTER",
    "options": [{"key": "comment", "comparisonOption": "NOT_IMPORTANT"}]}`;
  - `CUSTOM_FIELDS_IN_RESPONSE`: `{"key": "CUSTOM_FIELDS_IN_RESPONSE",
    "type": "CUSTOM_FIELDS_IN_RESPONSE", "responseDataJsonPaths": ["$.x"]}`.
- `POST /api/v1/reporter/filter-options?filterKey=...&analyticsSection=...`
  принимает `{"filters": [...]}` и query `page`/`size` и возвращает массив
  `FilterOption`; `POST /api/v1/reporter/interval-filter-options` возвращает
  `{minValue, maxValue}` (проверено: `{"minValue": 0.0, "maxValue": 12.0}`
  для `MESSAGE_COUNT`). — проверено
- `POST /api/v1/reporter/sessions/filter` отвечает
  `{paging, sessions, filterSetId}`; поддерживает `page`, `size`,
  `projectShortName`, `needToReturnSessionLabels`, `needToReturnSessionData`.
  Элемент сессии содержит `sessionId`, `projectShortName`, `channelType`,
  `botId`, `client {id, firstName, lastName, username}`, `startTime`
  (ISO-строка `YYYY-MM-DDTHH:MM:SS.SSSZ`), `isLivechat` (bool),
  `firstQuestion`, `lastQuestion`, `questionCount` (int), `duration` (int),
  `sessionResult`, `sessionData`, `responseData`, `labels` и др. —
  проверено
- `POST /api/v1/reporter/messages/filter` отвечает `{paging, messages,
  filterSetId}`; элемент содержит `questionId`, `sessionId`, `timestamp`
  (ISO-строка `...SSSZ`), `sessionStartTime` (ISO-строка), `channelType`
  (строка), `question`, `textAnswer`, `nlpInfo`, `processingTime` (int),
  `cleaned` (bool), `labels` (список), `sessionLabels` (список),
  `operatorInfo`, `exception`, `comment`, `botReplies`, `systemData` и
  дополнительные поля (сохраняются в `model_extra`). — проверено
- `POST /api/v1/reporter/clients/filter` отвечает `{paging, clients,
  filterSetId}`; элемент содержит `id` (str), `accountId` (int),
  `projectShortName`, `channelType`, `botId`, `lastSessionId`, `joinDate`
  (ISO-строка `...SSSZ`), `lastVisitDate` (ISO-строка), `isBlocked` (bool),
  `firstName`, `lastName`, `username`, `blockDate` (null/ISO-строка). —
  проверено
- `POST /api/v1/reporter/stats/sessions/with-advanced-filters` и
  `.../messages/with-advanced-filters` принимают query `projectShortName`,
  `intervalType`, `step`, `timezone` и тело `{"filters": [...]}`; отвечают
  `{stats: [{ts (int, epoch-мс), value (float)}], totalCount (float),
  filterSetId}`. — проверено
- `GET /api/v1/reporter/stats/unique-clients?projectShortName=...` возвращает
  массив `{projectShortName, totalCount}`. — проверено
- `GET /api/v1/reporter/stats/switched-sessions` принимает `dateFrom`,
  `dateTo` (`YYYY-MM-DD`), `transferToOperatorMethod=SWITCH|TEXT`, а также
  `textForTransfer`, `timezone` (int), `botIds` (повторяющийся query или
  через запятую — оба варианта приняты с `200`) и возвращает
  `{stats: [{ts, value}], totalCount, filterSetId}`. — проверено
- `POST /api/v1/reporter/filter-options` с query `filterKey`,
  `analyticsSection`, `page`, `size` принимает `{"filters": [...]}`;
  `FilterOption` содержит `value`, `label`, `isSelected` (bool),
  `frequency` (int|null), `parentValue`, `childValues` (list|null);
  `FilterInfo.settings` содержит `staticOptions`, `comparisonOptions`,
  `defaultValue`, `helpMessage`, `helpLink`, `placeholder` и др. —
  проверено
- В `SESSIONS` есть фильтр `TRANSFER_TO_OPERATOR` с радио-значениями `ANY`,
  `WITH_TRANSFER`, `WITHOUT_TRANSFER` и фильтр `AUTOMATION_STATUS` с
  `YES`, `NO`, `UNDEFINED` (статус ставится через
  `$analytics.setAutomationStatus`). `stats/sessions` с
  `TRANSFER_TO_OPERATOR` даёт согласованные счётчики: `WITHOUT_TRANSFER` +
  `WITH_TRANSFER` = `ANY`. — проверено
- Диалог через тестовый виджет R6 на временном проекте появляется в Reporter
  API (`sessions/filter`, `messages/filter`, отчёты) с задержкой индексации
  около 5 секунд; это даёт непустой управляемый набор данных для E2E. —
  проверено (облако, 2026-12-19)

### Метки и эксперименты

- `GET /api/v1/reporter/logs/labels/sessions` возвращает массив
  `{id, name, priority}` (в спецификации только `POST`, но список работает).
  `POST` с `{name, priority}` возвращает `SessionLabelDto`. — проверено
- `PUT /api/v1/reporter/logs/labels/sessions/{id}` с `{name, priority}`
  отвечает `200` с пустым телом; `DELETE` — `200` `{}`. `GET` одной метки по
  id отвечает `500` — сломанный endpoint, не выставляем. — проверено
- `GET /api/v1/reporter/message/labels` возвращает массив меток с вложенной
  группой `{id, name, priority}`; `POST` с `{name, priority, group}` (полная
  группа из списка) возвращает метку; `GET /{id}` работает; `PUT /{id}` с
  `{name, groupId, priority}` отвечает `200` с пустым телом; `DELETE /{id}` —
  `200`. — проверено
- `POST /api/v1/reporter/message/labels/groups` отвечает `405`, `GET` списка
  групп — `500`: управление группами не выставляем. — проверено
- `POST /api/v1/reporter/scenario-exeperiments?projectShortName=...` —
  создание с телом `{key, description?, branches: [{key, description?}]}`;
  ответ `ScenarioExperimentDto`, `status` по умолчанию `RUNNING`. — проверено
- `GET /api/v1/reporter/scenario-exeperiments?projectShortName=...` возвращает
  список экспериментов; `POST .../stop` с `projectShortName` и
  `experimentKey` — `200 {}`; `GET .../count-sessions?projectShortName=...` —
  массив `{key, count}`. — проверено
- `DELETE /api/v1/reporter/scenario-exeperiments` требует query
  `projectShortName` и `experimentKey` (в спецификации `projectShortName`
  пропущен); без `projectShortName` — `400
  reporter.common.missing_required_parameter`. — проверено

## Варианты и выбор

1. **Где размещать API отчётов.** Выбраны два сервиса по контурам:
   `PublicClient.reporter` для `/api/v1/reporter/*` и Async API (Bearer) и
   `WebClient.report_files` для скачивания `fileUrl` веб-сессией. Отклонены:
   один сервис на `WebClient` (не может вызывать `/api/v1/*` без токена),
   один на `PublicClient` (скачивание файла Bearer не работает, проверено
   `401`), передача `WebClient` внутрь `ReporterService` (смешивает
   авторизацию и жизненный цикл транспортов).
2. **Ожидание отчёта.** По образцу `DeployService.wait_for_deploy`:
   `requestId` из `Z-Request-id`, long polling Async API с `timeout >= 1`,
   инжектируемые `sleep`/`monotonic`, дедлайн; `COMPLETED` — успех,
   `FAILED`/`STOPPED`/`DELETED` — типизированная `ReportGenerationError`,
   ошибка события/непустой `error`/не-dict payload — `ReportPlatformError`,
   некорректный payload модели — `ModelDecodeError` (как в `DeployService`),
   истёк дедлайн — `ReportTimeoutError`. `wait_for_report` возвращает задачу
   из payload события; `fileUrl` при необходимости читается `get_task`.
   Отклонено: поллинг `GET /reporter/reports/tasks/{id}` без Async API.
3. **Метрика автоматизации.** `automation_report(period_from, period_to,
   ...)` делает два запроса `stats/sessions` с фильтром периода и
   `TRANSFER_TO_OPERATOR`: `ANY` и `WITHOUT_TRANSFER`; возвращает
   `total_sessions`, `without_transfer_sessions`, `transferred_sessions`,
   `share` (доля без перевода; `None` при нуле сессий). Этот источник
   соответствует формулировке roadmap «доля сессий без перевода на
   оператора». `AUTOMATION_STATUS` (разметка сценария) остаётся доступен как
   обычный RADIO-фильтр. Отклонено: считать только по `AUTOMATION_STATUS`
   (на проектах без разметки всегда `UNDEFINED`), считать через
   `stats/switched-sessions` (только переводы по методам `SWITCH`/`TEXT`, не
   покрывает все сессии и фильтры).
4. **Модели фильтров.** Дискриминированный union Pydantic по полю `type`
   (`TEXT`, `DATE_TIME_RANGE`, `NUMERIC_RANGE`, `CHECKBOX`, `RADIO`, `TREE`,
   `CUSTOM_FIELDS_IN_RESPONSE`, `COMPOSITE_FILTER`) — все формы проверены на
   облаке. Даты — `datetime` с сериализацией `YYYY-MM-DDTHH:MM:SS.mmmZ`;
   `from` через `alias="from"`. Ключи — строки (новые сборки могут добавить
   фильтр), известные ключи — в константе-кортеже `REPORT_FILTER_KEYS`.
5. **Разбор CSV/XLSX.** Стандартная библиотека: `csv` для CSV и
   `zipfile` + `xml.etree.ElementTree` для XLSX (поддерживаются `inlineStr`,
   `sharedStrings`, числа/строки/булевы, разреженные ячейки по ссылке `r`;
   лист выбирается по порядку в `xl/workbook.xml`, fallback — первый
   `sheet*.xml` по номеру). Отклонён `openpyxl`: новая runtime-зависимость
   без ADR и тяжелее задачи.
6. **Метки и эксперименты.** Выставляются только проверенные операции:
   CRUD сессионных и сообщений-меток (кроме сломанного `GET` метки сессии),
   список/создание/остановка/удаление/подсчёт экспериментов. Назначение
   меток на сессии/сообщения и `join` эксперимента не входят (см. границы).
7. **Контекст аккаунта при скачивании.** `ReportFilesService` получает
   `AccountResolver`; `accountId` из проверенного `fileUrl` сравнивается с
   `accountId` веб-сессии до запроса. Расхождение — `ConfigurationError` без
   значений. Это защищает от скачивания отчёта другого аккаунта и готовит
   поведение к R8.

## Интерфейсы

### Модули

- `src/jaicp_api_client/errors.py` — ошибки отчётов.
- `src/jaicp_api_client/validation.py` — `validate_report_file_url`,
  `build_report_file_url`.
- `src/jaicp_api_client/models/reporter.py` — модели, константы типов.
- `src/jaicp_api_client/services/reporter.py` — `ReporterService`.
- `src/jaicp_api_client/report_parsing.py` — `ReportTable`, `parse_report`.
- `src/jaicp_api_client/web/reports.py` — `ReportFile`, `ReportFilesService`.
- `client.py`, `web/client.py`, `services/__init__.py`, `models/__init__.py`,
  `web/__init__.py`, `__init__.py` — привязка и экспорты.

### Ошибки (`errors.py`)

- `ReportError(JaicpError)` — база; атрибуты `request_id: str | None`,
  `task_id: str | None`, `status: str | None`. В `str`/`repr` — только
  сообщение, без атрибутов.
- `ReportGenerationError(ReportError)` — задача завершилась статусом
  `FAILED`/`STOPPED`/`DELETED`; `status` обязателен.
- `ReportPlatformError(ReportError)` — ошибка в событии Async API
  (`isOk=false`, непустой `error`), отсутствующий (`None`) или не-dict
  `payload`, неизвестный статус; атрибуты `error_code`, `error_message`;
  `error_message` не входит в `str`/`repr`. Пустой dict `{}` — валидный
  dict: он разбирается `parse_into` и даёт `ModelDecodeError`.
- `ReportTimeoutError(ReportError)` — истёк `timeout`; атрибут `timeout`.
- `ReportParseError(JaicpError)` — не удалось разобрать CSV/XLSX; сообщение
  без содержимого файла и ячеек.

### Модели (`models/reporter.py`)

Константы-кортежи:

- `ANALYTICS_SECTIONS` — 8 секций из проверенных фактов.
- `REPORT_FILTER_KEYS` — 40 известных ключей из спецификации (`SESSION_ID`,
  `SESSION_START_TIME`, ..., `AUTOMATION_STATUS`, `NPS`,
  `WITHOUT_TEST_SESSIONS`).
- `REPORT_FILE_TYPES = ("XLSX", "CSV")`.
- `REPORT_TASK_STATUSES = ("CREATED", "STARTED", "STOPPED", "COMPLETED",
  "FAILED", "DELETED")`.
- `INTERVAL_TYPES = ("HOUR", "DAY", "WEEK", "MONTH", "QUARTER", "YEAR")`.
- `TRANSFER_TO_OPERATOR_METHODS = ("SWITCH", "TEXT")`.
- `TRANSFER_TO_OPERATOR_OPTIONS = ("ANY", "WITH_TRANSFER", "WITHOUT_TRANSFER")`.
- `AUTOMATION_STATUS_OPTIONS = ("YES", "NO", "UNDEFINED")`.

Фильтры (наследники `ApiModel`, `extra="allow"`, ключ `key: str` непустой):

- `TextFilter(key, values: list[str], comparison_type: str = "NOT_IMPORTANT",
  is_case_sensitive: bool = False)` — `type: Literal["TEXT"] = "TEXT"`.
- `DateTimeRangeFilter(key, from_: datetime | None = Field(None, alias="from"),
  to: datetime | None = None)` — `type: Literal["DATE_TIME_RANGE"]`;
  валидатор принимает `datetime`/ISO-строку, приводит к UTC; сериализация
  `YYYY-MM-DDTHH:MM:SS.mmmZ`.
- `NumericRangeFilter(key, from_: float | None = Field(None, alias="from"),
  to: float | None = None)` — `type: Literal["NUMERIC_RANGE"]`.
- `CheckboxFilter(key, options: list[str], comparison_type: str | None = None)`
  — `type: Literal["CHECKBOX"]`.
- `RadioFilter(key, option: str)` — `type: Literal["RADIO"]`; модель
  принимает любую непустую строку. Допустимые значения для известных ключей
  (`AUTOMATION_STATUS` → `AUTOMATION_STATUS_OPTIONS`, `TRANSFER_TO_OPERATOR`
  → `TRANSFER_TO_OPERATOR_OPTIONS`) проверяет `ReporterService` при
  сериализации фильтров до запроса и поднимает `ConfigurationError`;
  неверный тип/пустое поле при конструировании модели — обычный
  `ValidationError` Pydantic.
- `TreeFilter(key, options: list[str], comparison_type: str | None = None)` —
  `type: Literal["TREE"]`.
- `CustomFieldsInResponseFilter(key: str = "CUSTOM_FIELDS_IN_RESPONSE",
  response_data_json_paths: list[str] = Field(default_factory=list))` — `type:
  Literal["CUSTOM_FIELDS_IN_RESPONSE"]`.
- `CompositeOption(key: str, comparison_option: str, value: str | None = None,
  case_sensitive: bool = False)`.
- `CompositeFilter(key, options: list[CompositeOption])` — `type:
  Literal["COMPOSITE_FILTER"]`.
- `type AnalyticsFilter = Annotated[TextFilter | DateTimeRangeFilter |
  NumericRangeFilter | CheckboxFilter | RadioFilter | TreeFilter |
  CustomFieldsInResponseFilter | CompositeFilter, Field(discriminator="type")]`.

Отчёты и задачи:

- `ReportSettings(file_type: str, with_header: bool = True, delimiter: str =
  ",", date_time_format: str | None = None)`: `file_type` из
  `REPORT_FILE_TYPES` (верхний регистр), `delimiter` — строка длины 1 не
  `\r`/`\n`, `date_time_format` — непустая строка или `None`; сериализация
  `exclude_none=True` (без `dateTimeFormat`, если `None`).
- `ReportRequest(filters: list[AnalyticsFilter] = Field(default_factory=list),
  settings: ReportSettings)`.
- `DailyReportRequest(date: date, settings: ReportSettings)`.
- `ReportHandle(request_id: str)`.
- `ReportTask`: `task_id: str`, `account_id: int`, `creation_time: datetime`
  (валидатор: epoch-мс число или ISO-строка → UTC), `status: str`,
  `report_type: str`, `settings: ReportSettings | None = None`,
  `project_short_name: str | None = None`, `write_count: int = 0`,
  `total_count: int = 0`, `file_name: str | None = None`, `file_url: str |
  None = None`, `is_admin_report: bool = False`, `launch_count: int = 1`.
  `repr`/`str` — только `task_id`, `status`, `report_type`,
  `project_short_name`, `write_count`, `total_count`.
- `ReportTaskList(tasks: list[ReportTask])`.

Справочники и данные:

- `ComparisonOption(type: str, label: str | None = None, is_default: bool =
  False)`.
- `FilterOption(value: str, label: str, is_selected: bool = False,
  frequency: int | None = None, parent_value: str | None = None,
  child_values: list[str] | None = None)`.
- `FilterSettings(key: str | None = None, type: str | None = None,
  filter_dependent: bool | None = None, with_filter_input: bool | None =
  None, placeholder: str | None = None, help_message: str | None = None,
  help_link: str | None = None, default_value: dict[str, Any] | None = None,
  static_options: list[FilterOption] = Field(default_factory=list),
  comparison_options: list[ComparisonOption] = Field(default_factory=list))`.
- `FilterInfo(key: str, type: str, label: str, is_default: bool = False,
  is_required: bool = False, settings: FilterSettings | None = None)`.
- `IntervalFilterOptions(min_value: float, max_value: float)`.
- `ClientInfo(id: str, first_name: str | None = None, last_name: str | None =
  None, username: str | None = None)`; `repr`/`str` — `ClientInfo(id=***)`.
- `SessionLabel(id: int, name: str, priority: int)`;
  `MessageLabelGroup(id: int, name: str, priority: int)`;
  `MessageLabel(id: int, name: str, priority: int, group:
  MessageLabelGroup)`.
- `SessionInfo`: `session_id: str`, `project_short_name: str | None = None`,
  `channel_type: str | None = None`, `bot_id: str | None = None`,
  `client: ClientInfo`, `start_time: datetime | None = None`,
  `first_question: str | None = None`, `last_question: str | None = None`,
  `question_count: int | None = None`, `duration: int | None = None`,
  `session_result: str | None = None`, `session_data: dict[str, Any] | None =
  None`, `is_livechat: bool = False`, `labels: list[SessionLabel] | None =
  None`, `response_data: dict[str, Any] | None = None`, `custom_fields:
  dict[str, Any] | None = None` (`Any` — произвольный JSON платформы),
  `call_task_id: int | None = None`, `is_call_incoming: bool | None = None`,
  `audio_file_url: str | None = None`. Даты (`start_time`, а также
  `session_start_time`/`timestamp`, `join_date`/`last_visit_date`/
  `block_date`) парсятся общим валидатором «ISO-строка `...SSSZ` или
  epoch-мс → UTC»; `repr`/`str` — строго
  `SessionInfo(session_id=***, project_short_name=..., channel_type=...,
  question_count=...)` без текстов, `session_data`, `response_data`,
  `custom_fields`, `labels` и `model_extra`.
- `ExtendedMessage`: `session_id: str`, `project_short_name: str | None =
  None`, `channel_type: str | None = None`, `bot_id: str | None = None`,
  `client: ClientInfo`, `session_start_time: datetime | None = None`,
  `timestamp: datetime | None = None`, `question_id: str`,
  `is_livechat: bool = False`, `question: str | None = None`,
  `text_answer: str | None = None`, `event: str | None = None`,
  `operator_info: dict[str, Any] | None = None` (`Any` — JSON платформы),
  `nlp_info: dict[str, Any] | None = None`, `page_name: str | None = None`,
  `previous_page_name: str | None = None`, `call_task_id: int | None = None`,
  `is_call_incoming: bool | None = None`, `request_data: Any = None`,
  `data: Any = None`, `response_data: Any = None`,
  `utterances_json: Any = None`, `exception: str | None = None`,
  `processing_time: int | None = None`, `labels: list[MessageLabel] | None =
  None`, `session_labels: list[SessionLabel] | None = None`,
  `cleaned: bool = False`, `comment: str | None = None`. `repr`/`str` —
  `ExtendedMessage(<скрыто>)` без текста/данных/`model_extra`.
- `ClientExtendedInfo`: `id: str`, `first_name: str | None = None`,
  `last_name: str | None = None`, `username: str | None = None`,
  `account_id: int | None = None`, `project_short_name: str | None = None`,
  `channel_type: str | None = None`, `bot_id: str | None = None`,
  `last_session_id: str | None = None`, `join_date: datetime | None = None`,
  `last_visit_date: datetime | None = None`, `is_blocked: bool = False`,
  `block_reason: str | None = None`, `blocked_by: int | None = None`,
  `block_date: datetime | None = None`; `repr`/`str` — `ClientExtendedInfo(
  id=***)`.
- `SessionsPage(paging: Pagination, sessions: list[SessionInfo] =
  Field(default_factory=list), filter_set_id: str | None = None)`,
  `MessagesPage(paging: Pagination, messages: list[ExtendedMessage] =
  Field(default_factory=list), filter_set_id: str | None = None)`,
  `ClientsPage(paging: Pagination, clients: list[ClientExtendedInfo] =
  Field(default_factory=list), filter_set_id: str | None = None)`.
- `TimestampToValue(ts: int, value: float)`, `StatsSeries(stats:
  list[TimestampToValue] = Field(default_factory=list), total_count: float,
  filter_set_id: str | None = None)`.
- `ProjectUniqueClients(project_short_name: str, total_count: int)`.
- `AutomationReport(total_sessions: int, without_transfer_sessions: int,
  transferred_sessions: int, share: float | None)`.

Метки и эксперименты:

- `SessionLabelCreate(name: str, priority: int)`,
  `MessageLabelCreate(name: str, priority: int, group: MessageLabelGroup)`,
  `MessageLabelUpdate(name: str, group_id: int, priority: int)`.
- `ScenarioExperimentBranch(key: str, description: str | None = None)`,
  `ScenarioExperimentCreate(key: str, description: str | None = None,
  branches: list[ScenarioExperimentBranch])`,
  `ScenarioExperiment(key: str, description: str | None = None, branches:
  list[ScenarioExperimentBranch] = Field(default_factory=list), status: str |
  None = None)`,
  `ExperimentJoinedSessions(key: str, count: int)`.

### Сервис `ReporterService` (`services/reporter.py`)

Конструктор:
`ReporterService(transport: HttpTransport, *, sleep: Callable[[float],
Awaitable[None]] = asyncio.sleep, monotonic: Callable[[], float] =
time.monotonic)`. Внутри — `AsyncEventService(transport)`.

Общие правила валидации:

- Строки идентификаторов/ключей (`project_short_name`, `task_id`,
  `experiment_key`, `session_id`, `question_id`, `bot_id`, `key`, `name`,
  `values`) — непустые строки (пробелы по краям не допускаются у ключей);
  пустые → `ConfigurationError`. Для сегментов пути —
  `validate_path_segment`; для id меток/проекта — `validate_positive_id`;
  `bool` отвергается (не считается `int`).
- `page: int = 0` (≥ 0), `size: int = 20` (≥ 1) — целые не `bool`.
- `step` — целое не `bool` ≥ 1; `interval_type` — из `INTERVAL_TYPES` или
  `None`; `timezone` — целое не `bool` или `None`.
- Время `period_from`/`period_to`: `datetime` (naive считается UTC, aware
  приводится к UTC); `period_from <= period_to`, иначе `ConfigurationError`.
- `timeout`/`poll_interval`: конечные положительные числа не `bool`
  (`math.isfinite`), иначе `ConfigurationError`.
- Тело фильтров и полные `ReportRequest`/`DailyReportRequest` сериализуются
  `model_dump(mode="json", by_alias=True, exclude_none=True)`; фильтры — в
  `{"filters": [...]}` (пустой список — `{"filters": []}`), запрос отчёта —
  `{"filters": [...], "settings": {...}}`, дневной — `{"date":
  "YYYY-MM-DD", "settings": {...}}`.
- Списки в query (`bot_ids` в `switched_sessions`) передаются повторяющимся
  параметром `botIds` (httpx строит повторы из списка).

Методы:

- `list_filters(analytics_section: str) -> list[FilterInfo]` —
  `GET /api/v1/reporter/filters`, query `analyticsSection`.
- `filter_options(filter_key: str, analytics_section: str, *,
  filters: Sequence[AnalyticsFilter] = (), page: int | None = None,
  size: int | None = None) -> list[FilterOption]` —
  `POST /api/v1/reporter/filter-options`, query `filterKey`,
  `analyticsSection`, `page`/`size`; тело `{"filters": [...]}`.
- `interval_filter_options(filter_key: str, analytics_section: str, *,
  filters: Sequence[AnalyticsFilter] = ()) -> IntervalFilterOptions` —
  `POST /api/v1/reporter/interval-filter-options`; query `filterKey`,
  `analyticsSection`, тело `{"filters": [...]}`.
- `sessions(filters=(), *, project_short_name=None, page=0, size=20,
  need_labels=False, need_session_data=False) -> SessionsPage` —
  `POST /api/v1/reporter/sessions/filter`; query `projectShortName`,
  `page`, `size`, `needToReturnSessionLabels`, `needToReturnSessionData`.
- `messages(filters=(), *, project_short_name=None, page=0, size=20) ->
  MessagesPage` — `POST /api/v1/reporter/messages/filter`.
- `clients(filters=(), *, project_short_name=None, page=0, size=20) ->
  ClientsPage` — `POST /api/v1/reporter/clients/filter`.
- `session_stats(filters=(), *, project_short_name=None, interval_type=None,
  step=None, timezone=None) -> StatsSeries` —
  `POST /api/v1/reporter/stats/sessions/with-advanced-filters`; query
  `projectShortName`, `intervalType`, `step`, `timezone`, тело
  `{"filters": [...]}`; `interval_type` задаёт размер интервала серии,
  `step` — шаг интервалов, `timezone` — смещение.
- `message_stats(...)` — аналогично для
  `POST /api/v1/reporter/stats/messages/with-advanced-filters`.
- `unique_clients(*, project_short_name=None) -> list[ProjectUniqueClients]` —
  `GET /api/v1/reporter/stats/unique-clients`.
- `switched_sessions(date_from: date, date_to: date,
  transfer_to_operator_method: str, *, text_for_transfer: str | None = None,
  project_short_name: str | None = None,
  bot_ids: Sequence[str] | None = None, timezone: int | None = None) ->
  StatsSeries` — `GET /api/v1/reporter/stats/switched-sessions`; метод из
  `TRANSFER_TO_OPERATOR_METHODS`; `date_from`/`date_to` передаются
  `YYYY-MM-DD`; `date_from <= date_to`.
- `automation_report(period_from: datetime, period_to: datetime, *,
  project_short_name: str | None = None,
  filters: Sequence[AnalyticsFilter] = ()) -> AutomationReport`: добавляет
  `DateTimeRangeFilter(key="MESSAGE_TIME", from_=period_from,
  to=period_to)` к переданным фильтрам; запрещены фильтры с ключами
  `MESSAGE_TIME` и `TRANSFER_TO_OPERATOR`, а также любой повтор ключа
  `filter.key` среди переданных фильтров (до добавления фильтра периода) —
  `ConfigurationError`; вызывает `session_stats` дважды:
  с `RadioFilter(key="TRANSFER_TO_OPERATOR", option="ANY")` и с
  `option="WITHOUT_TRANSFER"`; `total_count`/`without` преобразуются в `int`
  только если число конечное, неотрицательное и целое (иначе
  `ReportPlatformError`); `transferred_sessions = max(total - without, 0)`,
  `share = min(without, total) / total` при `total > 0`, иначе `None`.
- `create_sessions_report(request: ReportRequest, *, project_short_name=None)
  -> ReportHandle` — `POST /api/v1/async/reporter/reports/sessions`;
  `create_messages_report(...)` — `.../messages`;
  `create_clients_report(...)` — `.../clients`;
  `create_daily_report(request: DailyReportRequest) -> ReportHandle` —
  `.../daily`. Успех — `200` (тело пустое), `requestId` из заголовка
  `Z-Request-id` (регистр не важен); пустой заголовок —
  `ResponseDecodeError(method="POST", url=<путь>)`.
- `wait_for_report(request_id: str, *, timeout: float = 300.0,
  poll_interval: float = 1.0) -> ReportTask`: long polling Async API;
  игнорирует события с другим `request_id`; событие с `is_ok=False` или
  непустым `error` — `ReportPlatformError` с извлечёнными `error_code`/
  `error_message`; не-dict `payload` — `ReportPlatformError`; payload не
  соответствует `ReportTask` — `ModelDecodeError`; статусы:
  `COMPLETED` → `ReportTask`, `CREATED`/`STARTED` → продолжаем,
  `FAILED`/`STOPPED`/`DELETED` → `ReportGenerationError(request_id=...,
  task_id=..., status=...)`, неизвестный → `ReportPlatformError`; истёк
  дедлайн → `ReportTimeoutError`.
- `list_tasks() -> list[ReportTask]` — `GET /api/v1/reporter/reports`
  (`ReportTaskList`); `get_task(task_id: str) -> ReportTask` — `GET
  .../reports/tasks/{task_id}`; `delete_task(task_id: str) -> None` —
  `DELETE .../reports/tasks/{task_id}`; `delete_completed_tasks() -> None` —
  `DELETE /api/v1/reporter/reports` (документирует, что удаляет завершённые
  задачи всего аккаунта; E2E его не вызывает).
- Метки сессий: `list_session_labels() -> list[SessionLabel]`,
  `create_session_label(payload: SessionLabelCreate) -> SessionLabel`,
  `update_session_label(label_id: int, payload: SessionLabelCreate) -> None`,
  `delete_session_label(label_id: int) -> None`.
- Метки сообщений: `list_message_labels() -> list[MessageLabel]`,
  `get_message_label(label_id: int) -> MessageLabel`,
  `create_message_label(payload: MessageLabelCreate) -> MessageLabel`,
  `update_message_label(label_id: int, payload: MessageLabelUpdate) -> None`,
  `delete_message_label(label_id: int) -> None`.
- Эксперименты: `list_experiments(project_short_name: str) -> list[
  ScenarioExperiment]` (`GET .../scenario-exeperiments`),
  `create_experiment(project_short_name: str, payload:
  ScenarioExperimentCreate) -> ScenarioExperiment` (`POST` с query
  `projectShortName` и JSON-телом), `stop_experiment(project_short_name:
  str, experiment_key: str) -> None` (`POST .../stop` с query
  `projectShortName` и `experimentKey`, без тела), `delete_experiment(
  project_short_name: str, experiment_key: str) -> None` (`DELETE` с query
  `projectShortName` и `experimentKey`), `count_experiment_sessions(
  project_short_name: str) -> list[ExperimentJoinedSessions]` (`GET
  .../count-sessions` с query `projectShortName`).

### Валидаторы (`validation.py`)

- `validate_report_file_url(value: str) -> str` — только относительный путь
  `/api/reporter/accounts/{accountId}/reports/tasks/{taskId}/download`:
  `path.split("/")` даёт ровно 9 элементов (8 непустых сегментов: `api`,
  `reporter`, `accounts`, `accountId`, `reports`, `tasks`, `taskId`,
  `download`), `accountId` — положительное целое из цифр (без знака и
  нулевого значения), `taskId` — непустой сегмент без `/`, `\`, `%`, `.`,
  `..`, пробелов и управляющих символов; запрещены схема/host, query,
  fragment, `\`, пробелы, `%` и управляющие символы во всём значении.
  Возвращает путь без изменений.
- `build_report_file_url(account_id: int, task_id: str) -> str` — проверяет
  положительный `account_id` (не `bool`) и безопасный `task_id`, собирает
  путь; `account_id` дополнительно проверяется `validate_positive_id`.

### Скачивание и разбор (`web/reports.py`, `report_parsing.py`)

- `ReportTable` (dataclass, `slots=True`, `frozen=True`): `headers:
  tuple[str, ...]`, `rows: tuple[tuple[str, ...], ...]`; `repr`/`str` —
  `ReportTable(columns=<len(headers)>, rows=<len(rows)>)` без заголовков и
  строк.
- `ReportFile` (dataclass, `slots=True`): `content: bytes`,
  `content_type: str | None`, `filename: str | None`, `file_type: str | None`,
  `with_header: bool`, `delimiter: str`; `repr`/`str` —
  `ReportFile(size=<len(content)>, file_type=...)` без содержимого и имени.
  Метод `parse(*, file_type: str | None = None, with_header: bool | None =
  None, delimiter: str | None = None) -> ReportTable`: явные аргументы
  перекрывают свойства; `file_type` при `None` определяется по содержимому
  (`PK` → `XLSX`, иначе `CSV`); `delimiter`/`with_header` по умолчанию из
  свойств; вызывает `parse_report`.
- `parse_report(content: bytes, *, file_type: str | None = None,
  delimiter: str = ",", with_header: bool = True) -> ReportTable`:
  - `file_type`: регистр не важен (`CSV`/`XLSX`), `None` — автоопределение
    `PK` → XLSX, иначе CSV; иное — `ReportParseError`.
  - CSV: строгое `utf-8-sig` декодирование; `csv.reader` с `delimiter`;
    при `with_header` первая строка — `headers`, остальные — `rows`; пустые
    строки пропускаются; ошибки декодирования/`csv.Error` —
    `ReportParseError` без содержимого.
  - XLSX: `zipfile` + `ElementTree`; первый лист по порядку
    `xl/workbook.xml` (через `xl/_rels/workbook.xml.rels`), fallback —
    первый `xl/worksheets/sheet*.xml` по номеру; `xl/sharedStrings.xml` при
    наличии (склейка всех `<t>` в `<si>`); ячейки: `inlineStr` — текст
    `<is>`, `s` — индекс в shared strings, `str` — `<v>`, `b` — `TRUE`/`FALSE`,
    числовые/без `t` — `<v>` строкой; пропущенные ячейки дополняются `""` по
    ссылке `r` (A1, B1, ...); при `with_header` первая строка — `headers`;
    пустой/битый архив, отсутствие листа, ошибка XML — `ReportParseError`.
- `ReportFilesService(transport: HttpTransport, account: AccountResolver)`:
  `download(task: ReportTask | str, *, file_type: str | None = None,
  with_header: bool | None = None, delimiter: str | None = None) ->
  ReportFile`:
  - путь: из `task.file_url`, если задан, иначе `build_report_file_url(
    task.account_id, task.task_id)`; для строки — `validate_report_file_url`;
    явные аргументы перекрывают настройки задачи; для строки по умолчанию
    `file_type=None`, `with_header=True`, `delimiter=","`;
  - `accountId` из проверенного пути сравнивается с `await account.resolve()`;
    расхождение — `ConfigurationError` до запроса;
  - GET через веб-транспорт с `Accept: */*`; ответ не-2xx — ошибки
    транспорта (редиректы не следуются, `3xx` становится `ApiError`);
    `filename` — из `Content-Disposition` (`filename*=UTF-8''...`
    предпочтительно, затем `filename=...`), только basename после
    URL-декодирования; `content_type` — из заголовка;
  - `file_type`/`with_header`/`delimiter` — переданные явно, из
    `task.settings` или значения по умолчанию.

## Обработка ошибок и крайние случаи

- `requestId` отсутствует в заголовке создания отчёта — `ResponseDecodeError`
  (`method="POST"`, путь без токена).
- Событие Async API: `isOk=false`/непустой `error` → `ReportPlatformError`
  (`error_code`/`error_message` в атрибутах, не в `str`/`repr`);
  не-dict `payload` → `ReportPlatformError`; несоответствие `ReportTask` →
  `ModelDecodeError`; события чужого `requestId` игнорируются; статусы
  `FAILED`/`STOPPED`/`DELETED` → `ReportGenerationError`; неизвестный статус
  → `ReportPlatformError`; `CREATED`/`STARTED` → опрос; таймаут →
  `ReportTimeoutError` с `timeout` и `request_id`.
- Неверные `timeout`/`poll_interval` (≤ 0, `bool`, `nan`, `inf`) — `ConfigurationError`.
- `404` на задачу/метку/эксперимент — `NotFoundError` (через транспорт);
  `400` синхронной валидации — `ApiError` с телом (тело не в `str`).
- Скачивание по абсолютному/чужому URL, URL с query/неверной структурой, или
  отчёту другого аккаунта — `ConfigurationError` до запроса.
- Файл и таблица отчёта могут содержать персональные данные: ни `repr`/`str`
  `ReportFile`, `ReportTable`, ни `repr`/`str` текстовых моделей, ни
  сообщения ошибок не содержат содержимого; примеры в README не печатают
  строки отчёта.
- Пустой отчёт (0 строк) — валидный `ReportTable` с заголовками (если они
  есть); отчёт без заголовка (`with_header=False`) — `headers=()`, все
  строки в `rows`; пустой файл CSV — `ReportTable(headers=(), rows=())`.
- `automation_report` при `total == 0` — счётчики 0 и `share=None`; при
  неатомарности `without > total` — `transferred_sessions=0`,
  `share` ограничен `1.0`; нецелые/отрицательные/бесконечные `totalCount` —
  `ReportPlatformError`.
- Дублирующиеся/запрещённые фильтры в `automation_report`, обратный порядок
  периода — `ConfigurationError`.

## Тестирование

Unit (без сети, `httpx.MockTransport`):

- модели фильтров: дискриминированный разбор, сериализация `from`/дат с
  миллисекундами и `Z`, валидация ключей/опций и `ReportSettings`
  (форматы, разделитель, `exclude_none`); `repr`/`str` клиентов, сессий,
  сообщений, задач не раскрывают текст/JSON/`model_extra`;
- `ReportTask` из payload события (epoch-мс) и из карточки задачи
  (ISO-строка), `ReportTaskList`;
- `ReporterService`: пути, query, тела запросов, пагинация, `Z-Request-id`,
  ожидание (инжектируемые `sleep`/`monotonic`), классификация статусов,
  `ReportPlatformError` (isOk false, error, не-dict payload, неизвестный
  статус), `ModelDecodeError`, таймаут, игнор чужого `request_id`,
  `automation_report` (два запроса, доля, ноль сессий, `without > total`,
  нецелые счётчики, запрещённые фильтры, naive/aware время), метки,
  эксперименты; `repr`/`str` ошибок без `error_message`;
- `validate_report_file_url`/`build_report_file_url` (валидные и опасные
  значения, границы сегментов, `bool`), `ReportFilesService.download`
  (веб-транспорт, `Accept`, имя из `Content-Disposition`, включая `../`,
  `%2F`, `%5C`, пустой и некорректный заголовок, проверка `accountId` с
  `AccountResolver`, явные переопределения настроек, `ReportTask` и строка
  URL); привязка `PublicClient.reporter`/`WebClient.report_files` к
  правильным транспорту и `AccountResolver` в `test_client.py`/
  `test_web_client.py`, сохранение экспортов R0–R6 в `test_package.py`;
- `parse_report`: CSV с `,`/`;`, BOM, `with_header=False`, пустой отчёт,
  ошибки декодирования; XLSX с `inlineStr`, shared strings, числами,
  пропущенными ячейками, выбором листа по `workbook.xml`, битым архивом;
  автоопределение формата; `ReportFile.parse`; `repr`/`str` `ReportFile` и
  `ReportTable` без содержимого; `ReportParseError` без содержимого.

E2E (облако; временные проекты `e2e-r7-`, метки/эксперименты/задачи/проекты
создаются тестом и удаляются в `finally`; трогать чужие ресурсы запрещено;
без `JAICP_*` тесты пропускаются; секреты и содержимое отчётов не печатаются;
параллельный запуск на общем аккаунте не предполагается):

- на временном проекте публикуется `main.sc`, проводится диалог через
  тестовый виджет R6 (`start`, `hello`), затем опросом `sessions` (до ~90 с)
  ждём появления сессии; это даёт непустые данные;
- фильтры на непустых данных: `sessions` с `TRANSFER_TO_OPERATOR=
  WITHOUT_TRANSFER` содержит сессию, с `WITH_TRANSFER` — пуст; `messages`
  возвращает не менее 2 сообщений; `clients` отвечает корректной страницей;
  `list_filters("SESSIONS")` содержит ожидаемые ключи; `filter_options` и
  `interval_filter_options` работают; `automation_report` возвращает
  `total_sessions >= 1`, `without_transfer_sessions >= 1`,
  `transferred_sessions == 0`, `share == 1.0`; `switched_sessions`
  выполняется; неизвестный ключ фильтра даёт `ApiError` (`400`);
- отчёты на непустых данных: создание отчёта сообщений CSV с `delimiter=";"`
  и сессий XLSX, ожидание через Async API, `get_task`/`list_tasks`,
  скачивание веб-сессией (`web.report_files.download`), разбор
  `ReportTable`: заголовки непустые (12 и 17 колонок), число строк =
  `total_count >= 1`, значения разобраны; отчёт сессий с фильтром
  `TRANSFER_TO_OPERATOR=WITH_TRANSFER` даёт `total_count == 0` и 0 строк;
  отчёт с некорректным `dateTimeFormat` даёт `ReportGenerationError`
  (`FAILED`); `delete_task` переводит свою задачу в `DELETED`;
- метки: сессионная метка с уникальным именем `e2e-r7-` — создание, список,
  изменение, удаление; метка сообщения — создание/чтение/изменение/удаление,
  если в аккаунте есть существующая группа меток (иначе проверяется только
  пустой список); очистка только созданных тестом id в `finally`;
- эксперимент на временном проекте: создание, список, подсчёт сессий,
  остановка, удаление (с `projectShortName`), очистка в `finally`;
- отдельный тест проверяет отсутствие оставшихся проектов `e2e-r7-`.

## Документация

- `docs/knowledge/reports.md` — проверенные факты Reporter API v2, пути,
  авторизация, форматы, ошибки, метки/эксперименты, ограничения on-prem.
- `docs/knowledge/README.md` — ссылка на `reports.md`.
- `docs/knowledge/platform.md`, `docs/knowledge/public-api.md` — ссылка и
  уточнение путей/метрики автоматизации.
- `docs/plans/roadmap.md` — R7 «готов», открытый вопрос № 1 закрыт
  (источник метрики — Reporter API stats).
- `README.md` — раздел «Отчёты и аналитика» с примером (без печати строк
  отчёта и секретов).
- `CHANGELOG.md` — записи в `[Unreleased]`.
- `docs/plans/2026-12-19-r7-reports-analytics-design.md` и план этапа.

## Риски и открытые вопросы

- On-prem 2026.1/2026.2 Reporter API v2 и скачивание файла веб-сессией не
  проверялись — требует проверки на целевых сборках.
- `fileUrl` и формат XLSX/CSV могут измениться между сборками; парсер
  написан защитно с типизированной `ReportParseError`. Возможный редирект
  `fileUrl` на CDN не поддерживается: транспорт не следует редиректам и
  вернёт `ApiError` на `3xx`.
- Сломанные на облаке `GET` метки сессии по id и группы меток сообщений
  задокументированы; при исправлении платформы добавятся отдельной задачей.
- Удаление задач отчётов account-wide (`delete_completed_tasks`) затрагивает
  все задачи аккаунта — метод документирует это и не используется в E2E для
  очистки (удаляются только свои задачи по `task_id`).
- Индексация данных аналитики может задержаться; E2E ждёт появления сессии
  с таймаутом и не зависит от содержимого чужих проектов. E2E R7 использует
  тестовый виджет R6 как источник данных на временном проекте: этап R7 его
  не изменяет, но сбой R6 заблокирует и R7 E2E, а ожидание индексации
  добавляет ~5–10 секунд к прогону.
- Источник метрики автоматизации зафиксирован: `TRANSFER_TO_OPERATOR` через
  `stats/sessions`; открытый вопрос roadmap закрыт, `AUTOMATION_STATUS`
  остаётся фильтром.

## Критерии успеха

- Публичные интерфейсы выше работают на облаке и покрыты unit-тестами и
  E2E-сценариями; непустые отчёты CSV (`;`) и XLSX скачиваются и
  разбираются; фильтры применяются; ошибки генерации типизированы
  (`ReportGenerationError`, `ReportPlatformError`, `ReportTimeoutError`,
  `ReportParseError`).
- `automation_report` возвращает долю сессий без перевода на оператора;
  метод и ограничения присутствуют в README и `docs/knowledge/reports.md`.
- Обновлены все документационные артефакты из раздела «Документация».
- `ruff format`, `ruff check`, `mypy`, `pytest -m "not e2e"` зелёные;
  полный E2E прогон на облаке зелёный; дизайн и план одобрены ревьювером
  планов, код — отдельным ревьювером кода.
