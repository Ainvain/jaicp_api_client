# Отчёты и аналитика: Reporter API v2 — проверенные факты

Проверено на облачном тестовом инстансе 2026-12-19 unified-токеном (Bearer)
и веб-сессией (`Product: botadmin`) на временном проекте и тестовом аккаунте.
Сырые ответы, идентификаторы и данные диалогов остались вне репозитория.
Статусы: `проверено`, `требует проверки`.

## Пути и авторизация

- Reporter API v2: `/api/v1/reporter/...`; запуск отчётов:
  `/api/v1/async/reporter/reports/{sessions,messages,clients,daily}`. —
  проверено
- `/api/v1/reporter/*` и `/api/v1/async/*` требуют Bearer (unified-токен);
  веб-сессия получает `403 apigateway.common.missing_access_token`. —
  проверено
- Скачивание готового файла идёт по относительному `fileUrl` вида
  `/api/reporter/accounts/{accountId}/reports/tasks/{taskId}/download` (без
  `/api/v1`) только веб-сессией (cookie + `Product: botadmin`); Bearer
  возвращает `401 reporter.common.auth_required`. — проверено

## Запуск отчётов и задачи

- `POST .../reports/{sessions,messages,clients}` принимает query
  `projectShortName` (необязателен) и JSON
  `{"filters": [...], "settings": {...}}`; `.../reports/daily` — JSON
  `{"date": "YYYY-MM-DD", "settings": {...}}`, query проекта не нужен. —
  проверено
- Успешный запуск — `200` с **пустым телом** и заголовком `Z-Request-id`
  (UUID); `requestId` в теле, как в спецификации `AsyncTaskDto`,
  отсутствует. — проверено
- `GET /api/v1/async/events?requestId=...` возвращает событие с `isOk: true`,
  `error: null` и `payload` задачи (`taskId`, `accountId`, `creationTime` epoch-мс
  числом, `status`, `reportType`, `settings`, `projectShortName`, `writeCount`,
  `totalCount`, `fileName`, `isAdminReport`, `launchCount`); `fileUrl` в событии
  нет. — проверено
- `GET /api/v1/reporter/reports/tasks/{taskId}` у задачи `COMPLETED` содержит
  `fileUrl` и отдаёт `creationTime` ISO-строкой (`...SSSZ`);
  `settings.withHeader` и `settings.delimiter` в карточке могут быть `null`
  (клиент подставляет значения по умолчанию). — проверено
- `GET /api/v1/reporter/reports` → `{"tasks": [...]}`; `DELETE
  .../tasks/{taskId}` → `200`, после чего карточка имеет `status: DELETED`;
  `DELETE /api/v1/reporter/reports` удаляет завершённые задачи аккаунта. —
  проверено
- `GET` отсутствующей задачи — `404 reporter.common.resource_not_found`. —
  проверено
- Неизвестный `fileType` или ключ фильтра — `400` с пустым телом; неверный
  тип фильтра — `500`; `AUTOMATION_STATUS=NOT_IMPORTANT` —
  `500 reporter.common.common_error` (допустимы `YES`/`NO`/`UNDEFINED`).
  Несуществующий `projectShortName` и обращённый период дают `COMPLETED` с
  нулём строк. — проверено
- Некорректный `settings.dateTimeFormat` создаёт задачу, но событие приходит с
  `isOk: true`, `error: null` и `payload.status: "FAILED"`: признак ошибки —
  статус задачи. Статусы: `CREATED`, `STARTED`, `STOPPED`, `COMPLETED`,
  `FAILED`, `DELETED`. — проверено

## Скачивание, CSV и XLSX

- `fileUrl` отвечает `200 application/octet-stream` и заголовком
  `Content-Disposition: attachment; filename*=UTF-8''<имя>.csv|.xlsx`; в
  `fileName` задачи расширения нет. — проверено
- CSV: применяется `settings.delimiter` (по умолчанию `,`, проверено `;`), строки
  с `CRLF`, BOM отсутствует, строго UTF-8; первая строка — заголовки при
  `withHeader: true`; у отчёта сообщений 12 колонок. — проверено
- XLSX: zip с `xl/worksheets/sheet1.xml`; текст — `t="inlineStr"`
  (`<is><t>...</t></is>`), числа — `t="n"`/без `t` с `<v>`; `xl/sharedStrings.xml`
  может быть пустым (`count="0"`); у отчёта сессий 17 колонок. — проверено
- Данные тестового виджета R6 попадают в Reporter API (сессии, сообщения, отчёты)
  с задержкой индексации около 5 секунд; фильтр `WITHOUT_TEST_SESSIONS` по
  умолчанию не отсекает тестовые сессии. — проверено

## Фильтры и справочники

- `GET /api/v1/reporter/filters?analyticsSection=<section>` → массив `FilterInfo`
  (`key`, `type`, `label`, `isDefault`, `isRequired`, `settings`). `settings`
  содержит `staticOptions`, `comparisonOptions`, `defaultValue`, `helpMessage`,
  `helpLink`, `placeholder` и др. Секции: `CLIENTS`, `SESSIONS`, `CLIENTS_DIALOGS`,
  `REPORTS_ACTIVITY`, `REPORTS_EFFICIENCY`, `REPORTS_SESSION_TOPIC`,
  `REPORTS_SESSION_RESULT`, `REPORTS_SCENARIO_ACTION`; в `SESSIONS` 34 фильтра. — проверено
