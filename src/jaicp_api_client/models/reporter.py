"""Модели Reporter API v2: фильтры, запросы, задачи, справочники и метки."""

from __future__ import annotations

import math
from datetime import UTC, date, datetime
from typing import Annotated, Any, Literal

from pydantic import BeforeValidator, Field, field_serializer, field_validator

from jaicp_api_client.models.base import ApiModel
from jaicp_api_client.models.pagination import Pagination

ANALYTICS_SECTIONS: tuple[str, ...] = (
    "CLIENTS",
    "SESSIONS",
    "CLIENTS_DIALOGS",
    "REPORTS_ACTIVITY",
    "REPORTS_EFFICIENCY",
    "REPORTS_SESSION_TOPIC",
    "REPORTS_SESSION_RESULT",
    "REPORTS_SCENARIO_ACTION",
)

REPORT_FILTER_KEYS: tuple[str, ...] = (
    "SESSION_ID",
    "SESSION_START_TIME",
    "SESSION_END_TIME",
    "SESSION_LABELS",
    "SESSION_RESULT",
    "INITIATOR",
    "CALL_TASK_ID",
    "CHANNEL_TYPE",
    "BOT_ID",
    "CLIENT_ID_OR_NAME",
    "CLIENT_JOIN_TIME",
    "CLIENT_LAST_ACTIVITY_TIME",
    "MESSAGE_TYPE",
    "MESSAGE_TIME",
    "MESSAGE_TEXT",
    "ANSWER_TEXT",
    "MESSAGE_OR_ANSWER_TEXT",
    "MESSAGE_COUNT",
    "LOG_LABELS",
    "COMMENT_TEXT",
    "NLP_CLASS",
    "NLP_STATE",
    "INTENT",
    "TRANSFER_TO_OPERATOR",
    "WITHOUT_EMPTY_SESSIONS",
    "WITHOUT_EMPTY_MESSAGES",
    "CUSTOM_FIELDS_IN_RESPONSE",
    "EXCEPTION_EXISTENCE",
    "SESSION_DATA",
    "STATE_ROUTES",
    "TEXT_CAMPAIGN_ID",
    "TEXT_CAMPAIGN_RESULT",
    "SESSION_TOPIC",
    "SCENARIO_ACTION",
    "PERIOD",
    "CHANNEL_NAME",
    "BOT_REPLIES",
    "CLIENT_TYPE",
    "AUTOMATION_STATUS",
    "NPS",
    "WITHOUT_TEST_SESSIONS",
)

REPORT_FILE_TYPES: tuple[str, ...] = ("XLSX", "CSV")
REPORT_TASK_STATUSES: tuple[str, ...] = (
    "CREATED",
    "STARTED",
    "STOPPED",
    "COMPLETED",
    "FAILED",
    "DELETED",
)
INTERVAL_TYPES: tuple[str, ...] = ("HOUR", "DAY", "WEEK", "MONTH", "QUARTER", "YEAR")
TRANSFER_TO_OPERATOR_METHODS: tuple[str, ...] = ("SWITCH", "TEXT")
TRANSFER_TO_OPERATOR_OPTIONS: tuple[str, ...] = ("ANY", "WITH_TRANSFER", "WITHOUT_TRANSFER")
AUTOMATION_STATUS_OPTIONS: tuple[str, ...] = ("YES", "NO", "UNDEFINED")


def _reject_bool_number(value: object) -> object:
    """Отклонить `bool`, который Pydantic в lax-режиме превратил бы в число."""
    if isinstance(value, bool):
        raise ValueError("числовое поле не может быть bool")
    return value


type ReportInt = Annotated[int, BeforeValidator(_reject_bool_number)]
type ReportFloat = Annotated[float, BeforeValidator(_reject_bool_number)]


