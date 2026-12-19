# R7. Отчёты и аналитика — план (часть 2)

- Статус: done
- Дата: 2026-12-19
- Ревизия: 3 (часть 2 плана; продолжение
  `docs/plans/2026-12-19-r7-reports-analytics-plan.md`: привязка, экспорты,
  E2E, документация и финальная проверка)
- Ревьювер: ревьювер планов (субагент)
- Ревью кода: approved (2026-12-19, отдельный субагент)
- Вердикт: approved (2026-12-19, ревизия 3)
- Ветка: `feat/r7-reports-analytics` (правки на месте, в корне репозитория)
- Базовая ветка: `main`
- Дизайн: `docs/plans/2026-12-19-r7-reports-analytics-design.md`
- Команда тестов: `uv run pytest -m "not e2e" -q`

## Цель

Завершить R7 после части 1 (T1–T9): подключить `ReporterService` к
`PublicClient`, `ReportFilesService` к `WebClient`, оформить публичные
экспорты, добавить E2E на облаке, базу знаний и документацию, пройти полный
набор проверок и независимое ревью кода.

## Задачи

### T10. Привязка `PublicClient.reporter` и экспорт сервиса

- Файлы: `src/jaicp_api_client/client.py`,
  `src/jaicp_api_client/services/__init__.py`,
  `tests/unit/test_client.py`
- Шаги: 1) падающие тесты:
  - `PublicClient(config=..., auth=BearerAuth(...))` и
    `PublicClient.from_transport(transport)` имеют атрибут `reporter` —
    экземпляр `ReporterService`;
  - поведенческий тест: вызов `await public.reporter.list_filters("SESSIONS")`
    уходит через транспорт, переданный в клиент (MockTransport);
    `from_transport` не пытается закрыть чужой транспорт;
  - `jaicp_api_client.services` экспортирует `ReporterService` в `__all__`
    вместе с прежними сервисами;
  - `tests/unit/test_client.py` проверяет, что прежние сервисы
    (`projects`, `channels`, `async_events`, `deploy`) остались привязаны;
  2) реализация: в `PublicClient` аннотация `reporter: ReporterService` и
    привязка `self.reporter = ReporterService(self._transport)` в
    `_bind_services`; реэкспорт в `services/__init__.py`.
- Проверка: `uv run pytest tests/unit/test_client.py -q`
- Готово, когда: привязка публичного фасада зелёная, счётчики экспортов не
  сломаны.
- Коммит: `feat(reports): bind public reporter service`

### T11. Привязка `WebClient.report_files` и экспорт веб-контура

- Файлы: `src/jaicp_api_client/web/client.py`,
  `src/jaicp_api_client/web/__init__.py`,
  `tests/unit/test_web_client.py`
- Шаги: 1) падающие тесты:
  - `WebClient` и `WebClient.from_transport` имеют атрибут `report_files` —
    экземпляр `ReportFilesService`;
  - поведенческий тест: `await web.report_files.download(task)` уходит через
    веб-транспорт клиента с `Product: botadmin` и проверяет `accountId` через
    `AccountResolver` клиента (задача другого аккаунта даёт
    `ConfigurationError` до HTTP; при явном `account_id` используется он);
  - `jaicp_api_client.web` экспортирует `ReportFile` и `ReportFilesService` в
    `__all__`; прежние экспорты веб-контура сохранены;
  2) реализация: в `WebClient` аннотация
    `report_files: ReportFilesService` и привязка
    `self.report_files = ReportFilesService(self._transport, self._account)`
    в `_bind_services`; реэкспорт в `web/__init__.py`.
- Проверка: `uv run pytest tests/unit/test_web_client.py -q`
- Готово, когда: веб-привязка зелёная; прежние тесты веб-клиента не
  сломаны.
- Коммит: `feat(reports): bind web report files service`

### T12. Корневые публичные экспорты R7

- Файлы: `src/jaicp_api_client/__init__.py`,
  `tests/unit/test_package.py`
