# R7. Отчёты и аналитика — план (часть 1)

- Статус: done
- Дата: 2026-12-19
- Ревизия: 3 (разбит на две части; часть 1 — ядро, парсер, скачивание и
  `ReporterService`; часть 2 — `docs/plans/2026-12-19-r7-reports-analytics-plan-2.md`)
- Ревьювер: ревьювер планов (субагент)
- Ревью кода: approved (2026-12-19, отдельный субагент)
- Вердикт: approved (2026-12-19, ревизия 3)
- Ветка: `feat/r7-reports-analytics` (правки на месте, в корне репозитория)
- Базовая ветка: `main`
- Дизайн: `docs/plans/2026-12-19-r7-reports-analytics-design.md`
- Команда тестов: `uv run pytest -m "not e2e" -q`

## Цель

Реализовать Reporter API v2: `PublicClient.reporter` (`ReporterService`) для
фильтров, выборок сессий/сообщений/клиентов, статистики, меток, экспериментов
и асинхронных отчётов; `WebClient.report_files` (`ReportFilesService`) для
скачивания файла отчёта веб-сессией и `parse_report` для разбора CSV/XLSX;
`automation_report` для доли сессий без перевода на оператора; типизированные
ошибки, документацию, базу знаний и E2E. Вне рамок: отчёты телефонии,
client-list, message-reaction, state-routes, by-session/by-client/page-in,
комментарии, назначение меток на сессии/сообщения, join эксперимента,
управление группами меток и `GET` метки сессии по id (сломаны на облаке), R4,
R6, R8–R10, новые зависимости; версия остаётся `0.0.1`.

## Влияние на публичный API

Новые экспорты `jaicp_api_client`: `ReporterService`, `ReportFilesService`,
`ReportFile`, `ReportTable`, `parse_report`, модели и константы Reporter API,
ошибки `ReportError`, `ReportGenerationError`, `ReportPlatformError`,
`ReportTimeoutError`, `ReportParseError`. Валидаторы
`validate_report_file_url`/`build_report_file_url` — в
`jaicp_api_client.validation`. Аддитивно: `PublicClient.reporter`,
`WebClient.report_files`; R0–R6 не переписываются. Записи — в `[Unreleased]`
`CHANGELOG.md`.

## Архитектура (кратко)

- `errors.py`, `validation.py` — типизированные ошибки и проверка `fileUrl`.
- `models/reporter.py` — модели фильтров, запросов, задач, данных, меток и
  экспериментов.
- `report_parsing.py` — `ReportTable` и `parse_report` (CSV/XLSX на stdlib).
- `services/reporter.py` — `ReporterService` поверх `HttpTransport` (Bearer).
- `web/reports.py` — `ReportFile`, `ReportFilesService` поверх веб-транспорта
  и `AccountResolver`.
- Привязка к фасадам и экспорты — в части 2 плана (T10–T12).

## Задачи

### T1. Ошибки отчётов

- Файлы: `src/jaicp_api_client/errors.py`,
  `tests/unit/test_errors.py`
- Шаги: 1) падающие тесты:
  - `ReportError` наследует `JaicpError`, принимает `message` и
    keyword-only `request_id`, `task_id`, `status` (по умолчанию `None`),
    хранит их как атрибуты; `str`/`repr` содержат только сообщение;
  - `ReportGenerationError` наследует `ReportError`, требует `status`,
    хранит `request_id`, `task_id`, `status`;
  - `ReportPlatformError` наследует `ReportError`, принимает `error_code`,
    `error_message`; `str`/`repr` не содержат `error_message` (проверить
    значением `"raw-error-message"`);
  - `ReportTimeoutError` наследует `ReportError`, требует `timeout`;
    `str`/`repr` не содержат `timeout`;
  - `ReportParseError` наследует `JaicpError` (не `ReportError`), хранит
    только сообщение; все сообщения по-русски;
  2) реализация в `errors.py` после `TestWidgetTimeoutError`:
    `ReportError` вызывает `super().__init__(message)` и сохраняет атрибуты;
    `ReportGenerationError`/`ReportPlatformError`/`ReportTimeoutError`
    передают общие поля в `ReportError`; `ReportParseError(JaicpError)`.
