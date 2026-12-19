"""Сервис Reporter API v2: справочники, выборки и статистика отчётов."""

from __future__ import annotations

import asyncio
import math
import time
from collections.abc import Awaitable, Callable, Sequence
from datetime import date, datetime

from jaicp_api_client.errors import (
    ConfigurationError,
    ReportGenerationError,
    ReportPlatformError,
    ReportTimeoutError,
    ResponseDecodeError,
)
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.base import parse_into, parse_list_into
from jaicp_api_client.models.deploy import AsyncEvent
from jaicp_api_client.models.reporter import (
    AUTOMATION_STATUS_OPTIONS,
    INTERVAL_TYPES,
    TRANSFER_TO_OPERATOR_METHODS,
    TRANSFER_TO_OPERATOR_OPTIONS,
    AnalyticsFilter,
    AutomationReport,
    CheckboxFilter,
    ClientsPage,
    CompositeFilter,
    CustomFieldsInResponseFilter,
    DailyReportRequest,
    DateTimeRangeFilter,
    ExperimentJoinedSessions,
    FilterInfo,
    FilterOption,
    IntervalFilterOptions,
    MessageLabel,
    MessageLabelCreate,
    MessageLabelUpdate,
    MessagesPage,
    NumericRangeFilter,
    ProjectUniqueClients,
    RadioFilter,
    ReportHandle,
    ReportRequest,
    ReportTask,
    ReportTaskList,
    ScenarioExperiment,
    ScenarioExperimentCreate,
    SessionLabel,
    SessionLabelCreate,
    SessionsPage,
    StatsSeries,
    TextFilter,
    TreeFilter,
    parse_report_datetime,
)
from jaicp_api_client.services.async_events import AsyncEventService
from jaicp_api_client.validation import (
    validate_path_segment,
    validate_positive_id,
    validate_string_list,
)

_FILTERS_PATH = "/api/v1/reporter/filters"
_FILTER_OPTIONS_PATH = "/api/v1/reporter/filter-options"
_INTERVAL_FILTER_OPTIONS_PATH = "/api/v1/reporter/interval-filter-options"
_SESSIONS_PATH = "/api/v1/reporter/sessions/filter"
_MESSAGES_PATH = "/api/v1/reporter/messages/filter"
_CLIENTS_PATH = "/api/v1/reporter/clients/filter"
_SESSION_STATS_PATH = "/api/v1/reporter/stats/sessions/with-advanced-filters"
_MESSAGE_STATS_PATH = "/api/v1/reporter/stats/messages/with-advanced-filters"
_UNIQUE_CLIENTS_PATH = "/api/v1/reporter/stats/unique-clients"
_SWITCHED_SESSIONS_PATH = "/api/v1/reporter/stats/switched-sessions"
_REPORTS_PATH = "/api/v1/reporter/reports"
_SESSIONS_REPORT_PATH = "/api/v1/async/reporter/reports/sessions"
_MESSAGES_REPORT_PATH = "/api/v1/async/reporter/reports/messages"
_CLIENTS_REPORT_PATH = "/api/v1/async/reporter/reports/clients"
_DAILY_REPORT_PATH = "/api/v1/async/reporter/reports/daily"
_REQUEST_ID_HEADER = "Z-Request-id"
_NONTERMINAL_REPORT_STATUSES = frozenset({"CREATED", "STARTED"})
_TERMINAL_ERROR_STATUSES = frozenset({"FAILED", "STOPPED", "DELETED"})
_SESSION_LABELS_PATH = "/api/v1/reporter/logs/labels/sessions"
_MESSAGE_LABELS_PATH = "/api/v1/reporter/message/labels"
_EXPERIMENTS_PATH = "/api/v1/reporter/scenario-exeperiments"

_FILTER_TYPES = (
    TextFilter,
    DateTimeRangeFilter,
    NumericRangeFilter,
    CheckboxFilter,
    RadioFilter,
    TreeFilter,
    CustomFieldsInResponseFilter,
    CompositeFilter,
)

_FORBIDDEN_AUTOMATION_FILTER_KEYS = frozenset({"MESSAGE_TIME", "TRANSFER_TO_OPERATOR"})