- Шаги: 1) падающие тесты:
  - из корня `jaicp_api_client` импортируются и есть в `__all__`:
    `ReporterService`, `ReportFilesService`, `ReportFile`, `ReportTable`,
    `parse_report`, ошибки `ReportError`, `ReportGenerationError`,
    `ReportPlatformError`, `ReportTimeoutError`, `ReportParseError`;
    модели и константы Reporter API: `ReportRequest`, `ReportSettings`,
    `DailyReportRequest`, `ReportHandle`, `ReportTask`, `ReportTaskList`,
    `TextFilter`, `DateTimeRangeFilter`, `NumericRangeFilter`,
    `CheckboxFilter`, `RadioFilter`, `TreeFilter`,
    `CustomFieldsInResponseFilter`, `CompositeFilter`, `CompositeOption`,
    `AnalyticsFilter`, `FilterInfo`, `FilterSettings`, `FilterOption`,
    `ComparisonOption`, `IntervalFilterOptions`, `ClientInfo`,
    `SessionInfo`, `ExtendedMessage`, `ClientExtendedInfo`, `SessionsPage`,
    `MessagesPage`, `ClientsPage`, `TimestampToValue`, `StatsSeries`,
    `ProjectUniqueClients`, `AutomationReport`, `SessionLabel`,
    `MessageLabelGroup`, `MessageLabel`, `SessionLabelCreate`,
    `MessageLabelCreate`, `MessageLabelUpdate`,
    `ScenarioExperimentBranch`, `ScenarioExperimentCreate`,
    `ScenarioExperiment`, `ExperimentJoinedSessions`, константы
    `ANALYTICS_SECTIONS`, `REPORT_FILTER_KEYS`, `REPORT_FILE_TYPES`,
    `REPORT_TASK_STATUSES`, `INTERVAL_TYPES`,
    `TRANSFER_TO_OPERATOR_METHODS`, `TRANSFER_TO_OPERATOR_OPTIONS`,
    `AUTOMATION_STATUS_OPTIONS`;
  - `validate_report_file_url`/`build_report_file_url` импортируются из
    `jaicp_api_client.validation` (не корня);
  - прежние экспорты R0–R6 остаются в `__init__.__all__` (сравнить с
    ожидаемым списком до изменений, не удаляя существующие проверки);
  2) реализация: импорты и обновление `__all__` в `__init__.py`;
    `ReportFile` берётся из `jaicp_api_client.web.reports`, `ReportTable`/
    `parse_report` — из `report_parsing`, модели/константы — из
    `models.reporter`, ошибки — из `errors`, `ReporterService` — из
    `services.reporter`, `ReportFilesService` — из `web.reports`.
- Проверка: `uv run pytest tests/unit/test_package.py -q`
- Готово, когда: корневые экспорты и прежние контракты зелёные.
- Коммит: `feat(reports): export reporter public api`

### T13. E2E-сценарии R7