def parse_report_datetime(value: object) -> datetime:
    """Разобрать дату Reporter API: ISO-строка или epoch-мс → UTC.

    Aware `datetime` приводится к UTC, naive `datetime` и ISO-строка без
    часового пояса считаются UTC.

    Args:
        value: ISO-строка, epoch-мс число или `datetime`.

    Returns:
        `datetime` в UTC.

    Raises:
        ValueError: значение не является датой Reporter API.
    """
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        try:
            return value.astimezone(UTC)
        except OverflowError:
            raise ValueError("дата вне допустимого диапазона") from None
    if isinstance(value, bool):
        raise ValueError("дата должна быть ISO-строкой или epoch-мс")
    if isinstance(value, int | float):
        try:
            finite = math.isfinite(value)
        except OverflowError:
            finite = False
        if not finite:
            raise ValueError("дата вне допустимого диапазона")
        try:
            return datetime.fromtimestamp(value / 1000, tz=UTC)
        except (OverflowError, OSError, ValueError):
            raise ValueError("дата вне допустимого диапазона") from None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            raise ValueError("дата должна быть ISO-строкой или epoch-мс")
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            raise ValueError("дата должна быть ISO-строкой или epoch-мс") from None
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=UTC)
        try:
            return parsed.astimezone(UTC)
        except OverflowError:
            raise ValueError("дата вне допустимого диапазона") from None
    raise ValueError("дата должна быть ISO-строкой или epoch-мс")


def _format_report_datetime(value: datetime) -> str:
    """Отформатировать дату в `YYYY-MM-DDTHH:MM:SS.mmmZ` по UTC."""
    utc = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
    return f"{utc:%Y-%m-%dT%H:%M:%S}.{utc.microsecond // 1000:03d}Z"


class _KeyedFilter(ApiModel):
    """Базовый фильтр Reporter API с непустым ключом."""

    key: str = Field(min_length=1)


class TextFilter(_KeyedFilter):
    """Текстовый фильтр `TEXT`."""

    type: Literal["TEXT"] = "TEXT"
    values: list[str]
    comparison_type: str = "NOT_IMPORTANT"
    is_case_sensitive: bool = False


class DateTimeRangeFilter(_KeyedFilter):
    """Фильтр диапазона дат `DATE_TIME_RANGE`."""

    type: Literal["DATE_TIME_RANGE"] = "DATE_TIME_RANGE"
    from_: datetime | None = Field(default=None, alias="from")
    to: datetime | None = None

    @field_validator("from_", "to", mode="before")
    @classmethod
    def _parse_datetime(cls, value: object) -> datetime | None:
        """Привести дату фильтра к UTC."""
        if value is None:
            return None
        return parse_report_datetime(value)

    @field_serializer("from_", "to")
    def _serialize_datetime(self, value: datetime | None) -> str | None:
        """Сериализовать дату в формат Reporter API с миллисекундами и `Z`."""
        if value is None:
            return None
        return _format_report_datetime(value)


class NumericRangeFilter(_KeyedFilter):
    """Фильтр числового диапазона `NUMERIC_RANGE`."""

    type: Literal["NUMERIC_RANGE"] = "NUMERIC_RANGE"
    from_: float | None = Field(default=None, alias="from")
    to: float | None = None

    @field_validator("from_", "to", mode="before")
    @classmethod
    def _reject_bool(cls, value: object) -> object:
        """Отклонить `bool`, который Pydantic иначе превратил бы в число."""
        if isinstance(value, bool):
            raise ValueError("граница диапазона не может быть bool")
        return value


class CheckboxFilter(_KeyedFilter):
    """Фильтр флажков `CHECKBOX`."""

    type: Literal["CHECKBOX"] = "CHECKBOX"
    options: list[str]
    comparison_type: str | None = None


class RadioFilter(_KeyedFilter):
    """Фильтр одного значения `RADIO`."""

    type: Literal["RADIO"] = "RADIO"
    option: str = Field(min_length=1)


class TreeFilter(_KeyedFilter):
    """Древовидный фильтр `TREE`."""

    type: Literal["TREE"] = "TREE"
    options: list[str]
    comparison_type: str | None = None


class CustomFieldsInResponseFilter(ApiModel):
    """Фильтр пользовательских полей ответа `CUSTOM_FIELDS_IN_RESPONSE`."""

    key: str = Field(default="CUSTOM_FIELDS_IN_RESPONSE", min_length=1)
    type: Literal["CUSTOM_FIELDS_IN_RESPONSE"] = "CUSTOM_FIELDS_IN_RESPONSE"
    response_data_json_paths: list[str] = Field(default_factory=list)


class CompositeOption(ApiModel):
    """Опция составного фильтра `COMPOSITE_FILTER`."""

    key: str = Field(min_length=1)
    comparison_option: str = Field(min_length=1)
    value: str | None = None
    case_sensitive: bool = False


