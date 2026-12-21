# ReporterService

### ReporterService

Доступ к Reporter API v2 через публичный контур (Bearer).

Методы:

- `async list_filters(analytics_section: str) -> list[FilterInfo]` — Получить доступные фильтры раздела аналитики.
- `async filter_options(filter_key: str, analytics_section: str, *, filters: Sequence[AnalyticsFilter] = (), page: int | None = None, size: int | None = None) -> list[FilterOption]` — Получить варианты значений фильтра.
- `async interval_filter_options(filter_key: str, analytics_section: str, *, filters: Sequence[AnalyticsFilter] = ()) -> IntervalFilterOptions` — Получить границы интервала числового фильтра.
- `async sessions(filters: Sequence[AnalyticsFilter] = (), *, project_short_name: str | None = None, page: int = 0, size: int = 20, need_labels: bool = False, need_session_data: bool = False) -> SessionsPage` — Получить сессии по фильтрам.
- `async messages(filters: Sequence[AnalyticsFilter] = (), *, project_short_name: str | None = None, page: int = 0, size: int = 20) -> MessagesPage` — Получить сообщения по фильтрам.
- `async clients(filters: Sequence[AnalyticsFilter] = (), *, project_short_name: str | None = None, page: int = 0, size: int = 20) -> ClientsPage` — Получить клиентов по фильтрам.
- `async session_stats(filters: Sequence[AnalyticsFilter] = (), *, project_short_name: str | None = None, interval_type: str | None = None, step: int | None = None, timezone: int | None = None) -> StatsSeries` — Получить статистику по числу сессий.
- `async message_stats(filters: Sequence[AnalyticsFilter] = (), *, project_short_name: str | None = None, interval_type: str | None = None, step: int | None = None, timezone: int | None = None) -> StatsSeries` — Получить статистику по числу сообщений.
- `async unique_clients(*, project_short_name: str | None = None) -> list[ProjectUniqueClients]` — Получить число уникальных клиентов по проектам.
- `async switched_sessions(date_from: date, date_to: date, transfer_to_operator_method: str, *, text_for_transfer: str | None = None, project_short_name: str | None = None, bot_ids: Sequence[str] | None = None, timezone: int | None = None) -> StatsSeries` — Получить статистику переводов на оператора по дням.
- `async automation_report(period_from: datetime, period_to: datetime, *, project_short_name: str | None = None, filters: Sequence[AnalyticsFilter] = ()) -> AutomationReport` — Рассчитать долю сессий без перевода на оператора за период.
- `async create_sessions_report(request: ReportRequest, *, project_short_name: str | None = None) -> ReportHandle` — Запустить асинхронный отчёт по сессиям.
- `async create_messages_report(request: ReportRequest, *, project_short_name: str | None = None) -> ReportHandle` — Запустить асинхронный отчёт по сообщениям.
- `async create_clients_report(request: ReportRequest, *, project_short_name: str | None = None) -> ReportHandle` — Запустить асинхронный отчёт по клиентам.
- `async create_daily_report(request: DailyReportRequest) -> ReportHandle` — Запустить асинхронный дневной отчёт.
- `async wait_for_report(request_id: str, *, timeout: float = 300.0, poll_interval: float = 1.0) -> ReportTask` — Дождаться завершения формирования отчёта через Async API.
- `async list_tasks() -> list[ReportTask]` — Получить неудалённые задачи отчётов аккаунта.
- `async get_task(task_id: str) -> ReportTask` — Получить задачу отчёта по идентификатору.
- `async delete_task(task_id: str) -> None` — Удалить задачу отчёта.
- `async delete_completed_tasks() -> None` — Удалить все завершённые задачи отчётов аккаунта.
- `async list_session_labels() -> list[SessionLabel]` — Получить метки сессий аккаунта.
- `async create_session_label(payload: SessionLabelCreate) -> SessionLabel` — Создать метку сессии.
- `async update_session_label(label_id: int, payload: SessionLabelCreate) -> None` — Изменить метку сессии.
- `async delete_session_label(label_id: int) -> None` — Удалить метку сессии.
- `async list_message_labels() -> list[MessageLabel]` — Получить метки сообщений аккаунта.
- `async get_message_label(label_id: int) -> MessageLabel` — Получить метку сообщения по идентификатору.
- `async create_message_label(payload: MessageLabelCreate) -> MessageLabel` — Создать метку сообщения.
- `async update_message_label(label_id: int, payload: MessageLabelUpdate) -> None` — Изменить метку сообщения.
- `async delete_message_label(label_id: int) -> None` — Удалить метку сообщения.
- `async list_experiments(project_short_name: str) -> list[ScenarioExperiment]` — Получить эксперименты проекта.
- `async create_experiment(project_short_name: str, payload: ScenarioExperimentCreate) -> ScenarioExperiment` — Создать эксперимент в проекте.
- `async stop_experiment(project_short_name: str, experiment_key: str) -> None` — Остановить эксперимент.
- `async delete_experiment(project_short_name: str, experiment_key: str) -> None` — Удалить эксперимент.
- `async count_experiment_sessions(project_short_name: str) -> list[ExperimentJoinedSessions]` — Получить количество сессий, вошедших в эксперименты проекта.