def _require_non_empty(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigurationError(f"{field}: значение не может быть пустым")
    if value != value.strip():
        raise ConfigurationError(f"{field}: пробелы по краям недопустимы")
    return value


def _validate_page(value: int, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ConfigurationError(f"{field}: ожидается неотрицательное целое число")
    return value


def _validate_size(value: int, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ConfigurationError(f"{field}: ожидается положительное целое число")
    return value


def _validate_optional_pagination(page: int | None, size: int | None) -> None:
    if page is not None:
        _validate_page(page, "page")
    if size is not None:
        _validate_size(size, "size")


def _validate_bool(value: object, field: str) -> bool:
    if not isinstance(value, bool):
        raise ConfigurationError(f"{field}: ожидается bool")
    return value


def _validate_timezone(timezone: int | None) -> int | None:
    if timezone is None:
        return None
    if isinstance(timezone, bool) or not isinstance(timezone, int):
        raise ConfigurationError("timezone: ожидается целое число")
    return timezone


def _validate_interval_type(interval_type: str | None) -> str | None:
    if interval_type is None:
        return None
    if not isinstance(interval_type, str) or interval_type not in INTERVAL_TYPES:
        raise ConfigurationError("interval_type: неизвестный интервал")
    return interval_type


def _validate_step(step: int | None) -> int | None:
    if step is None:
        return None
    if isinstance(step, bool) or not isinstance(step, int) or step < 1:
        raise ConfigurationError("step: ожидается положительное целое число")
    return step


def _validate_date(value: object, field: str) -> date:
    if isinstance(value, datetime) or not isinstance(value, date):
        raise ConfigurationError(f"{field}: ожидается дата")
    return value


def _validate_datetime(value: object, field: str) -> datetime:
    if not isinstance(value, datetime):
        raise ConfigurationError(f"{field}: ожидается datetime")
    try:
        return parse_report_datetime(value)
    except ValueError:
        raise ConfigurationError(f"{field}: некорректная дата") from None


def _validate_positive_seconds(value: object, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ConfigurationError(f"{field}: ожидается положительное конечное число")
    try:
        number = float(value)
    except OverflowError:
        raise ConfigurationError(f"{field}: ожидается положительное конечное число") from None
    if not math.isfinite(number) or number <= 0:
        raise ConfigurationError(f"{field}: ожидается положительное конечное число")
    return number


def _validate_identifier(value: object, field: str) -> str:
    text = _require_non_empty(value, field)
    validate_path_segment(text, field)
    if any(char in text for char in "/\\%?#") or any(
        ord(char) < 32 or ord(char) == 127 for char in text
    ):
        raise ConfigurationError(f"{field}: недопустимые символы")
    return text


def _error_fields(error: object) -> tuple[str | None, str | None]:
    if isinstance(error, dict):
        code = error.get("error")
        message = error.get("message")
        return (
            code if isinstance(code, str) else None,
            message if isinstance(message, str) else None,
        )
    if isinstance(error, str):
        return None, error or None
    return None, None


class ReporterService:
    """Доступ к Reporter API v2 через публичный контур (Bearer)."""

    def __init__(
        self,
        transport: HttpTransport,
        *,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        """Создать сервис поверх транспорта публичного контура.

        Args:
            transport: транспорт контура `public`.
            sleep: функция паузы между опросами (инжектируется в тестах).
            monotonic: монотонные часы для контроля ожидания.
        """
        self._transport = transport
        self._sleep = sleep
        self._monotonic = monotonic
        self._events = AsyncEventService(transport)

    def _validate_filters(self, filters: Sequence[AnalyticsFilter]) -> list[AnalyticsFilter]:
        if isinstance(filters, str | bytes) or not isinstance(filters, Sequence):
            raise ConfigurationError("filters: ожидается последовательность фильтров")
        validated: list[AnalyticsFilter] = []
        for item in filters:
            if not isinstance(item, _FILTER_TYPES):
                raise ConfigurationError("filters: элемент не является моделью фильтра")
            if item.key != item.key.strip():
                raise ConfigurationError(
                    "filters: ключ фильтра не должен содержать пробелы по краям"
                )
            if isinstance(item, RadioFilter):
                if item.key == "AUTOMATION_STATUS" and item.option not in AUTOMATION_STATUS_OPTIONS:
                    raise ConfigurationError("AUTOMATION_STATUS: недопустимое значение фильтра")
                if (
                    item.key == "TRANSFER_TO_OPERATOR"
                    and item.option not in TRANSFER_TO_OPERATOR_OPTIONS
                ):
                    raise ConfigurationError("TRANSFER_TO_OPERATOR: недопустимое значение фильтра")
            validated.append(item)
        return validated

    def _filters_body(
        self, filters: Sequence[AnalyticsFilter]
    ) -> dict[str, list[dict[str, object]]]:
        validated = self._validate_filters(filters)
        return {
            "filters": [
                item.model_dump(mode="json", by_alias=True, exclude_none=True) for item in validated
            ]
        }

    async def list_filters(self, analytics_section: str) -> list[FilterInfo]:
        """Получить доступные фильтры раздела аналитики.

        Args:
            analytics_section: раздел аналитики, например `SESSIONS`.

        Returns:
            Список описаний фильтров.

        Raises:
            ConfigurationError: пустой раздел.
            ModelDecodeError: ответ не соответствует модели `list[FilterInfo]`.
            ApiError: ошибка платформы.
        """
        section = _require_non_empty(analytics_section, "analytics_section")
        data = await self._transport.request_json(
            "GET", _FILTERS_PATH, params={"analyticsSection": section}
        )
        return parse_list_into(FilterInfo, data)

    async def filter_options(
        self,
        filter_key: str,
        analytics_section: str,
        *,
        filters: Sequence[AnalyticsFilter] = (),
        page: int | None = None,
        size: int | None = None,
    ) -> list[FilterOption]:
        """Получить варианты значений фильтра.

        Args:
            filter_key: ключ фильтра.
            analytics_section: раздел аналитики.
            filters: уже выбранные фильтры для зависимых опций.
            page: номер страницы или `None`.
            size: размер страницы или `None`.

        Returns:
            Варианты значений фильтра.

        Raises:
            ConfigurationError: пустые ключи, неверная пагинация или фильтры.
            ModelDecodeError: ответ не соответствует модели `list[FilterOption]`.
            ApiError: ошибка платформы.
        """
        key = _require_non_empty(filter_key, "filter_key")
        section = _require_non_empty(analytics_section, "analytics_section")
        _validate_optional_pagination(page, size)
        body = self._filters_body(filters)
        params: dict[str, str | int | bool | list[str]] = {
            "filterKey": key,
            "analyticsSection": section,
        }
        if page is not None:
            params["page"] = page
        if size is not None:
            params["size"] = size
        data = await self._transport.request_json(
            "POST", _FILTER_OPTIONS_PATH, params=params, json=body
        )
        return parse_list_into(FilterOption, data)

    async def interval_filter_options(
        self,
        filter_key: str,
        analytics_section: str,
        *,
        filters: Sequence[AnalyticsFilter] = (),
    ) -> IntervalFilterOptions:
        """Получить границы интервала числового фильтра.

        Args:
            filter_key: ключ фильтра.
            analytics_section: раздел аналитики.
            filters: уже выбранные фильтры.

        Returns:
            Минимальное и максимальное значения.

        Raises:
            ConfigurationError: пустые ключи или фильтры.
            ModelDecodeError: ответ не соответствует модели `IntervalFilterOptions`.
            ApiError: ошибка платформы.
        """
        key = _require_non_empty(filter_key, "filter_key")
        section = _require_non_empty(analytics_section, "analytics_section")
        body = self._filters_body(filters)
        data = await self._transport.request_json(
            "POST",
            _INTERVAL_FILTER_OPTIONS_PATH,
            params={"filterKey": key, "analyticsSection": section},
            json=body,
        )
        return parse_into(IntervalFilterOptions, data)

    async def sessions(
        self,
        filters: Sequence[AnalyticsFilter] = (),
        *,
        project_short_name: str | None = None,
        page: int = 0,
        size: int = 20,
        need_labels: bool = False,
        need_session_data: bool = False,
    ) -> SessionsPage:
        """Получить сессии по фильтрам.

        Args:
            filters: фильтры Reporter API.
            project_short_name: short name проекта или `None` — все проекты.
            page: номер страницы с нуля.
            size: размер страницы.
            need_labels: запросить метки сессий.
            need_session_data: запросить `sessionData`.

        Returns:
            Страница сессий.

        Raises:
            ConfigurationError: неверные параметры или фильтры.
            ModelDecodeError: ответ не соответствует модели `SessionsPage`.
            ApiError: ошибка платформы.
        """
        project = (
            _require_non_empty(project_short_name, "project_short_name")
            if project_short_name is not None
            else None
        )
        _validate_page(page, "page")
        _validate_size(size, "size")
        _validate_bool(need_labels, "need_labels")
        _validate_bool(need_session_data, "need_session_data")
        body = self._filters_body(filters)
        params: dict[str, str | int | bool | list[str]] = {
            "page": page,
            "size": size,
            "needToReturnSessionLabels": need_labels,
            "needToReturnSessionData": need_session_data,
        }
        if project is not None:
            params["projectShortName"] = project
        data = await self._transport.request_json("POST", _SESSIONS_PATH, params=params, json=body)
        return parse_into(SessionsPage, data)

    async def messages(
        self,
        filters: Sequence[AnalyticsFilter] = (),
        *,
        project_short_name: str | None = None,
        page: int = 0,
        size: int = 20,
    ) -> MessagesPage:
        """Получить сообщения по фильтрам.

        Args:
            filters: фильтры Reporter API.
            project_short_name: short name проекта или `None`.
            page: номер страницы с нуля.
            size: размер страницы.

        Returns:
            Страница сообщений.

        Raises:
            ConfigurationError: неверные параметры или фильтры.
            ModelDecodeError: ответ не соответствует модели `MessagesPage`.
            ApiError: ошибка платформы.
        """
        project = (
            _require_non_empty(project_short_name, "project_short_name")
            if project_short_name is not None
            else None
        )
        _validate_page(page, "page")
        _validate_size(size, "size")
        body = self._filters_body(filters)
        params: dict[str, str | int | bool | list[str]] = {"page": page, "size": size}
        if project is not None:
            params["projectShortName"] = project
        data = await self._transport.request_json("POST", _MESSAGES_PATH, params=params, json=body)
        return parse_into(MessagesPage, data)

    async def clients(
        self,
        filters: Sequence[AnalyticsFilter] = (),
        *,
        project_short_name: str | None = None,
        page: int = 0,
        size: int = 20,
    ) -> ClientsPage:
        """Получить клиентов по фильтрам.

        Args:
            filters: фильтры Reporter API.
            project_short_name: short name проекта или `None`.
            page: номер страницы с нуля.
            size: размер страницы.

        Returns:
            Страница клиентов.

        Raises:
            ConfigurationError: неверные параметры или фильтры.
            ModelDecodeError: ответ не соответствует модели `ClientsPage`.
            ApiError: ошибка платформы.
        """
        project = (
            _require_non_empty(project_short_name, "project_short_name")
            if project_short_name is not None
            else None
        )
        _validate_page(page, "page")
        _validate_size(size, "size")
        body = self._filters_body(filters)
        params: dict[str, str | int | bool | list[str]] = {"page": page, "size": size}
        if project is not None:
            params["projectShortName"] = project
        data = await self._transport.request_json("POST", _CLIENTS_PATH, params=params, json=body)
        return parse_into(ClientsPage, data)

    async def session_stats(
        self,
        filters: Sequence[AnalyticsFilter] = (),
        *,
        project_short_name: str | None = None,
        interval_type: str | None = None,
        step: int | None = None,
        timezone: int | None = None,
    ) -> StatsSeries:
        """Получить статистику по числу сессий.

        Args:
            filters: фильтры Reporter API.
            project_short_name: short name проекта или `None`.
            interval_type: интервал серии (`HOUR`…`YEAR`) или `None`.
            step: шаг интервалов или `None`.
            timezone: смещение часового пояса или `None`.

        Returns:
            Временной ряд статистики.

        Raises:
            ConfigurationError: неверные параметры или фильтры.
            ModelDecodeError: ответ не соответствует модели `StatsSeries`.
            ApiError: ошибка платформы.
        """
        return await self._stats(
            _SESSION_STATS_PATH,
            filters,
            project_short_name=project_short_name,
            interval_type=interval_type,
            step=step,
            timezone=timezone,
        )

    async def message_stats(
        self,
        filters: Sequence[AnalyticsFilter] = (),
        *,
        project_short_name: str | None = None,
        interval_type: str | None = None,
        step: int | None = None,
        timezone: int | None = None,
    ) -> StatsSeries:
        """Получить статистику по числу сообщений.

        Args:
            filters: фильтры Reporter API.
            project_short_name: short name проекта или `None`.
            interval_type: интервал серии (`HOUR`…`YEAR`) или `None`.
            step: шаг интервалов или `None`.
            timezone: смещение часового пояса или `None`.

        Returns:
            Временной ряд статистики.

        Raises:
            ConfigurationError: неверные параметры или фильтры.
            ModelDecodeError: ответ не соответствует модели `StatsSeries`.
            ApiError: ошибка платформы.
        """
        return await self._stats(
            _MESSAGE_STATS_PATH,
            filters,
            project_short_name=project_short_name,
            interval_type=interval_type,
            step=step,
            timezone=timezone,
        )

    async def _stats(
        self,
        path: str,
        filters: Sequence[AnalyticsFilter],
        *,
        project_short_name: str | None,
        interval_type: str | None,
        step: int | None,
        timezone: int | None,
    ) -> StatsSeries:
        project = (
            _require_non_empty(project_short_name, "project_short_name")
            if project_short_name is not None
            else None
        )
        checked_interval = _validate_interval_type(interval_type)
        checked_step = _validate_step(step)
        checked_timezone = _validate_timezone(timezone)
        body = self._filters_body(filters)
        params: dict[str, str | int | bool | list[str]] = {}
        if project is not None:
            params["projectShortName"] = project
        if checked_interval is not None:
            params["intervalType"] = checked_interval
        if checked_step is not None:
            params["step"] = checked_step
        if checked_timezone is not None:
            params["timezone"] = checked_timezone
        data = await self._transport.request_json("POST", path, params=params or None, json=body)
        return parse_into(StatsSeries, data)

    async def unique_clients(
        self, *, project_short_name: str | None = None
    ) -> list[ProjectUniqueClients]:
        """Получить число уникальных клиентов по проектам.

        Args:
            project_short_name: short name проекта или `None`.

        Returns:
            Список проектов с количеством уникальных клиентов.

        Raises:
            ConfigurationError: пустой `project_short_name`.
            ModelDecodeError: ответ не соответствует модели.
            ApiError: ошибка платформы.
        """
        project = (
            _require_non_empty(project_short_name, "project_short_name")
            if project_short_name is not None
            else None
        )
        params = {"projectShortName": project} if project is not None else None
        data = await self._transport.request_json("GET", _UNIQUE_CLIENTS_PATH, params=params)
        return parse_list_into(ProjectUniqueClients, data)

    async def switched_sessions(
        self,
        date_from: date,
        date_to: date,
        transfer_to_operator_method: str,
        *,
        text_for_transfer: str | None = None,
        project_short_name: str | None = None,
        bot_ids: Sequence[str] | None = None,
        timezone: int | None = None,
    ) -> StatsSeries:
        """Получить статистику переводов на оператора по дням.

        Args:
            date_from: начало периода (дата).
            date_to: конец периода (дата).
            transfer_to_operator_method: `SWITCH` или `TEXT`.
            text_for_transfer: текст перевода для метода `TEXT`.
            project_short_name: short name проекта или `None`.
            bot_ids: список `botId` каналов или `None`.
            timezone: смещение часового пояса или `None`.

        Returns:
            Временной ряд статистики.

        Raises:
            ConfigurationError: неверные параметры.
            ModelDecodeError: ответ не соответствует модели `StatsSeries`.
            ApiError: ошибка платформы.
        """
        start = _validate_date(date_from, "date_from")
        end = _validate_date(date_to, "date_to")
        if start > end:
            raise ConfigurationError("date_from: не может быть позже date_to")
        if (
            not isinstance(transfer_to_operator_method, str)
            or transfer_to_operator_method not in TRANSFER_TO_OPERATOR_METHODS
        ):
            raise ConfigurationError("transfer_to_operator_method: ожидается SWITCH или TEXT")
        text = (
            _require_non_empty(text_for_transfer, "text_for_transfer")
            if text_for_transfer is not None
            else None
        )
        project = (
            _require_non_empty(project_short_name, "project_short_name")
            if project_short_name is not None
            else None
        )
        checked_bots = validate_string_list(bot_ids, "bot_ids") if bot_ids is not None else None
        checked_timezone = _validate_timezone(timezone)
        params: dict[str, str | int | bool | list[str]] = {
            "dateFrom": start.isoformat(),
            "dateTo": end.isoformat(),
            "transferToOperatorMethod": transfer_to_operator_method,
        }
        if text is not None:
            params["textForTransfer"] = text
        if project is not None:
            params["projectShortName"] = project
        if checked_bots is not None:
            params["botIds"] = checked_bots
        if checked_timezone is not None:
            params["timezone"] = checked_timezone
        data = await self._transport.request_json("GET", _SWITCHED_SESSIONS_PATH, params=params)
        return parse_into(StatsSeries, data)

    async def automation_report(
        self,
        period_from: datetime,
        period_to: datetime,
        *,
        project_short_name: str | None = None,
        filters: Sequence[AnalyticsFilter] = (),
    ) -> AutomationReport:
        """Рассчитать долю сессий без перевода на оператора за период.

        Делает два запроса `session_stats` с `TRANSFER_TO_OPERATOR`: общее
        число сессий (`ANY`) и сессии без перевода (`WITHOUT_TRANSFER`).

        Args:
            period_from: начало периода.
            period_to: конец периода.
            project_short_name: short name проекта или `None`.
            filters: дополнительные фильтры (без `MESSAGE_TIME` и
                `TRANSFER_TO_OPERATOR`).

        Returns:
            Сводка автоматизации с долей сессий без перевода.

        Raises:
            ConfigurationError: неверный период, запрещённые или
                повторяющиеся фильтры.
            ReportPlatformError: платформа вернула некорректные счётчики.
            ModelDecodeError: ответ не соответствует модели `StatsSeries`.
            ApiError: ошибка платформы.
        """
        start = _validate_datetime(period_from, "period_from")
        end = _validate_datetime(period_to, "period_to")
        if start > end:
            raise ConfigurationError("period_from: не может быть позже period_to")
        validated = self._validate_filters(filters)
        keys = [item.key for item in validated]
        if len(keys) != len(set(keys)):
            raise ConfigurationError("filters: ключи фильтров не должны повторяться")
        if _FORBIDDEN_AUTOMATION_FILTER_KEYS.intersection(keys):
            raise ConfigurationError(
                "filters: MESSAGE_TIME и TRANSFER_TO_OPERATOR задаются автоматически"
            )
        period_filter = DateTimeRangeFilter.model_validate(
            {"key": "MESSAGE_TIME", "from": start, "to": end}
        )
        base_filters: list[AnalyticsFilter] = [period_filter, *validated]
        total_series = await self.session_stats(
            [
                *base_filters,
                RadioFilter(key="TRANSFER_TO_OPERATOR", option="ANY"),
            ],
            project_short_name=project_short_name,
        )
        without_series = await self.session_stats(
            [
                *base_filters,
                RadioFilter(key="TRANSFER_TO_OPERATOR", option="WITHOUT_TRANSFER"),
            ],
            project_short_name=project_short_name,
        )
        total = self._counter_to_int(total_series.total_count, "total_sessions")
        without = self._counter_to_int(without_series.total_count, "without_transfer_sessions")
        transferred = max(total - without, 0)
        share = min(without, total) / total if total > 0 else None
        return AutomationReport(
            total_sessions=total,
            without_transfer_sessions=without,
            transferred_sessions=transferred,
            share=share,
        )

    async def create_sessions_report(
        self,
        request: ReportRequest,
        *,
        project_short_name: str | None = None,
    ) -> ReportHandle:
        """Запустить асинхронный отчёт по сессиям.

        Args:
            request: фильтры и настройки файла.
            project_short_name: short name проекта или `None`.

        Returns:
            Идентификатор асинхронного запроса.

        Raises:
            ConfigurationError: пустой `project_short_name`.
            ResponseDecodeError: в ответе нет `Z-Request-id`.
            ApiError: ошибка платформы.
        """
        return await self._create_report(
            _SESSIONS_REPORT_PATH, request, project_short_name=project_short_name
        )

    async def create_messages_report(
        self,
        request: ReportRequest,
        *,
        project_short_name: str | None = None,
    ) -> ReportHandle:
        """Запустить асинхронный отчёт по сообщениям.

        Args:
            request: фильтры и настройки файла.
            project_short_name: short name проекта или `None`.

        Returns:
            Идентификатор асинхронного запроса.

        Raises:
            ConfigurationError: пустой `project_short_name`.
            ResponseDecodeError: в ответе нет `Z-Request-id`.
            ApiError: ошибка платформы.
        """
        return await self._create_report(
            _MESSAGES_REPORT_PATH, request, project_short_name=project_short_name
        )

    async def create_clients_report(
        self,
        request: ReportRequest,
        *,
        project_short_name: str | None = None,
    ) -> ReportHandle:
        """Запустить асинхронный отчёт по клиентам.

        Args:
            request: фильтры и настройки файла.
            project_short_name: short name проекта или `None`.

        Returns:
            Идентификатор асинхронного запроса.

        Raises:
            ConfigurationError: пустой `project_short_name`.
            ResponseDecodeError: в ответе нет `Z-Request-id`.
            ApiError: ошибка платформы.
        """
        return await self._create_report(
            _CLIENTS_REPORT_PATH, request, project_short_name=project_short_name
        )

    async def create_daily_report(self, request: DailyReportRequest) -> ReportHandle:
        """Запустить асинхронный дневной отчёт.

        Args:
            request: дата и настройки файла.

        Returns:
            Идентификатор асинхронного запроса.

        Raises:
            ResponseDecodeError: в ответе нет `Z-Request-id`.
            ApiError: ошибка платформы.
        """
        return await self._create_report(_DAILY_REPORT_PATH, request)

    async def _create_report(
        self,
        path: str,
        request: ReportRequest | DailyReportRequest,
        *,
        project_short_name: str | None = None,
    ) -> ReportHandle:
        project = (
            _require_non_empty(project_short_name, "project_short_name")
            if project_short_name is not None
            else None
        )
        params = {"projectShortName": project} if project is not None else None
        body = request.model_dump(mode="json", by_alias=True, exclude_none=True)
        response = await self._transport.request("POST", path, params=params, json=body)
        request_id = response.headers.get(_REQUEST_ID_HEADER, "").strip()
        if not request_id:
            raise ResponseDecodeError(
                "Ответ запуска отчёта не содержит Z-Request-id",
                method="POST",
                url=path,
            )
        return ReportHandle(request_id=request_id)

    async def wait_for_report(
        self,
        request_id: str,
        *,
        timeout: float = 300.0,
        poll_interval: float = 1.0,
    ) -> ReportTask:
        """Дождаться завершения формирования отчёта через Async API.

        Args:
            request_id: идентификатор запроса из `create_*_report`.
            timeout: максимальное время ожидания в секундах, больше 0.
            poll_interval: пауза между опросами, больше 0.

        Returns:
            Задача отчёта со статусом `COMPLETED`.

        Raises:
            ConfigurationError: неверный `request_id` или таймауты.
            ReportGenerationError: задача завершилась статусом ошибки.
            ReportPlatformError: ошибка события или неизвестный статус.
            ReportTimeoutError: истёк `timeout`.
            ModelDecodeError: payload события не соответствует `ReportTask`.
            ApiError: ошибка платформы.
        """
        request_key = _require_non_empty(request_id, "request_id")
        timeout_value = _validate_positive_seconds(timeout, "timeout")
        interval_value = _validate_positive_seconds(poll_interval, "poll_interval")
        deadline = self._monotonic() + timeout_value
        while True:
            remaining = deadline - self._monotonic()
            long_poll = max(1, math.ceil(min(interval_value, max(remaining, 0.0))))
            started = self._monotonic()
            events = await self._events.get_events(request_id=request_key, timeout=long_poll)
            event = next((item for item in events if item.request_id == request_key), None)
            if event is not None:
                task = self._task_from_event(request_key, event)
                if task.status == "COMPLETED":
                    return task
            now = self._monotonic()
            remaining = deadline - now
            if remaining <= 0:
                raise ReportTimeoutError(
                    "Не дождались завершения формирования отчёта за отведённое время",
                    request_id=request_key,
                    timeout=timeout_value,
                )
            pause = min(max(0.0, interval_value - (now - started)), remaining)
            if pause > 0:
                await self._sleep(pause)

    def _task_from_event(self, request_id: str, event: AsyncEvent) -> ReportTask:
        if not event.is_ok or event.error is not None:
            error_code, error_message = _error_fields(event.error)
            raise ReportPlatformError(
                "Платформа вернула ошибку асинхронного формирования отчёта",
                request_id=request_id,
                error_code=error_code,
                error_message=error_message,
            )
        if not isinstance(event.payload, dict):
            raise ReportPlatformError(
                "Асинхронный ответ отчёта не содержит payload",
                request_id=request_id,
            )
        task = parse_into(ReportTask, event.payload)
        if task.status == "COMPLETED":
            return task
        if task.status in _TERMINAL_ERROR_STATUSES:
            raise ReportGenerationError(
                "Формирование отчёта завершилось статусом ошибки",
                request_id=request_id,
                task_id=task.task_id,
                status=task.status,
            )
        if task.status in _NONTERMINAL_REPORT_STATUSES:
            return task
        raise ReportPlatformError(
            "Неизвестный статус задачи отчёта",
            request_id=request_id,
            task_id=task.task_id,
            status=task.status,
        )

    async def list_tasks(self) -> list[ReportTask]:
        """Получить неудалённые задачи отчётов аккаунта.

        Returns:
            Список задач отчётов.

        Raises:
            ModelDecodeError: ответ не соответствует модели `ReportTaskList`.
            ApiError: ошибка платформы.
        """
        data = await self._transport.request_json("GET", _REPORTS_PATH)
        task_list = parse_into(ReportTaskList, data)
        return list(task_list.tasks)

    async def get_task(self, task_id: str) -> ReportTask:
        """Получить задачу отчёта по идентификатору.

        Args:
            task_id: идентификатор задачи.

        Returns:
            Карточка задачи отчёта.

        Raises:
            ConfigurationError: пустой или небезопасный `task_id`.
            ModelDecodeError: ответ не соответствует модели `ReportTask`.
            ApiError: ошибка платформы.
        """
        segment = self._task_segment(task_id)
        data = await self._transport.request_json("GET", f"{_REPORTS_PATH}/tasks/{segment}")
        return parse_into(ReportTask, data)

    async def delete_task(self, task_id: str) -> None:
        """Удалить задачу отчёта.

        Args:
            task_id: идентификатор задачи.

        Raises:
            ConfigurationError: пустой или небезопасный `task_id`.
            ApiError: ошибка платформы.
        """
        segment = self._task_segment(task_id)
        await self._transport.request("DELETE", f"{_REPORTS_PATH}/tasks/{segment}")

    async def delete_completed_tasks(self) -> None:
        """Удалить все завершённые задачи отчётов аккаунта.

        Внимание: операция затрагивает задачи всего аккаунта, не только
        созданные текущим клиентом.

        Raises:
            ApiError: ошибка платформы.
        """
        await self._transport.request("DELETE", _REPORTS_PATH)

    async def list_session_labels(self) -> list[SessionLabel]:
        """Получить метки сессий аккаунта.

        Returns:
            Список меток сессий.

        Raises:
            ModelDecodeError: ответ не соответствует модели `list[SessionLabel]`.
            ApiError: ошибка платформы.
        """
        data = await self._transport.request_json("GET", _SESSION_LABELS_PATH)
        return parse_list_into(SessionLabel, data)

    async def create_session_label(self, payload: SessionLabelCreate) -> SessionLabel:
        """Создать метку сессии.

        Args:
            payload: имя и приоритет метки.

        Returns:
            Созданная метка.

        Raises:
            ConfigurationError: пустое имя.
            ModelDecodeError: ответ не соответствует модели `SessionLabel`.
            ApiError: ошибка платформы.
        """
        _require_non_empty(payload.name, "name")
        data = await self._transport.request_json(
            "POST",
            _SESSION_LABELS_PATH,
            json=payload.model_dump(mode="json", by_alias=True, exclude_none=True),
        )
        return parse_into(SessionLabel, data)

    async def update_session_label(self, label_id: int, payload: SessionLabelCreate) -> None:
        """Изменить метку сессии.

        Args:
            label_id: идентификатор метки.
            payload: новое имя и приоритет.

        Raises:
            ConfigurationError: неверный `label_id` или пустое имя.
            ApiError: ошибка платформы.
        """
        validate_positive_id(label_id, "label_id")
        _require_non_empty(payload.name, "name")
        await self._transport.request(
            "PUT",
            f"{_SESSION_LABELS_PATH}/{label_id}",
            json=payload.model_dump(mode="json", by_alias=True, exclude_none=True),
        )

    async def delete_session_label(self, label_id: int) -> None:
        """Удалить метку сессии.

        Args:
            label_id: идентификатор метки.

        Raises:
            ConfigurationError: неверный `label_id`.
            ApiError: ошибка платформы.
        """
        validate_positive_id(label_id, "label_id")
        await self._transport.request("DELETE", f"{_SESSION_LABELS_PATH}/{label_id}")

    async def list_message_labels(self) -> list[MessageLabel]:
        """Получить метки сообщений аккаунта.

        Returns:
            Список меток сообщений.

        Raises:
            ModelDecodeError: ответ не соответствует модели `list[MessageLabel]`.
            ApiError: ошибка платформы.
        """
        data = await self._transport.request_json("GET", _MESSAGE_LABELS_PATH)
        return parse_list_into(MessageLabel, data)

    async def get_message_label(self, label_id: int) -> MessageLabel:
        """Получить метку сообщения по идентификатору.

        Args:
            label_id: идентификатор метки.

        Returns:
            Метка сообщения.

        Raises:
            ConfigurationError: неверный `label_id`.
            ModelDecodeError: ответ не соответствует модели `MessageLabel`.
            ApiError: ошибка платформы.
        """
        validate_positive_id(label_id, "label_id")
        data = await self._transport.request_json("GET", f"{_MESSAGE_LABELS_PATH}/{label_id}")
        return parse_into(MessageLabel, data)

    async def create_message_label(self, payload: MessageLabelCreate) -> MessageLabel:
        """Создать метку сообщения.

        Args:
            payload: имя, приоритет и существующая группа метки.

        Returns:
            Созданная метка.

        Raises:
            ConfigurationError: пустое имя.
            ModelDecodeError: ответ не соответствует модели `MessageLabel`.
            ApiError: ошибка платформы.
        """
        _require_non_empty(payload.name, "name")
        data = await self._transport.request_json(
            "POST",
            _MESSAGE_LABELS_PATH,
            json=payload.model_dump(mode="json", by_alias=True, exclude_none=True),
        )
        return parse_into(MessageLabel, data)

    async def update_message_label(self, label_id: int, payload: MessageLabelUpdate) -> None:
        """Изменить метку сообщения.

        Args:
            label_id: идентификатор метки.
            payload: новое имя, группа и приоритет.

        Raises:
            ConfigurationError: неверный `label_id` или пустое имя.
            ApiError: ошибка платформы.
        """
        validate_positive_id(label_id, "label_id")
        _require_non_empty(payload.name, "name")
        await self._transport.request(
            "PUT",
            f"{_MESSAGE_LABELS_PATH}/{label_id}",
            json=payload.model_dump(mode="json", by_alias=True, exclude_none=True),
        )

    async def delete_message_label(self, label_id: int) -> None:
        """Удалить метку сообщения.

        Args:
            label_id: идентификатор метки.

        Raises:
            ConfigurationError: неверный `label_id`.
            ApiError: ошибка платформы.
        """
        validate_positive_id(label_id, "label_id")
        await self._transport.request("DELETE", f"{_MESSAGE_LABELS_PATH}/{label_id}")

    async def list_experiments(self, project_short_name: str) -> list[ScenarioExperiment]:
        """Получить эксперименты проекта.

        Args:
            project_short_name: short name проекта.

        Returns:
            Список экспериментов.

        Raises:
            ConfigurationError: пустой `project_short_name`.
            ModelDecodeError: ответ не соответствует модели.
            ApiError: ошибка платформы.
        """
        project = _require_non_empty(project_short_name, "project_short_name")
        data = await self._transport.request_json(
            "GET", _EXPERIMENTS_PATH, params={"projectShortName": project}
        )
        return parse_list_into(ScenarioExperiment, data)

    async def create_experiment(
        self, project_short_name: str, payload: ScenarioExperimentCreate
    ) -> ScenarioExperiment:
        """Создать эксперимент в проекте.

        Args:
            project_short_name: short name проекта.
            payload: ключ, описание и ветки эксперимента.

        Returns:
            Созданный эксперимент.

        Raises:
            ConfigurationError: пустые или небезопасные ключи.
            ModelDecodeError: ответ не соответствует модели.
            ApiError: ошибка платформы.
        """
        project = _require_non_empty(project_short_name, "project_short_name")
        _validate_identifier(payload.key, "key")
        for branch in payload.branches:
            _validate_identifier(branch.key, "key")
        data = await self._transport.request_json(
            "POST",
            _EXPERIMENTS_PATH,
            params={"projectShortName": project},
            json=payload.model_dump(mode="json", by_alias=True, exclude_none=True),
        )
        return parse_into(ScenarioExperiment, data)

    async def stop_experiment(self, project_short_name: str, experiment_key: str) -> None:
        """Остановить эксперимент.

        Args:
            project_short_name: short name проекта.
            experiment_key: ключ эксперимента.

        Raises:
            ConfigurationError: пустые или небезопасные параметры.
            ApiError: ошибка платформы.
        """
        project = _require_non_empty(project_short_name, "project_short_name")
        key = _validate_identifier(experiment_key, "experiment_key")
        await self._transport.request(
            "POST",
            f"{_EXPERIMENTS_PATH}/stop",
            params={"projectShortName": project, "experimentKey": key},
        )

    async def delete_experiment(self, project_short_name: str, experiment_key: str) -> None:
        """Удалить эксперимент.

        Args:
            project_short_name: short name проекта.
            experiment_key: ключ эксперимента.

        Raises:
            ConfigurationError: пустые или небезопасные параметры.
            ApiError: ошибка платформы.
        """
        project = _require_non_empty(project_short_name, "project_short_name")
        key = _validate_identifier(experiment_key, "experiment_key")
        await self._transport.request(
            "DELETE",
            _EXPERIMENTS_PATH,
            params={"projectShortName": project, "experimentKey": key},
        )

    async def count_experiment_sessions(
        self, project_short_name: str
    ) -> list[ExperimentJoinedSessions]:
        """Получить количество сессий, вошедших в эксперименты проекта.

        Args:
            project_short_name: short name проекта.

        Returns:
            Список ключей экспериментов с количеством сессий.

        Raises:
            ConfigurationError: пустой `project_short_name`.
            ModelDecodeError: ответ не соответствует модели.
            ApiError: ошибка платформы.
        """
        project = _require_non_empty(project_short_name, "project_short_name")
        data = await self._transport.request_json(
            "GET",
            f"{_EXPERIMENTS_PATH}/count-sessions",
            params={"projectShortName": project},
        )
        return parse_list_into(ExperimentJoinedSessions, data)

    @staticmethod
    def _task_segment(task_id: str) -> str:
        value = _require_non_empty(task_id, "task_id")
        return validate_path_segment(value, "task_id")

    @staticmethod
    def _counter_to_int(value: float, field: str) -> int:
        number = float(value)
        if not math.isfinite(number) or number < 0 or not number.is_integer():
            raise ReportPlatformError(f"Платформа вернула некорректный счётчик сессий: {field}")
        return int(number)