- Проверка: `uv run pytest tests/unit/test_errors.py -q`
- Готово, когда: новые тесты зелёные, прежние ошибки не изменились.
- Коммит: `feat(reports): add report errors`

### T2. Валидация `fileUrl` отчёта

- Файлы: `src/jaicp_api_client/validation.py`,
  `tests/unit/test_validation.py`
- Шаги: 1) падающие тесты:
  - `validate_report_file_url` возвращает как есть
    `/api/reporter/accounts/1001/reports/tasks/task-1/download` и
    `/api/reporter/accounts/1001/reports/tasks/a.b-c/download`;
  - `build_report_file_url(1001, "task-1")` даёт
    `/api/reporter/accounts/1001/reports/tasks/task-1/download`;
  - отклоняются с `ConfigurationError` без значения: не-строка, пустая
    строка/пробелы, абсолютный URL, `//host/...`, другой префикс, неверное
    число сегментов, пустой/нечисловой/нулевой/отрицательный `accountId`,
    пустой/`.`/`..`/содержащий `%`/`\`/пробел/управляющий символ `taskId`,
    query, fragment, `%`, `\`, пробелы/управляющие символы в значении;
    `build_report_file_url` отклоняет `bool`, `0`, отрицательный
    `account_id` и небезопасный `task_id`;
  2) реализация в `validation.py`: проверка типа/пробелов/управляющих
    символов, запрет `?`, `#`, `\`, `%`, обязательный префикс
    `/api/reporter/accounts/`, `parts = value.split("/")` требует
    `len(parts) == 9` и элементы
    `["", "api", "reporter", "accounts", account, "reports", "tasks",
    task, "download"]`, `account` — только цифры и `int(account) > 0`,
    `task` не `.`/`..` и не содержит `/`; `build_report_file_url` вызывает
    `validate_positive_id(account_id, "account_id")`, проверяет безопасность
    `task_id` (непустая строка без `/`, `\`, `%`, пробелов, управляющих
    символов, не `.`/`..`) и возвращает путь.
- Проверка: `uv run pytest tests/unit/test_validation.py -q`
- Готово, когда: новые тесты зелёные, прежние валидаторы не изменились.
- Коммит: `feat(reports): validate report file url`

### T3. Модели фильтров, запросов и задач отчётов

- Файлы: `src/jaicp_api_client/models/reporter.py` (новый),
  `src/jaicp_api_client/models/__init__.py`,
  `tests/unit/test_reporter_models.py` (новый)
- Шаги: 1) падающие тесты:
  - константы: `ANALYTICS_SECTIONS` (8 значений из дизайна),
    `REPORT_FILTER_KEYS` (40 ключей), `REPORT_FILE_TYPES == ("XLSX", "CSV")`,
    `REPORT_TASK_STATUSES`, `INTERVAL_TYPES`, `TRANSFER_TO_OPERATOR_METHODS`,
    `TRANSFER_TO_OPERATOR_OPTIONS`, `AUTOMATION_STATUS_OPTIONS` — кортежи
    ожидаемых значений;
  - фильтры: `TextFilter`, `CheckboxFilter`, `RadioFilter`, `TreeFilter`,
    `CustomFieldsInResponseFilter`, `CompositeFilter` сериализуются через
    `model_dump(mode="json", by_alias=True, exclude_none=True)` с ключом
    `type` (`"TEXT"`, `"CHECKBOX"`, `"RADIO"`, `"TREE"`,
    `"CUSTOM_FIELDS_IN_RESPONSE"`, `"COMPOSITE_FILTER"`), `option`,
    `options`, `comparisonType`, `responseDataJsonPaths`, `CompositeOption`
    (`key`, `comparisonOption`, `value`, `caseSensitive`);
    `DateTimeRangeFilter(key="MESSAGE_TIME", from_=datetime(2026, 1, 2, 3, 4,
    5, 123456, tzinfo=UTC), to="2026-01-02T05:00:00Z")` даёт JSON
    `{"key": "MESSAGE_TIME", "type": "DATE_TIME_RANGE", "from":
    "2026-01-02T03:04:05.123Z", "to": "2026-01-02T05:00:00.000Z"}`;
    naive `datetime` считается UTC; `NumericRangeFilter` сериализует
    числовые `from`/`to`; пустой `key` отклоняется `ValidationError`;
    пустые `options` у `CheckboxFilter`/`TreeFilter` допустимы (проверено:
    `comparisonType: "NOT_EXISTS"`); `AnalyticsFilter` — union с
    дискриминатором `type`;
  - `ReportSettings`: валидные `XLSX`/`CSV`, по умолчанию
    `with_header=True`, `delimiter=","`; `date_time_format=None` не попадает
    в дамп (`exclude_none`), непустая строка попадает; невалидный
    `file_type`, `delimiter` длины != 1 или `\r`/`\n`, пустой
    `date_time_format` → `ValidationError`;
  - `ReportRequest(filters=[...], settings=...)` сериализуется
    `model_dump(mode="json", by_alias=True, exclude_none=True)` в
    `{"filters": [...], "settings": {"fileType": ...}}`;
    `ReportRequest(settings=...)` с пустыми фильтрами даёт `filters: []`;
    `DailyReportRequest(date=date(2026, 12, 19), settings=...)` даёт
    `{"date": "2026-12-19", "settings": {...}}`;
  - `ReportHandle(request_id="req-1")`;
  - `ReportTask` из payload события (fixture: `creationTime` — epoch-мс int
    `1797686588387`, `settings` с `fileType`, `status` `COMPLETED`,
    `writeCount`/`totalCount`, `fileName`, `isAdminReport`, `launchCount`,
    лишнее поле `extraField`) даёт UTC `creation_time`, сохраняет лишнее поле
    в `model_extra`; из карточки задачи с `creationTime` ISO
    `"2026-12-19T13:22:47.944Z"` и `fileUrl` даёт тот же `datetime` и
    `file_url`; поля по умолчанию (`write_count=0`, `total_count=0`,
    `is_admin_report=False`, `launch_count=1`, `file_url=None`); `bool` в
    `creationTime`/`accountId` → `ValidationError`; `ReportTaskList` из
    `{"tasks": [...]}`; `repr`/`str` `ReportTask` содержат `task_id`,
    `status`, `report_type`, `project_short_name`, `write_count`,
    `total_count` и не содержат `file_url`, `file_name`, `model_extra`
    (`extraField`);
  2) реализация в `models/reporter.py`: `ApiModel`-наследники с
    `Field(alias="from")` для `from_`, `@field_serializer` даты в
    `YYYY-MM-DDTHH:MM:SS.mmmZ`, общий helper разбора даты «ISO или epoch-мс
    → UTC», валидаторы `ReportSettings` и `__repr__`/`__str__` `ReportTask`;
    реэкспорт созданных моделей и констант в `models/__init__.py`.
- Проверка: `uv run pytest tests/unit/test_reporter_models.py -q`
- Готово, когда: тесты моделей зелёные; mypy strict на новом модуле.
- Коммит: `feat(reports): add report request and task models`

### T4. Модели данных, меток и экспериментов Reporter

- Файлы: `src/jaicp_api_client/models/reporter.py`,
  `src/jaicp_api_client/models/__init__.py`,
  `tests/unit/test_reporter_data_models.py` (новый)
- Шаги: 1) падающие тесты:
  - справочники: `FilterInfo`/`FilterSettings`/`FilterOption`/
    `ComparisonOption`/`IntervalFilterOptions` разбирают fixture с
    `staticOptions`, `comparisonOptions`, `defaultValue`, `frequency:int`,
    `childValues:null`, лишними полями (`model_extra`);
  - `ClientInfo(id=..., first_name=..., last_name=..., username=...)`:
    `repr`/`str` не содержат id/имени/фамилии/логина;
  - `SessionInfo`: fixture с ISO `startTime`, вложенным `client`, `labels`,
    `sessionData` с вложенным значением и числом (тип `dict[str, Any]`),
    `responseData`, `customFields`, `firstQuestion`, `lastQuestion`,
    `sessionResult` и неизвестным полем; `repr`/`str` содержат
    `SessionInfo(session_id=***, project_short_name=..., channel_type=...,
    question_count=...)` и не содержат id, текстов, `session_data`,
    `response_data`, `custom_fields`, лишнего поля;
  - `ExtendedMessage`: fixture с ISO `timestamp`/`sessionStartTime`,
    `question`, `textAnswer`, `data`, `labels`, `sessionLabels`, `cleaned`,
    `processingTime`, `nlpInfo`, лишним полем; `repr`/`str` ==
    `ExtendedMessage(<скрыто>)` и не содержат текста/данных/лишнего поля;
  - `ClientExtendedInfo`: fixture с `joinDate`/`lastVisitDate` ISO,
    `blockDate: null`, `accountId:int`, `isBlocked:bool`; `repr`/`str` —
    `ClientExtendedInfo(id=***)` без имён/id;
  - `SessionsPage`/`MessagesPage`/`ClientsPage` разбирают
    `{paging, sessions|messages|clients, filterSetId}` (paging — `Pagination`);
    `StatsSeries` разбирает `{stats: [{ts:int, value:float}], totalCount,
    filterSetId}`; `ProjectUniqueClients`; `AutomationReport`;
  - метки и эксперименты: `SessionLabel`, `MessageLabelGroup`,
    `MessageLabel`, `SessionLabelCreate`, `MessageLabelCreate` (дамп
    `{"name","priority","group":{"id",...}}`), `MessageLabelUpdate`
    (`groupId`), `ScenarioExperimentBranch`, `ScenarioExperimentCreate`
    (дамп `{"key","description","branches":[...]}`),
    `ScenarioExperiment` (status `RUNNING`, branches),
    `ExperimentJoinedSessions`;
  2) реализация всех перечисленных моделей в `models/reporter.py` с
    `Field(default_factory=list)` для списков, валидатором дат T3 и
    безопасными `__repr__`/`__str__`; реэкспорт в `models/__init__.py`.
- Проверка: `uv run pytest tests/unit/test_reporter_data_models.py -q`
- Готово, когда: модели разбирают проверенные формы, `repr`/`str` не
  раскрывают тексты и данные.
- Коммит: `feat(reports): add reporter data and label models`

### T5. Разбор CSV и XLSX отчётов

- Файлы: `src/jaicp_api_client/report_parsing.py` (новый),
  `tests/unit/test_report_parsing.py` (новый)
- Шаги: 1) падающие тесты (хелпер `_xlsx_bytes(sheets, shared_strings=None)`
  в тестовом файле собирает zip через `zipfile.ZipFile(io.BytesIO(), "w")`):
  - `ReportTable` — frozen dataclass `slots=True` с `headers: tuple[str, ...]`
    и `rows: tuple[tuple[str, ...], ...]`; `repr`/`str` показывают только
    число колонок и строк и не содержат заголовков/значений;
  - `parse_report` CSV: `b"a;b\r\n1;2\r\n"` с `file_type="CSV"`,
    `delimiter=";"` → `("a","b")`, `(("1","2"),)`; значение по умолчанию `,`;
    BOM `utf-8-sig`; пустые строки пропускаются; `with_header=False` →
    `headers=()`, все строки в `rows`; пустой файл → `ReportTable((), ())`;
    кавычки/разделитель/перенос в значении через `csv.reader`; невалидный
    `utf-8` → `ReportParseError` без фрагментов; `file_type` в нижнем
    регистре и `None` (не `PK`) → CSV;
  - `parse_report` XLSX: `inlineStr` (`<is><t>...</t></is>`, несколько `<t>`
    склеиваются), `n`/без `t` (`<v>`), `s` (индексы `xl/sharedStrings.xml`),
    `str`, `b` → `"TRUE"`/`"FALSE"`; разреженные ячейки по `r="A1"`,
    `r="C1"` → пропущенная `""`; `AA1` (двухбуквенный столбец); выбор
    первого листа по `xl/workbook.xml` + `xl/_rels/workbook.xml.rels` (лист
    `sheet2` раньше `sheet1`), fallback — первый `sheet*.xml` по номеру;
    `with_header=True` и `False`; пустой лист; `file_type=None` с
    ZIP-сигнатурой `PK` → XLSX; битый zip, отсутствие листа, битый XML →
    `ReportParseError` без содержимого; неизвестный `file_type` →
    `ReportParseError`; смесь `inlineStr` и числовых ячеек, как в реальном
    отчёте, даёт строки одинаковой длины;
  2) реализация на stdlib: `csv`/`io`/`utf-8-sig`; `zipfile`/`xml.etree.
    ElementTree` с namespace-независимым поиском (`tag.rsplit("}", 1)[-1]`),
    выбором листа по workbook/rels, разбором ссылки ячейки в индекс
    столбца, сборкой строк с дополнением `""`; `ReportParseError` без
    содержимого.
- Проверка: `uv run pytest tests/unit/test_report_parsing.py -q`
- Готово, когда: все тесты парсера зелёные, новых зависимостей нет.
- Коммит: `feat(reports): parse csv and xlsx report files`

### T6. Скачивание файла отчёта веб-сессией

- Файлы: `src/jaicp_api_client/web/reports.py` (новый),
  `tests/unit/test_web_reports.py` (новый)
- Шаги: 1) падающие тесты (MockTransport, веб-транспорт с
  `default_headers={"Product": "botadmin"}`, `AccountResolver` с явным
  `account_id=1001`):
  - `download(ReportTask(account_id=1001, task_id="task-1", settings=...))`
    без `file_url` делает GET на
    `/api/reporter/accounts/1001/reports/tasks/task-1/download` с
    `Accept: */*` и `Product: botadmin`, возвращает `ReportFile` с
    `content`, `content_type` из ответа, `filename` из
    `Content-Disposition: attachment; filename*=UTF-8''messages_2026-12-19.csv`
    (`messages_2026-12-19.csv`), `file_type`/`with_header`/`delimiter` из
    `task.settings`; `repr`/`str` не содержат содержимого и имени файла;
  - `task.file_url` используется вместо сборки; явные `file_type`,
    `with_header`, `delimiter` перекрывают настройки задачи; строка URL
    валидируется, по умолчанию даёт `file_type=None`, `with_header=True`,
    `delimiter=","`; `await file.parse()` для CSV работает; при
    `file_type=None` содержимое с ZIP-сигнатурой `PK` (минимальный валидный
    zip с `xl/worksheets/sheet1.xml` и одной `inlineStr`-ячейкой) разбирается
    как XLSX;
  - расхождение `accountId` пути с `AccountResolver` (задача 2002 при
    аккаунте 1001) и невалидный URL → `ConfigurationError` до HTTP
    (запросов нет); `accountId` в `file_url` тоже проверяется;
  - `Content-Disposition`: `filename="plain.csv"`, `filename*=UTF-8''...`,
    оба сразу (`filename*` приоритет), `../evil.csv`,
    `%2E%2E%2Fevil.csv`, `..%5Cevil.csv` → только basename `evil.csv`,
    пустой/некорректный/отсутствующий заголовок → `filename=None`;
  - не-2xx (включая `302` без `Location`/с `Location`) → `ApiError` (транспорт
    не следует редиректам);
  - `ReportFile.parse(file_type=..., delimiter=..., with_header=...)`
    перекрывает свойства и делегирует `parse_report`;
  2) реализация `ReportFile` (dataclass `slots=True`, безопасные
    `__repr__`/`__str__`) и `ReportFilesService(transport, account)`:
    валидация пути/сборка, проверка аккаунта, GET с `Accept: */*`, разбор
    `Content-Disposition` с `unquote`, заменой `\` на `/` и `rsplit("/")`,
    отбрасыванием пустого/`.`/`..`; `file_type` и настройки; `parse`.
- Проверка: `uv run pytest tests/unit/test_web_reports.py -q`
- Готово, когда: тесты скачивания и безопасности имени зелёные.
- Коммит: `feat(reports): add report file download`

### T7. `ReporterService`: фильтры, справочники, выборки, статистика и автоматизация

- Файлы: `src/jaicp_api_client/services/reporter.py` (новый),
  `tests/unit/test_reporter_service.py` (новый)
- Шаги: 1) падающие тесты (MockTransport, helper с записью `httpx.Request`):
  - `list_filters("SESSIONS")` → `GET /api/v1/reporter/filters`,
    `analyticsSection=SESSIONS`, разбор `list[FilterInfo]`; пустая строка →
    `ConfigurationError`;
  - `filter_options("CHANNEL_NAME", "SESSIONS", filters=[...], page=0, size=5)`
    → `POST /api/v1/reporter/filter-options`, query `filterKey`,
    `analyticsSection`, `page`, `size`, тело `{"filters": [...]}`; разбор
    `list[FilterOption]`; `page=-1`/`size=0`/`True` → `ConfigurationError`;
  - `interval_filter_options("MESSAGE_COUNT", "SESSIONS", filters=[...])` →
    `POST /api/v1/reporter/interval-filter-options`, query `filterKey`,
    `analyticsSection`, тело `{"filters": [...]}`; разбор
    `IntervalFilterOptions`;
  - `sessions(filters, project_short_name="demo", page=1, size=10,
    need_labels=True, need_session_data=False)` → `POST
    /api/v1/reporter/sessions/filter`, query `projectShortName=demo`,
    `page=1`, `size=10`, `needToReturnSessionLabels=true`,
    `needToReturnSessionData=false`, тело `{"filters": [...]}`; разбор
    `SessionsPage`; пустой `project_short_name` (включая `"   "`) →
    `ConfigurationError`; `page`/`size`/`bool` проверяются;
  - `messages(...)` → `POST /api/v1/reporter/messages/filter`, query
    `projectShortName` (опционально), `page`, `size`, тело `{"filters": []}`
    при пустых фильтрах; разбор `MessagesPage`;
  - `clients(...)` → `POST /api/v1/reporter/clients/filter`; разбор
    `ClientsPage`;
  - валидация фильтров до запроса: `RadioFilter(key="AUTOMATION_STATUS",
    option="NOT_IMPORTANT")` и `RadioFilter(key="TRANSFER_TO_OPERATOR",
    option="BAD")` → `ConfigurationError` и ни одного HTTP-запроса;
    валидные `YES`/`WITHOUT_TRANSFER` уходят; даты фильтров сериализуются
    `...SSSZ`;
  - `session_stats(filters, project_short_name="demo", interval_type="DAY",
    step=2, timezone=180)` → `POST
    /api/v1/reporter/stats/sessions/with-advanced-filters`, query
    `projectShortName=demo`, `intervalType=DAY`, `step=2`,
    `timezone=180`, тело `{"filters": [...]}`; разбор `StatsSeries`;
    `message_stats` — путь `.../messages/with-advanced-filters`; невалидный
    `interval_type`, `step=0`/`True`, `timezone=True` → `ConfigurationError`;
  - `unique_clients(project_short_name="demo")` → `GET
    /api/v1/reporter/stats/unique-clients`, query `projectShortName`,
    разбор `list[ProjectUniqueClients]`;
  - `switched_sessions(date(2026,12,18), date(2026,12,19), "SWITCH",
    text_for_transfer="agent", project_short_name="demo", bot_ids=["b1","b2"],
    timezone=180)` → `GET /api/v1/reporter/stats/switched-sessions`, query
    `dateFrom=2026-12-18`, `dateTo=2026-12-19`,
    `transferToOperatorMethod=SWITCH`, `textForTransfer=agent`,
    `projectShortName=demo`, `botIds` повторяется `["b1","b2"]`,
    `timezone=180`; метод `"BAD"` и `date_from > date_to` →
    `ConfigurationError`;
  - `automation_report(period_from, period_to, project_short_name="demo",
    filters=[TextFilter(key="COMMENT_TEXT", values=["x"],
    is_case_sensitive=False)])`: два `POST`
    stats sessions; в обоих query `projectShortName=demo` и теле есть
    `TextFilter COMMENT_TEXT`, первый с `MESSAGE_TIME` и
    `TRANSFER_TO_OPERATOR=ANY`, второй — с `WITHOUT_TRANSFER`; ответы
    `totalCount` 10.0 и 8.0 → `AutomationReport(total_sessions=10,
    without_transfer_sessions=8, transferred_sessions=2, share=0.8)`;
    `total=0` → счётчики 0 и `share=None`; `without=12, total=10` →
    `transferred=0`, `share=1.0`; `totalCount=1.5`, `-1.0`, `nan`/`inf` →
    `ReportPlatformError`; фильтр с ключом `MESSAGE_TIME` или
    `TRANSFER_TO_OPERATOR` в `filters`, а также повтор ключа среди
    переданных фильтров → `ConfigurationError` без запросов; naive
    `period_from` трактуется как UTC и сериализуется `...SSSZ`;
    `period_from > period_to` → `ConfigurationError`;
  2) реализация `ReporterService(transport, *, sleep=asyncio.sleep,
    monotonic=time.monotonic)` с хелперами валидации строк/страниц/фильтров
    (`_serialize_filters` с проверкой `RadioFilter` по известным опциям и
    `model_dump(mode="json", by_alias=True, exclude_none=True)`), методами
    `list_filters`, `filter_options`, `interval_filter_options`, `sessions`,
    `messages`, `clients`, `session_stats`, `message_stats`,
    `unique_clients`, `switched_sessions`, `automation_report`; для
    `automation_report` проверка конечности/неотрицательности/целочисленности
    `StatsSeries.total_count` с `ReportPlatformError`, `max(total - without,
    0)` и `min(without, total) / total`; список `bot_ids` передавать как есть
    (httpx повторяет параметр) после валидации непустых строк.
- Проверка: `uv run pytest tests/unit/test_reporter_service.py -q`
- Готово, когда: тесты справочников, выборок, статистики и
  `automation_report` зелёные.
- Коммит: `feat(reports): add reporter queries and automation report`

### T8. `ReporterService`: генерация отчётов и задачи

- Файлы: `src/jaicp_api_client/services/reporter.py`,
  `tests/unit/test_reporter_reports.py` (новый)
- Шаги: 1) падающие тесты:
  - `create_sessions_report(ReportRequest(...), project_short_name="demo")`
    → `POST /api/v1/async/reporter/reports/sessions`, query
    `projectShortName=demo`, тело `{"filters": [...], "settings": {...}}`,
    ответ `200` с заголовком `Z-Request-id: req-1` → `ReportHandle("req-1")`;
    `create_messages_report` и `create_clients_report` — пути
    `.../messages`, `.../clients`; без проекта query `projectShortName`
    отсутствует; пустой `project_short_name` → `ConfigurationError`;
    `create_daily_report(DailyReportRequest(date=..., settings=...))` → `POST
    /api/v1/async/reporter/reports/daily`, тело `{"date": "2026-12-19",
    "settings": {...}}`, без query;
  - отсутствующий/пустой `Z-Request-id` → `ResponseDecodeError` с
    `method="POST"` и `url` равным пути, без значений;
  - `list_tasks()` → `GET /api/v1/reporter/reports`, разбор
    `ReportTaskList`; `get_task("task-1")` → `GET .../tasks/task-1`; id с
    `/` → `ConfigurationError` без запроса; `delete_task("task-1")` →
    `DELETE .../tasks/task-1`; `delete_completed_tasks()` → `DELETE
    /api/v1/reporter/reports`;
  - `wait_for_report("req-1", timeout=..., poll_interval=...)` с
    инжектируемыми fake `sleep`/`monotonic`:
    - первый ответ пустой `{"response": []}`, второй — событие с чужим
      `requestId` и событие `req-1` `COMPLETED` с payload T3 (epoch-мс) →
      возвращает `ReportTask`, сразу после нужного события; проверяется
      `timeout >= 1` в query `/api/v1/async/events` и `requestId=req-1`;
    - `CREATED`/`STARTED` продолжают опрос до `COMPLETED`;
    - статусы `FAILED`, `STOPPED`, `DELETED` → `ReportGenerationError` с
      `request_id`, `task_id`, `status`;
    - `isOk=false` или непустой `error` (dict/строка) →
      `ReportPlatformError` с `error_code`/`error_message`; `str`/`repr`
      не содержат текста `error_message`;
    - `payload=None` или список → `ReportPlatformError`; `payload={}` или
      несоответствующий модели → `ModelDecodeError`;
    - неизвестный статус → `ReportPlatformError`; истёк `timeout` →
      `ReportTimeoutError` с `request_id`, `timeout`;
    - `timeout=0`/`-1`/`True`/`nan`/`inf` и `poll_interval` аналогично →
      `ConfigurationError`; пустой `request_id` → `ConfigurationError`;
  2) реализация в `services/reporter.py`: `_create_report(path, request,
    project_short_name)` с `Z-Request-id`, `wait_for_report` по образцу
    `DeployService.wait_for_deploy` (расчёт long poll, дедлайн,
    `_classify_event`, извлечение ошибок, `parse_into(ReportTask,
    event.payload)`).
- Проверка: `uv run pytest tests/unit/test_reporter_reports.py -q`
- Готово, когда: тесты создания/ожидания/задач зелёные.
- Коммит: `feat(reports): add report generation and polling`

### T9. `ReporterService`: метки и эксперименты

- Файлы: `src/jaicp_api_client/services/reporter.py`,
  `tests/unit/test_reporter_labels_experiments.py` (новый)
- Шаги: 1) падающие тесты:
  - сессионные метки: `list_session_labels()` → `GET
    /api/v1/reporter/logs/labels/sessions`, `list[SessionLabel]`;
    `create_session_label(SessionLabelCreate(name="ok", priority=1))` →
    `POST` с телом `{"name": "ok", "priority": 1}`, ответ
    `SessionLabel`; `update_session_label(5, SessionLabelCreate(...))` →
    `PUT .../sessions/5` с телом, `200 {}` → `None`;
    `delete_session_label(5)` → `DELETE .../sessions/5` → `None`;
    пустое имя, id `0`/`-1`/`True` → `ConfigurationError` без запросов;
  - метки сообщений: `list_message_labels()` → `GET
    /api/v1/reporter/message/labels`; `get_message_label(5)` → `GET
    .../message/labels/5`; `create_message_label(MessageLabelCreate(name=...,
    priority=..., group=MessageLabelGroup(id=7, name="g", priority=1)))` →
    `POST` с телом, где `group` — объект, ответ `MessageLabel`;
    `update_message_label(5, MessageLabelUpdate(name=..., group_id=7,
    priority=2))` → `PUT .../message/labels/5` с телом
    `{"name":..., "groupId": 7, "priority": 2}` → `None`;
    `delete_message_label(5)` → `DELETE .../message/labels/5`; id validation;
  - эксперименты: `list_experiments("demo")` → `GET
    /api/v1/reporter/scenario-exeperiments`, query `projectShortName=demo`,
    разбор `list[ScenarioExperiment]`; `create_experiment("demo",
    ScenarioExperimentCreate(key="k", description="d",
    branches=[ScenarioExperimentBranch(key="A"),
    ScenarioExperimentBranch(key="B")]))` → `POST` с query
    `projectShortName=demo` и телом `{"key":"k","description":"d",
    "branches":[{"key":"A"},{"key":"B"}]}`, ответ `ScenarioExperiment`;
    `stop_experiment("demo", "k")` → `POST .../stop` с query
    `projectShortName=demo` и `experimentKey=k`, без тела → `None`;
    `delete_experiment("demo", "k")` → `DELETE .../scenario-exeperiments` с
    query `projectShortName=demo` и `experimentKey=k` → `None`;
    `count_experiment_sessions("demo")` → `GET .../count-sessions`, query
    `projectShortName=demo`, разбор `list[ExperimentJoinedSessions]`;
    пустые/невалидные `project_short_name`, `experiment_key`, `key`,
    небезопасные сегменты → `ConfigurationError` до запроса;
  2) реализация методов в `services/reporter.py` с `validate_positive_id`
    и `validate_path_segment`; для меток сессии не реализовывать `GET` по id;
    для групп меток — не реализовывать.
- Проверка: `uv run pytest tests/unit/test_reporter_labels_experiments.py -q`
- Готово, когда: тесты меток и экспериментов зелёные.
- Коммит: `feat(reports): add reporter labels and experiments`