- Файлы: `tests/e2e/test_r7_e2e.py` (новый)
- Шаги: 1) хелперы по образцу `tests/e2e/test_r6_e2e.py`:
  `_require("JAICP_BASE_URL", "JAICP_TOKEN", "JAICP_EMAIL",
  "JAICP_PASSWORD")`, `_external_client`, `_web_client`, `_public_client`,
  `_project` (временный проект `e2e-r7-`, удаление в `finally`);
  2) сценарий непустых данных, фильтров и автоматизации:
  - на временном проекте записать `/src/main.sc` как в R6: `state Start`
    (q `$regex</start>`, a `start-ok`), `state Hello` (q `$regex<hello>`,
    a `hello-ok`), `content.push`, `widget = await web.test_widget.publish(
    short, skip_tests=True, force_deploy=True)`, затем
    `async with web.test_widget.open_chat(widget) as chat:`:
    `await chat.start()`, `receive -> "start-ok"`,
    `await chat.ask("hello") -> "hello-ok"`;
  - период: `now = datetime.now(UTC)`, `period_from = now - timedelta(hours=1)`,
    `period_to = now + timedelta(minutes=10)`,
    `period_filters = [DateTimeRangeFilter(key="MESSAGE_TIME",
    from_=period_from, to=period_to)]`;
  - опросом `public.reporter.sessions(period_filters,
    project_short_name=short)` до 90 с (шаг 2 с) ждём
    `page.paging.total_count >= 1`; проверяем, что сессия принадлежит
    проекту (все `session.project_short_name == short` в странице);
  - `filters = await public.reporter.list_filters("SESSIONS")`: ключи
    содержат `MESSAGE_TIME`, `TRANSFER_TO_OPERATOR`, `AUTOMATION_STATUS`;
  - `await public.reporter.filter_options("CHANNEL_NAME", "SESSIONS",
    filters=period_filters)` выполняется и возвращает список;
  - `interval = await public.reporter.interval_filter_options(
    "MESSAGE_COUNT", "SESSIONS", filters=period_filters)`: `interval.min_value
    <= interval.max_value`;
  - `sessions` с `RadioFilter(key="TRANSFER_TO_OPERATOR",
    option="WITHOUT_TRANSFER")` (плюс `period_filters`) —
    `total_count >= 1`; с `option="WITH_TRANSFER"` — `total_count == 0`;
    `messages(period_filters, project_short_name=short)` —
    `total_count >= 2`; `clients(project_short_name=short)` (без
    неподтверждённых фильтров) возвращает `ClientsPage`:
    `page.paging.page_num >= 0`, `page.paging.total_count >= 0`,
    `isinstance(page.clients, list)`;
  - `session_stats(period_filters, project_short_name=short)` —
    `total_count >= 1`; `switched_sessions(now.date(), now.date() +
    timedelta(days=1), "SWITCH", project_short_name=short)` выполняется;
  - `automation_report(period_from, period_to, project_short_name=short)`:
    `total_sessions >= 1`, `without_transfer_sessions >= 1`,
    `transferred_sessions == 0`, `share == 1.0`;
  - `public.reporter.sessions([RadioFilter(key="NOPE", option="YES")],
    project_short_name=short)` поднимает `ApiError` со `status_code == 400`;
  3) сценарий отчётов и ошибок (все созданные задачи проекта собираются и
  удаляются в `finally`: при успешном `wait_for_report` добавляем
  `task.task_id` в список; в `finally` удаляем каждый id с
  `suppress(JaicpError)`, а также всегда fallback-обходим `list_tasks()` и
  удаляем задачи с `project_short_name == short` — это покрывает и сбой в
  `wait_for_report`/до его возврата, когда `task_id` ещё не получен):
  - сообщения CSV: `h = await public.reporter.create_messages_report(
    ReportRequest(filters=period_filters, settings=ReportSettings(
    file_type="CSV", with_header=True, delimiter=";")),
    project_short_name=short)`, `task = await public.reporter.
    wait_for_report(h.request_id, timeout=120, poll_interval=0.5)`:
    `task.status == "COMPLETED"`, `task.total_count >= 1`;
    `detail = await public.reporter.get_task(task.task_id)`:
    `detail.file_url is not None`; `file = await web.report_files.
    download(task)`; `table = file.parse()`: `len(table.headers) == 12`,
    `all(table.headers)`, `len(table.rows) == task.total_count`, есть
    непустые ячейки;
  - сессии XLSX: `ReportSettings(file_type="XLSX", with_header=True)`,
    `create_sessions_report`, `wait_for_report`, скачивание и `parse()`:
    `len(table.headers) == 17`, `len(table.rows) == task.total_count >= 1`;
  - пустая выборка: отчёт сессий с `period_filters + [RadioFilter(
    key="TRANSFER_TO_OPERATOR", option="WITH_TRANSFER")]`:
    `task.total_count == 0`, скачанный `parse()` даёт 0 строк и 17
    заголовков;
  - `list_tasks()` содержит созданные `created_task_ids`; удалить самую
    свежую успешную задачу через `delete_task(detail_task.task_id)` →
    `get_task(detail_task.task_id).status == "DELETED"`;
  - ошибка генерации: `create_messages_report` с
    `ReportSettings(file_type="CSV", date_time_format="BROKEN")`;
    `pytest.raises(ReportGenerationError)` на `wait_for_report`: `status ==
    "FAILED"`, `task_id` сохраняется для cleanup;
  4) сценарий меток и экспериментов (уникальный суффикс
  `uuid.uuid4().hex[:8]`; созданные метки/эксперимент удаляются в `finally`
  с `suppress(JaicpError)` и только по своим id/ключу):
  - сессионная метка `e2e-r7-session-<suffix>`: `create_session_label(
    SessionLabelCreate(name=name, priority=999))`, `list_session_labels()`
    содержит id, `update_session_label(id, SessionLabelCreate(name=name +
    "-u", priority=998))`, `delete_session_label(id)`;
  - метки сообщений: `labels = await public.reporter.list_message_labels()`;
    если список непуст — `group = labels[0].group`, создать метку
    `name = f"e2e-r7-msg-{suffix}"` с `priority=999`, проверить
    `get_message_label`, `update_message_label(id, MessageLabelUpdate(
    name=f"{name}-u", group_id=group.id, priority=998))`,
    `delete_message_label(id)`; если список пуст — проверить, что он пуст, и
    не создавать метку;
  - эксперимент на временном проекте: ключ `e2e-r7-exp-<suffix>`,
    `create_experiment(short, ScenarioExperimentCreate(key=key,
    description="e2e", branches=[ScenarioExperimentBranch(key="A"),
    ScenarioExperimentBranch(key="B")]))`; `list_experiments(short)` содержит
    ключ; `count_experiment_sessions(short) == []`; `stop_experiment(short,
    key)`; `delete_experiment(short, key)`; после удаления
    `list_experiments(short)` не содержит ключ;
  5) отдельный тест проверяет отсутствие оставшихся проектов `e2e-r7-`
  (обход страниц `projects.list`); без переменных окружения тесты
  пропускаются; assert/сообщения не содержат токенов, сырых ответов и строк
  отчётов.