class CompositeFilter(_KeyedFilter):
    """Составной фильтр `COMPOSITE_FILTER`."""

    type: Literal["COMPOSITE_FILTER"] = "COMPOSITE_FILTER"
    options: list[CompositeOption]


type AnalyticsFilter = Annotated[
    TextFilter
    | DateTimeRangeFilter
    | NumericRangeFilter
    | CheckboxFilter
    | RadioFilter
    | TreeFilter
    | CustomFieldsInResponseFilter
    | CompositeFilter,
    Field(discriminator="type"),
]


class ReportSettings(ApiModel):
    """Настройки формирования файла отчёта."""

    file_type: str
    with_header: bool = True
    delimiter: str = ","
    date_time_format: str | None = None

    @field_validator("file_type")
    @classmethod
    def _validate_file_type(cls, value: str) -> str:
        """Принимать только поддерживаемые типы файлов в верхнем регистре."""
        if value not in REPORT_FILE_TYPES:
            raise ValueError("тип файла отчёта должен быть XLSX или CSV")
        return value

    @field_validator("with_header", mode="before")
    @classmethod
    def _none_with_header_to_default(cls, value: object) -> object:
        """Заменять `null` карточки задачи на значение по умолчанию."""
        return True if value is None else value

    @field_validator("delimiter", mode="before")
    @classmethod
    def _none_delimiter_to_default(cls, value: object) -> object:
        """Заменять `null` разделителя в карточке задачи на значение по умолчанию."""
        return "," if value is None else value

    @field_validator("delimiter")
    @classmethod
    def _validate_delimiter(cls, value: str) -> str:
        """Принимать разделитель CSV длиной ровно один символ, кроме CR/LF."""
        if len(value) != 1 or value in ("\r", "\n"):
            raise ValueError("разделитель CSV должен быть одним символом, кроме перевода строки")
        return value

    @field_validator("date_time_format")
    @classmethod
    def _validate_date_time_format(cls, value: str | None) -> str | None:
        """Принимать `None` или непустую строку формата даты и времени."""
        if value is None:
            return None
        if not value.strip():
            raise ValueError("формат даты и времени не может быть пустым")
        return value


class ReportRequest(ApiModel):
    """Тело запроса отчёта по сессиям, сообщениям или клиентам."""

    filters: list[AnalyticsFilter] = Field(default_factory=list)
    settings: ReportSettings


class DailyReportRequest(ApiModel):
    """Тело запроса дневного отчёта."""

    date: date
    settings: ReportSettings


class ReportHandle(ApiModel):
    """Идентификатор асинхронного запроса отчёта из заголовка ответа."""

    request_id: str


class ReportTask(ApiModel):
    """Задача генерации отчёта Reporter API."""

    task_id: str
    account_id: int
    creation_time: datetime
    status: str
    report_type: str
    settings: ReportSettings | None = None
    project_short_name: str | None = None
    write_count: int = 0
    total_count: int = 0
    file_name: str | None = None
    file_url: str | None = None
    is_admin_report: bool = False
    launch_count: int = 1

    @field_validator(
        "account_id",
        "write_count",
        "total_count",
        "launch_count",
        mode="before",
    )
    @classmethod
    def _reject_bool_int_fields(cls, value: object) -> object:
        """Отклонить `bool` в целочисленных полях задачи."""
        if isinstance(value, bool):
            raise ValueError("целочисленное поле задачи не может быть bool")
        return value

    @field_validator("creation_time", mode="before")
    @classmethod
    def _parse_creation_time(cls, value: object) -> datetime:
        """Разобрать время создания из epoch-мс или ISO-строки в UTC."""
        return parse_report_datetime(value)

    def __repr__(self) -> str:
        """Показать только безопасные для логов поля без файлов и `model_extra`."""
        return (
            f"ReportTask(task_id={self.task_id!r}, status={self.status!r}, "
            f"report_type={self.report_type!r}, "
            f"project_short_name={self.project_short_name!r}, "
            f"write_count={self.write_count!r}, total_count={self.total_count!r})"
        )

    def __str__(self) -> str:
        """Использовать безопасное представление без файлов и `model_extra`."""
        return self.__repr__()


class ReportTaskList(ApiModel):
    """Ответ `GET /api/v1/reporter/reports` со списком задач."""

    tasks: list[ReportTask]