- Тела фильтров — дискриминированный union по `type`: `TEXT` (`values`,
  `comparisonType`, `isCaseSensitive`), `DATE_TIME_RANGE` (`from`/`to` в
  `YYYY-MM-DDTHH:MM:SS.mmmZ`), `NUMERIC_RANGE` (`from`/`to`), `CHECKBOX`
  (`options`, опционально `comparisonType`; пустой `options` допустим с
  `NOT_EXISTS`), `RADIO` (`option`), `TREE` (`options`, `comparisonType`),
  `COMPOSITE_FILTER` (`options: [{key, value?, caseSensitive,
  comparisonOption}]`), `CUSTOM_FIELDS_IN_RESPONSE` (`responseDataJsonPaths`).
  — проверено
- `POST /api/v1/reporter/filter-options?filterKey=...&analyticsSection=...`
  принимает `{"filters": [...]}` и query `page`/`size`; возвращает массив
  `FilterOption {value, label, isSelected, frequency?, parentValue?,
  childValues?}`. `POST .../interval-filter-options` возвращает
  `{minValue, maxValue}`. — проверено

## Выборки, статистика и автоматизация

- `POST /api/v1/reporter/sessions/filter` → `{paging, sessions,
  filterSetId}`; параметры `projectShortName`, `page`, `size`,
  `needToReturnSessionLabels`, `needToReturnSessionData`; даты (`startTime` и
  др.) — ISO-строки `...SSSZ`, счётчики — int. — проверено
- `POST /api/v1/reporter/messages/filter` → `{paging, messages,
  filterSetId}`; `timestamp`/`sessionStartTime` — ISO-строки; поля
  `question`, `textAnswer`, `data`, `nlpInfo`, `labels` и дополнительные
  поля сохраняются. — проверено
- `POST /api/v1/reporter/clients/filter` → `{paging, clients, filterSetId}`;
  `joinDate`/`lastVisitDate` — ISO-строки, `accountId` — int, `isBlocked` —
  bool. — проверено
- `POST /api/v1/reporter/stats/sessions/with-advanced-filters` и
  `.../messages/with-advanced-filters` принимают query `projectShortName`,
  `intervalType` (`HOUR`…`YEAR`), `step`, `timezone` и тело `{"filters":
  [...]}`; отвечают `{stats: [{ts: int, value: float}], totalCount: float,
  filterSetId}`. — проверено
- `GET /api/v1/reporter/stats/unique-clients?projectShortName=...` → массив
  `{projectShortName, totalCount}`. — проверено
- `GET /api/v1/reporter/stats/switched-sessions` принимает `dateFrom`, `dateTo`
  (`YYYY-MM-DD`), `transferToOperatorMethod` (`SWITCH`|`TEXT`),
  `textForTransfer`, `projectShortName`, `timezone`, `botIds` (повторяющийся
  query или через запятую). — проверено
- В `SESSIONS`: `TRANSFER_TO_OPERATOR` — `ANY`/`WITH_TRANSFER`/`WITHOUT_TRANSFER`;
  `AUTOMATION_STATUS` — `YES`/`NO`/`UNDEFINED` (метка сценария через
  `$analytics.setAutomationStatus`). `stats/sessions` с `TRANSFER_TO_OPERATOR`
  даёт согласованные счётчики: `WITHOUT_TRANSFER` + `WITH_TRANSFER` = `ANY`. — проверено
- `automation_report` клиента делает два запроса `session_stats` с
  `TRANSFER_TO_OPERATOR` (`ANY` и `WITHOUT_TRANSFER`) и возвращает
  `total_sessions`, `without_transfer_sessions`, `transferred_sessions`, `share`
  (доля без перевода; при нуле сессий `share=None`). — проверено (E2E облака)

## Метки и эксперименты

- `GET /api/v1/reporter/logs/labels/sessions` (в спецификации только `POST`)
  → массив `{id, name, priority}`; `POST` с `{name, priority}` возвращает
  метку; `PUT /{id}` с `{name, priority}` — `200` с пустым телом; `DELETE
  /{id}` — `200`. `GET /{id}` отвечает `500` — сломанный endpoint. — проверено
- `GET /api/v1/reporter/message/labels` → метки с вложенной группой `{id,
  name, priority}`; `POST` с `{name, priority, group}` возвращает метку;
  `GET /{id}` работает; `PUT /{id}` с `{name, groupId, priority}` — пустое
  тело; `DELETE /{id}` — `200`. `POST /message/labels/groups` — `405`, `GET`
  списка групп — `500`. — проверено
- `POST /api/v1/reporter/scenario-exeperiments?projectShortName=...` с телом
  `{key, description?, branches: [{key, description?}]}` возвращает
  эксперимент (`status` по умолчанию `RUNNING`); `GET` — список;
  `POST .../stop` — `projectShortName` + `experimentKey`; `GET
  .../count-sessions` — `[{key, count}]`. — проверено
- `DELETE /api/v1/reporter/scenario-exeperiments` требует query
  `projectShortName` и `experimentKey` (в спецификации `projectShortName`
  пропущен); без него — `400 reporter.common.missing_required_parameter`. — проверено

## Ограничения

- Проверено только на облаке; on-prem 2026.1/2026.2 и редирект `fileUrl` на CDN — требует проверки (`ApiError` на `3xx`).
- Не выставляются: назначение меток на реальные сессии/сообщения, `join` эксперимента,
  отчёты телефонии/`client-list`/`message-reaction`, комментарии, маршруты — по решению этапа.