- Проверка: задать переменные окружения `JAICP_BASE_URL`, `JAICP_TOKEN`,
  `JAICP_EMAIL`, `JAICP_PASSWORD` (и при необходимости `JAICP_CA_BUNDLE`,
  `JAICP_WEB_BASE_URL`; значения не печатать) и выполнить
  `uv run pytest tests/e2e/test_r7_e2e.py -m e2e -q` на облаке.
- Готово, когда: E2E-тесты проходят на облаке, временные проекты, задачи,
  метки и эксперименты очищены; unit/линт/типы зелёные.
- Коммит: `test(reports): add r7 reports e2e`

### T14. База знаний: Reporter API

- Файлы: `docs/knowledge/reports.md` (новый),
  `docs/knowledge/README.md`
- Шаги: 1) создать `docs/knowledge/reports.md` с проверенными фактами из
  дизайна (санитизированно, без хостов/id/токенов/данных диалогов, с датой и
  статусами): пути `/api/v1/reporter/*` и `/api/v1/async/reporter/reports/*`,
  заголовок `Z-Request-id` и пустое тело создания отчёта, формат события и
  карточки задачи (`creationTime` epoch-мс/ISO, `fileUrl` только у
  `COMPLETED`), формат `fileUrl` и авторизация веб-сессией (Bearer даёт
  `401`), CSV/XLSX детали (разделитель, CRLF, UTF-8, `inlineStr`, числа,
  12/17 колонок), тела `CreateReportDto`/`CreateDailyReportDto`
  (`filters`/`settings`/`date: YYYY-MM-DD`), фильтры и их тела (8 типов),
  справочники и формы `FilterInfo.settings`/`FilterOption`
  (`frequency`, `childValues`, `comparisonOptions`, `defaultValue`),
  выборки, типы дат ISO `...SSSZ`, статистика и query-параметры
  `session_stats`/`message_stats` (`projectShortName`, `intervalType`,
  `step`, `timezone`), `switched_sessions` (`dateFrom`, `dateTo`,
  `transferToOperatorMethod`, `textForTransfer`, `timezone`, `botIds`),
  `TRANSFER_TO_OPERATOR`/`AUTOMATION_STATUS`, `automation_report`, метки
  (включая сломанные `GET` одной метки и группы), эксперименты (включая
  `projectShortName` в `DELETE`), индексация данных тестового виджета ~5 с,
  ограничения on-prem;
  2) добавить строку про `reports.md` в таблицу индекса
  `docs/knowledge/README.md`.