class ComparisonOption(ApiModel):
    """Вариант сравнения в настройках фильтра."""

    type: str
    label: str | None = None
    is_default: bool = False


class FilterOption(ApiModel):
    """Опция значения фильтра Reporter API."""

    value: str
    label: str
    is_selected: bool = False
    frequency: ReportInt | None = None
    parent_value: str | None = None
    child_values: list[str] | None = None


class FilterSettings(ApiModel):
    """Настройки фильтра из справочника Reporter API."""

    key: str | None = None
    type: str | None = None
    filter_dependent: bool | None = None
    with_filter_input: bool | None = None
    placeholder: str | None = None
    help_message: str | None = None
    help_link: str | None = None
    default_value: dict[str, Any] | None = None
    static_options: list[FilterOption] = Field(default_factory=list)
    comparison_options: list[ComparisonOption] = Field(default_factory=list)


class FilterInfo(ApiModel):
    """Описание фильтра из `GET /api/v1/reporter/filters`."""

    key: str
    type: str
    label: str
    is_default: bool = False
    is_required: bool = False
    settings: FilterSettings | None = None


class IntervalFilterOptions(ApiModel):
    """Границы интервального фильтра."""

    min_value: ReportFloat
    max_value: ReportFloat


class ClientInfo(ApiModel):
    """Клиент в составе сессии или сообщения."""

    id: str
    first_name: str | None = None
    last_name: str | None = None
    username: str | None = None

    def __repr__(self) -> str:
        """Скрыть идентификатор и персональные данные клиента."""
        return "ClientInfo(id=***)"

    def __str__(self) -> str:
        """Использовать безопасное представление без персональных данных."""
        return self.__repr__()


class SessionLabel(ApiModel):
    """Метка сессии."""

    id: ReportInt
    name: str
    priority: ReportInt


class MessageLabelGroup(ApiModel):
    """Группа меток сообщений."""

    id: ReportInt
    name: str
    priority: ReportInt


class MessageLabel(ApiModel):
    """Метка сообщения с группой."""

    id: ReportInt
    name: str
    priority: ReportInt
    group: MessageLabelGroup


class SessionInfo(ApiModel):
    """Элемент выборки сессий Reporter API."""

    session_id: str
    project_short_name: str | None = None
    channel_type: str | None = None
    bot_id: str | None = None
    client: ClientInfo
    start_time: datetime | None = None
    first_question: str | None = None
    last_question: str | None = None
    question_count: ReportInt | None = None
    duration: ReportInt | None = None
    session_result: str | None = None
    session_data: dict[str, Any] | None = None
    is_livechat: bool = False
    labels: list[SessionLabel] | None = None
    response_data: dict[str, Any] | None = None
    custom_fields: dict[str, Any] | None = None
    call_task_id: ReportInt | None = None
    is_call_incoming: bool | None = None
    audio_file_url: str | None = None

    @field_validator("start_time", mode="before")
    @classmethod
    def _parse_start_time(cls, value: object) -> datetime | None:
        """Разобрать время начала сессии из ISO-строки или epoch-мс в UTC."""
        if value is None:
            return None
        return parse_report_datetime(value)

    def __repr__(self) -> str:
        """Показать только безопасные поля без текстов и данных диалога."""
        return (
            f"SessionInfo(session_id=***, project_short_name={self.project_short_name!r}, "
            f"channel_type={self.channel_type!r}, question_count={self.question_count!r})"
        )

    def __str__(self) -> str:
        """Использовать безопасное представление без данных диалога."""
        return self.__repr__()


class ExtendedMessage(ApiModel):
    """Элемент выборки сообщений Reporter API."""

    session_id: str
    project_short_name: str | None = None
    channel_type: str | None = None
    bot_id: str | None = None
    client: ClientInfo
    session_start_time: datetime | None = None
    timestamp: datetime | None = None
    question_id: str
    is_livechat: bool = False
    question: str | None = None
    text_answer: str | None = None
    event: str | None = None
    operator_info: dict[str, Any] | None = None
    nlp_info: dict[str, Any] | None = None
    page_name: str | None = None
    previous_page_name: str | None = None
    call_task_id: ReportInt | None = None
    is_call_incoming: bool | None = None
    request_data: Any = None
    data: Any = None
    response_data: Any = None
    utterances_json: Any = None
    exception: str | None = None
    processing_time: ReportInt | None = None
    labels: list[MessageLabel] | None = None
    session_labels: list[SessionLabel] | None = None
    cleaned: bool = False
    comment: str | None = None

    @field_validator("session_start_time", "timestamp", mode="before")
    @classmethod
    def _parse_message_datetimes(cls, value: object) -> datetime | None:
        """Разобрать даты сообщения из ISO-строки или epoch-мс в UTC."""
        if value is None:
            return None
        return parse_report_datetime(value)

    def __repr__(self) -> str:
        """Скрыть текст, данные сообщения и `model_extra`."""
        return "ExtendedMessage(<скрыто>)"

    def __str__(self) -> str:
        """Использовать безопасное представление без текста сообщения."""
        return self.__repr__()