- Проверка: `uv run pre-commit run --all-files`
- Готово, когда: `reports.md` согласован с дизайном, ссылка в индексе есть,
  секретов и реальных данных нет.
- Коммит: `docs(knowledge): add reporter api knowledge`

### T15. База знаний: ссылки на Reporter API

- Файлы: `docs/knowledge/platform.md`,
  `docs/knowledge/public-api.md`
- Шаги: 1) в `docs/knowledge/platform.md` добавить ссылку на `reports.md` в
  разделе аналитики/отчётов (как у `deploy.md`/`test-widget.md`);
  2) в `docs/knowledge/public-api.md` уточнить пути Reporter API v2
  (`/api/v1/reporter/...`, `/api/v1/async/reporter/reports/...`), отметить
  проверенный статус фактов (облако, 2026-12-19), зафиксировать источник
  метрики автоматизации (`TRANSFER_TO_OPERATOR` через stats;
  `AUTOMATION_STATUS` — разметка сценария), убрать противоречащее «требует
  проверки» по Reporter API.
- Проверка: `uv run pre-commit run --all-files`
- Готово, когда: ссылки и факты в общей карте согласованы с `reports.md`.
- Коммит: `docs(knowledge): link reporter api from platform map`

### T16. README, CHANGELOG и roadmap

- Файлы: `README.md`, `CHANGELOG.md`, `docs/plans/roadmap.md`
- Шаги: 1) в `README.md` добавить раздел «Отчёты и аналитика» с примером:
  создание фильтруемого отчёта `PublicClient.reporter.
  create_sessions_report`, ожидание `wait_for_report`, скачивание
  `WebClient.report_files.download` и `parse()`; пример `automation_report`;
  отдельно предупредить, что файл/строки отчёта содержат персональные данные
  и их нельзя логировать; примеры с заглушками, без печати строк/текста; упомянуть ограничение: скачивание
  только веб-сессией, иначе `401`;
  2) в `CHANGELOG.md` `[Unreleased]` добавить раздел(ы) с новыми
  возможностями R7, ошибками и изменениями документации; версия `0.0.1`;
  3) в `docs/plans/roadmap.md` отметить R7 «готов» (таблица и раздел),
  обновить дату, закрыть открытый вопрос № 1: Reporter API stats даёт
  `TRANSFER_TO_OPERATOR` (метрика автоматизации — доля без перевода) и
  `AUTOMATION_STATUS` (разметка сценария); обновить риски при необходимости.
- Проверка: `uv run pre-commit run --all-files` и
  `uv run ruff format --check .`
- Готово, когда: документация отражает API R7, нет секретов и устаревших
  утверждений; roadmap закрыт.
- Коммит: `docs(reports): document reports and analytics`

### T17. Финальная проверка и закрытие этапа

- Файлы: `docs/plans/2026-12-19-r7-reports-analytics-plan.md`,
  `docs/plans/2026-12-19-r7-reports-analytics-plan-2.md`
- Шаги: 1) `uv run ruff format --check .`, `uv run ruff check .`,
  `uv run mypy`, `uv run pytest -m "not e2e" -q`,
  `uv run pre-commit run --all-files`;
  2) полный E2E на облаке: задать переменные окружения `JAICP_BASE_URL`,
  `JAICP_TOKEN`, `JAICP_EMAIL`, `JAICP_PASSWORD` (и при необходимости
  `JAICP_CA_BUNDLE`, `JAICP_WEB_BASE_URL`; значения не печатать) и выполнить
  `uv run pytest tests/e2e -m e2e -q`;
  3) запросить независимое ревью кода новым субагентом
  (`git diff main..HEAD`, дизайн и план, проверки); исправить
  Critical/Important и повторить ревью до `APPROVE`;
  4) после аппрува перевести статус обоих планов в `done`, обновить
  «Ревью кода: approved (отдельный субагент)» и «Вердикт: approved»;
  закоммитить `docs(plans): mark r7 reports done`.
- Проверка: все команды выше зелёные, вывод приложен в ответе.
- Готово, когда: все проверки зелёные, ревью кода `APPROVE`, оба плана
  `done`, рабочее дерево чистое.
- Коммит: `docs(plans): mark r7 reports done` (после аппрува).