class ClientExtendedInfo(ApiModel):
    """Элемент выборки клиентов Reporter API."""

    id: str
    first_name: str | None = None
    last_name: str | None = None
    username: str | None = None
    account_id: ReportInt | None = None
    project_short_name: str | None = None
    channel_type: str | None = None
    bot_id: str | None = None
    last_session_id: str | None = None
    join_date: datetime | None = None
    last_visit_date: datetime | None = None
    is_blocked: bool = False
    block_reason: str | None = None
    blocked_by: ReportInt | None = None
    block_date: datetime | None = None

    @field_validator("join_date", "last_visit_date", "block_date", mode="before")
    @classmethod
    def _parse_client_datetimes(cls, value: object) -> datetime | None:
        """Разобрать даты клиента из ISO-строки или epoch-мс в UTC."""
        if value is None:
            return None
        return parse_report_datetime(value)

    def __repr__(self) -> str:
        """Скрыть идентификатор и персональные данные клиента."""
        return "ClientExtendedInfo(id=***)"

    def __str__(self) -> str:
        """Использовать безопасное представление без персональных данных."""
        return self.__repr__()


class SessionsPage(ApiModel):
    """Страница выборки сессий Reporter API."""

    paging: Pagination
    sessions: list[SessionInfo] = Field(default_factory=list)
    filter_set_id: str | None = None


class MessagesPage(ApiModel):
    """Страница выборки сообщений Reporter API."""

    paging: Pagination
    messages: list[ExtendedMessage] = Field(default_factory=list)
    filter_set_id: str | None = None


class ClientsPage(ApiModel):
    """Страница выборки клиентов Reporter API."""

    paging: Pagination
    clients: list[ClientExtendedInfo] = Field(default_factory=list)
    filter_set_id: str | None = None


class TimestampToValue(ApiModel):
    """Точка временного ряда статистики."""

    ts: ReportInt
    value: ReportFloat


class StatsSeries(ApiModel):
    """Временной ряд статистики Reporter API."""

    stats: list[TimestampToValue] = Field(default_factory=list)
    total_count: ReportFloat
    filter_set_id: str | None = None


class ProjectUniqueClients(ApiModel):
    """Количество уникальных клиентов проекта."""

    project_short_name: str
    total_count: ReportInt


class AutomationReport(ApiModel):
    """Отчёт по автоматизации диалогов за период."""

    total_sessions: ReportInt
    without_transfer_sessions: ReportInt
    transferred_sessions: ReportInt
    share: ReportFloat | None


class SessionLabelCreate(ApiModel):
    """Тело создания или обновления метки сессии."""

    name: str
    priority: ReportInt


class MessageLabelCreate(ApiModel):
    """Тело создания метки сообщения."""

    name: str
    priority: ReportInt
    group: MessageLabelGroup


class MessageLabelUpdate(ApiModel):
    """Тело обновления метки сообщения."""

    name: str
    group_id: ReportInt
    priority: ReportInt


class ScenarioExperimentBranch(ApiModel):
    """Ветка эксперимента сценария."""

    key: str
    description: str | None = None


class ScenarioExperimentCreate(ApiModel):
    """Тело создания эксперимента сценария."""

    key: str
    description: str | None = None
    branches: list[ScenarioExperimentBranch]


class ScenarioExperiment(ApiModel):
    """Эксперимент сценария из Reporter API."""

    key: str
    description: str | None = None
    branches: list[ScenarioExperimentBranch] = Field(default_factory=list)
    status: str | None = None


class ExperimentJoinedSessions(ApiModel):
    """Количество сессий, вошедших в эксперимент."""

    key: str
    count: ReportInt
