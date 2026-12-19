"""Тесты ReporterService: справочники, выборки, статистика и автоматизация."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from typing import Any

import httpx
import pytest

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import (
    ConfigurationError,
    ReportPlatformError,
)
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.reporter import (
    AnalyticsFilter,
    AutomationReport,
    CheckboxFilter,
    ClientsPage,
    CompositeFilter,
    CompositeOption,
    CustomFieldsInResponseFilter,
    DateTimeRangeFilter,
    FilterOption,
    IntervalFilterOptions,
    MessagesPage,
    NumericRangeFilter,
    RadioFilter,
    SessionsPage,
    StatsSeries,
    TextFilter,
    TreeFilter,
)
from jaicp_api_client.services.reporter import ReporterService

BASE = "https://jaicp.example"
FILTERS_PATH = "/api/v1/reporter/filters"
FILTER_OPTIONS_PATH = "/api/v1/reporter/filter-options"
INTERVAL_OPTIONS_PATH = "/api/v1/reporter/interval-filter-options"
SESSIONS_PATH = "/api/v1/reporter/sessions/filter"
MESSAGES_PATH = "/api/v1/reporter/messages/filter"
CLIENTS_PATH = "/api/v1/reporter/clients/filter"
SESSION_STATS_PATH = "/api/v1/reporter/stats/sessions/with-advanced-filters"
MESSAGE_STATS_PATH = "/api/v1/reporter/stats/messages/with-advanced-filters"
UNIQUE_CLIENTS_PATH = "/api/v1/reporter/stats/unique-clients"
SWITCHED_PATH = "/api/v1/reporter/stats/switched-sessions"

PAGE = {"pageNum": 0, "pageSize": 20, "totalCount": 0}
STATS = {"stats": [{"ts": 1, "value": 2.0}], "totalCount": 5.0, "filterSetId": "fs"}


class Api:
    def __init__(self, handler: Any) -> None:
        self.requests: list[httpx.Request] = []
        self._handler = handler

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        result = self._handler(request)
        if isinstance(result, httpx.Response):
            result.request = request
            return result
        return httpx.Response(200, json=result)


def _make(handler: Any) -> tuple[ReporterService, httpx.AsyncClient, Api]:
    api = Api(handler)
    config = JaicpConfig(base_url=BASE, max_retries=0)
    client = httpx.AsyncClient(transport=httpx.MockTransport(api), base_url=BASE)
    transport = HttpTransport(base_url=BASE, config=config, client=client)
    return ReporterService(transport), client, api


def _body(request: httpx.Request) -> Any:
    return json.loads(request.content)


def _filters(request: httpx.Request) -> list[dict[str, Any]]:
    return _body(request)["filters"]


async def test_list_filters_sends_section_and_parses_list() -> None:
    service, client, api = _make(
        lambda _: [{"key": "MESSAGE_TIME", "type": "DATE_TIME_RANGE", "label": "time"}]
    )
    async with client:
        result = await service.list_filters("SESSIONS")
    assert len(result) == 1
    assert result[0].key == "MESSAGE_TIME"
    request = api.requests[0]
    assert request.method == "GET"
    assert request.url.path == FILTERS_PATH
    assert request.url.params["analyticsSection"] == "SESSIONS"


@pytest.mark.parametrize("section", ["", "   ", " SESSIONS", "SESSIONS "])
async def test_list_filters_rejects_empty_section(section: str) -> None:
    service, client, api = _make(lambda _: [])
    async with client:
        with pytest.raises(ConfigurationError):
            await service.list_filters(section)
    assert api.requests == []


async def test_filter_options_passes_pagination_and_filters() -> None:
    options = [{"value": "v", "label": "L", "isSelected": False, "frequency": 3}]
    service, client, api = _make(lambda _: options)
    flt = DateTimeRangeFilter(
        key="MESSAGE_TIME",
        from_=datetime(2026, 1, 2, 3, 4, 5, 123456, tzinfo=UTC),
        to=datetime(2026, 1, 2, 5, 4, 5, tzinfo=UTC),
    )
    async with client:
        result = await service.filter_options(
            "CHANNEL_NAME", "SESSIONS", filters=[flt], page=0, size=5
        )
    assert isinstance(result[0], FilterOption)
    request = api.requests[0]
    assert request.method == "POST"
    assert request.url.path == FILTER_OPTIONS_PATH
    assert request.url.params["filterKey"] == "CHANNEL_NAME"
    assert request.url.params["analyticsSection"] == "SESSIONS"
    assert request.url.params["page"] == "0"
    assert request.url.params["size"] == "5"
    assert _filters(request) == [
        {
            "key": "MESSAGE_TIME",
            "type": "DATE_TIME_RANGE",
            "from": "2026-01-02T03:04:05.123Z",
            "to": "2026-01-02T05:04:05.000Z",
        }
    ]


async def test_filter_options_omits_optional_pagination_and_accepts_empty_filters() -> None:
    service, client, api = _make(lambda _: [])
    async with client:
        await service.filter_options("CHANNEL_NAME", "SESSIONS")
    request = api.requests[0]
    assert "page" not in request.url.params
    assert "size" not in request.url.params
    assert _body(request) == {"filters": []}


@pytest.mark.parametrize(
    "kwargs",
    [
        {"page": -1},
        {"size": 0},
        {"page": True},
        {"size": False},
    ],
)
async def test_filter_options_rejects_invalid_pagination(kwargs: dict[str, Any]) -> None:
    service, client, api = _make(lambda _: [])
    async with client:
        with pytest.raises(ConfigurationError):
            await service.filter_options("CHANNEL_NAME", "SESSIONS", **kwargs)
    assert api.requests == []


async def test_interval_filter_options_posts_filters_and_parses_interval() -> None:
    service, client, api = _make(lambda _: {"minValue": 0.0, "maxValue": 12.0})
    flt = NumericRangeFilter(key="MESSAGE_COUNT", from_=1, to=10)
    async with client:
        result = await service.interval_filter_options("MESSAGE_COUNT", "SESSIONS", filters=[flt])
    assert isinstance(result, IntervalFilterOptions)
    assert result.min_value == 0.0 and result.max_value == 12.0
    request = api.requests[0]
    assert request.method == "POST"
    assert request.url.path == INTERVAL_OPTIONS_PATH
    assert request.url.params["filterKey"] == "MESSAGE_COUNT"
    assert request.url.params["analyticsSection"] == "SESSIONS"
    assert _filters(request) == [
        {"key": "MESSAGE_COUNT", "type": "NUMERIC_RANGE", "from": 1, "to": 10}
    ]


async def test_sessions_passes_query_flags_and_filters() -> None:
    service, client, api = _make(lambda _: {"paging": PAGE, "sessions": [], "filterSetId": "fs"})
    filters: list[AnalyticsFilter] = [
        CheckboxFilter(key="SESSION_LABELS", options=[], comparison_type="NOT_EXISTS"),
        RadioFilter(key="AUTOMATION_STATUS", option="YES"),
    ]
    async with client:
        page = await service.sessions(
            filters,
            project_short_name="demo",
            page=1,
            size=10,
            need_labels=True,
            need_session_data=False,
        )
    assert isinstance(page, SessionsPage)
    assert page.paging.total_count == 0
    request = api.requests[0]
    assert request.method == "POST"
    assert request.url.path == SESSIONS_PATH
    assert request.url.params["projectShortName"] == "demo"
    assert request.url.params["page"] == "1"
    assert request.url.params["size"] == "10"
    assert request.url.params["needToReturnSessionLabels"] == "true"
    assert request.url.params["needToReturnSessionData"] == "false"
    assert _filters(request) == [
        {
            "key": "SESSION_LABELS",
            "type": "CHECKBOX",
            "options": [],
            "comparisonType": "NOT_EXISTS",
        },
        {"key": "AUTOMATION_STATUS", "type": "RADIO", "option": "YES"},
    ]


async def test_sessions_defaults_and_empty_filters() -> None:
    service, client, api = _make(lambda _: {"paging": PAGE, "sessions": []})
    async with client:
        await service.sessions()
    request = api.requests[0]
    assert "projectShortName" not in request.url.params
    assert request.url.params["page"] == "0"
    assert request.url.params["size"] == "20"
    assert request.url.params["needToReturnSessionLabels"] == "false"
    assert request.url.params["needToReturnSessionData"] == "false"
    assert _body(request) == {"filters": []}


@pytest.mark.parametrize("name", ["", "   ", " demo", "demo "])
async def test_sessions_rejects_empty_project_name(name: str) -> None:
    service, client, api = _make(lambda _: {})
    async with client:
        with pytest.raises(ConfigurationError):
            await service.sessions(project_short_name=name)
    assert api.requests == []


@pytest.mark.parametrize(
    "kwargs",
    [
        {"page": -1},
        {"size": 0},
        {"page": True},
        {"size": False},
        {"need_labels": "yes"},
        {"need_session_data": 1},
    ],
)
async def test_sessions_rejects_invalid_options(kwargs: dict[str, Any]) -> None:
    service, client, api = _make(lambda _: {})
    async with client:
        with pytest.raises(ConfigurationError):
            await service.sessions(**kwargs)
    assert api.requests == []


async def test_messages_and_clients_post_to_their_paths() -> None:
    def handler(request: httpx.Request) -> Any:
        if request.url.path == MESSAGES_PATH:
            return {"paging": PAGE, "messages": [], "filterSetId": "m"}
        return {"paging": PAGE, "clients": [], "filterSetId": "c"}

    service, client, api = _make(handler)
    async with client:
        messages = await service.messages(project_short_name="demo", page=0, size=5)
        clients = await service.clients(project_short_name="demo", page=0, size=5)
    assert isinstance(messages, MessagesPage)
    assert isinstance(clients, ClientsPage)
    assert api.requests[0].url.path == MESSAGES_PATH
    assert api.requests[0].url.params["projectShortName"] == "demo"
    assert api.requests[0].url.params["page"] == "0"
    assert api.requests[0].url.params["size"] == "5"
    assert _body(api.requests[0]) == {"filters": []}
    assert api.requests[1].url.path == CLIENTS_PATH
    assert api.requests[1].url.params["projectShortName"] == "demo"
    assert api.requests[1].url.params["page"] == "0"
    assert api.requests[1].url.params["size"] == "5"
    assert _body(api.requests[1]) == {"filters": []}


async def test_messages_and_clients_omit_project_when_none() -> None:
    def handler(request: httpx.Request) -> Any:
        if request.url.path == MESSAGES_PATH:
            return {"paging": PAGE, "messages": []}
        return {"paging": PAGE, "clients": []}

    service, client, api = _make(handler)
    async with client:
        await service.messages()
        await service.clients()
    assert "projectShortName" not in api.requests[0].url.params
    assert "projectShortName" not in api.requests[1].url.params


@pytest.mark.parametrize(
    "flt",
    [
        RadioFilter(key="AUTOMATION_STATUS", option="NOT_IMPORTANT"),
        RadioFilter(key="TRANSFER_TO_OPERATOR", option="BAD"),
    ],
)
async def test_known_radio_filters_validate_options_before_request(flt: RadioFilter) -> None:
    service, client, api = _make(lambda _: {})
    async with client:
        with pytest.raises(ConfigurationError):
            await service.sessions([flt])
    assert api.requests == []


@pytest.mark.parametrize(
    "flt",
    [
        TextFilter(key="   ", values=["x"]),
        RadioFilter(key=" AUTOMATION_STATUS ", option="NOT_IMPORTANT"),
    ],
)
async def test_filter_keys_reject_edge_whitespace_before_request(flt: AnalyticsFilter) -> None:
    service, client, api = _make(lambda _: {})
    async with client:
        with pytest.raises(ConfigurationError):
            await service.sessions([flt])
    assert api.requests == []


@pytest.mark.parametrize(
    "flt",
    [
        TextFilter(key="COMMENT_TEXT", values=["x"]),
        CheckboxFilter(key="SESSION_LABELS", options=[], comparison_type="NOT_EXISTS"),
        TreeFilter(key="NLP_STATE", options=[], comparison_type="NOT_EXISTS"),
        CustomFieldsInResponseFilter(response_data_json_paths=["$.x"]),
        CompositeFilter(
            key="COMMENT_TEXT",
            options=[CompositeOption(key="comment", comparison_option="NOT_IMPORTANT")],
        ),
    ],
)
async def test_supported_filter_types_are_serialized(flt: AnalyticsFilter) -> None:
    service, client, api = _make(lambda _: {"paging": PAGE, "sessions": []})
    async with client:
        await service.sessions([flt])
    sent = _filters(api.requests[0])
    assert len(sent) == 1
    assert sent[0]["type"] == flt.type


async def test_session_stats_passes_query_and_parses_series() -> None:
    service, client, api = _make(lambda _: STATS)
    flt = TextFilter(key="MESSAGE_TEXT", values=["hello"])
    async with client:
        result = await service.session_stats(
            [flt], project_short_name="demo", interval_type="DAY", step=2, timezone=180
        )
    assert isinstance(result, StatsSeries)
    assert result.total_count == 5.0
    request = api.requests[0]
    assert request.method == "POST"
    assert request.url.path == SESSION_STATS_PATH
    assert request.url.params["projectShortName"] == "demo"
    assert request.url.params["intervalType"] == "DAY"
    assert request.url.params["step"] == "2"
    assert request.url.params["timezone"] == "180"
    assert _body(request)["filters"][0]["key"] == "MESSAGE_TEXT"


async def test_message_stats_uses_message_path_and_defaults() -> None:
    service, client, api = _make(lambda _: STATS)
    async with client:
        result = await service.message_stats()
    assert result.total_count == 5.0
    request = api.requests[0]
    assert request.url.path == MESSAGE_STATS_PATH
    assert "projectShortName" not in request.url.params
    assert "intervalType" not in request.url.params
    assert "step" not in request.url.params
    assert "timezone" not in request.url.params
    assert _body(request) == {"filters": []}


@pytest.mark.parametrize(
    "kwargs",
    [
        {"interval_type": "BAD"},
        {"step": 0},
        {"step": -1},
        {"step": True},
        {"timezone": False},
    ],
)
async def test_stats_validate_query_parameters(kwargs: dict[str, Any]) -> None:
    service, client, api = _make(lambda _: STATS)
    async with client:
        with pytest.raises(ConfigurationError):
            await service.session_stats(**kwargs)
    assert api.requests == []


async def test_unique_clients_sends_project_and_parses_list() -> None:
    service, client, api = _make(lambda _: [{"projectShortName": "demo", "totalCount": 3}])
    async with client:
        result = await service.unique_clients(project_short_name="demo")
    assert result[0].project_short_name == "demo"
    assert result[0].total_count == 3
    request = api.requests[0]
    assert request.method == "GET"
    assert request.url.path == UNIQUE_CLIENTS_PATH
    assert request.url.params["projectShortName"] == "demo"


async def test_switched_sessions_passes_repeated_bot_ids_and_optional_params() -> None:
    service, client, api = _make(lambda _: STATS)
    async with client:
        result = await service.switched_sessions(
            date(2026, 12, 18),
            date(2026, 12, 19),
            "SWITCH",
            text_for_transfer="agent",
            project_short_name="demo",
            bot_ids=["b1", "b2"],
            timezone=180,
        )
    assert result.total_count == 5.0
    request = api.requests[0]
    assert request.method == "GET"
    assert request.url.path == SWITCHED_PATH
    assert request.url.params["dateFrom"] == "2026-12-18"
    assert request.url.params["dateTo"] == "2026-12-19"
    assert request.url.params["transferToOperatorMethod"] == "SWITCH"
    assert request.url.params["textForTransfer"] == "agent"
    assert request.url.params["projectShortName"] == "demo"
    assert request.url.params["timezone"] == "180"
    assert request.url.params.get_list("botIds") == ["b1", "b2"]


@pytest.mark.parametrize("method", ["", "BAD", "switch"])
async def test_switched_sessions_rejects_bad_method(method: str) -> None:
    service, client, api = _make(lambda _: STATS)
    async with client:
        with pytest.raises(ConfigurationError):
            await service.switched_sessions(date(2026, 12, 18), date(2026, 12, 19), method)
    assert api.requests == []


async def test_switched_sessions_rejects_reversed_dates() -> None:
    service, client, api = _make(lambda _: STATS)
    async with client:
        with pytest.raises(ConfigurationError):
            await service.switched_sessions(date(2026, 12, 19), date(2026, 12, 18), "SWITCH")
    assert api.requests == []


async def test_automation_report_computes_share_and_passes_filters_to_both_requests() -> None:
    def handler(request: httpx.Request) -> Any:
        filters = _filters(request)
        transfer = next(f for f in filters if f["key"] == "TRANSFER_TO_OPERATOR")
        total = 10.0 if transfer["option"] == "ANY" else 8.0
        return {"stats": [], "totalCount": total, "filterSetId": "fs"}

    service, client, api = _make(handler)
    extra = TextFilter(key="COMMENT_TEXT", values=["x"], is_case_sensitive=False)
    async with client:
        result = await service.automation_report(
            datetime(2026, 1, 2, 3, 4, 5, 123000),
            datetime(2026, 1, 3, 0, 0, tzinfo=UTC),
            project_short_name="demo",
            filters=[extra],
        )
    assert isinstance(result, AutomationReport)
    assert result.total_sessions == 10
    assert result.without_transfer_sessions == 8
    assert result.transferred_sessions == 2
    assert result.share == pytest.approx(0.8)
    assert len(api.requests) == 2
    for request in api.requests:
        assert request.url.path == SESSION_STATS_PATH
        assert request.url.params["projectShortName"] == "demo"
        filters = _filters(request)
        assert any(f["key"] == "COMMENT_TEXT" and f["values"] == ["x"] for f in filters)
        message_time = next(f for f in filters if f["key"] == "MESSAGE_TIME")
        assert message_time["from"] == "2026-01-02T03:04:05.123Z"
        assert message_time["to"] == "2026-01-03T00:00:00.000Z"
    options = [
        next(f for f in _filters(r) if f["key"] == "TRANSFER_TO_OPERATOR")["option"]
        for r in api.requests
    ]
    assert options == ["ANY", "WITHOUT_TRANSFER"]


async def test_automation_report_zero_total_has_none_share() -> None:
    service, client, _ = _make(lambda request: {"stats": [], "totalCount": 0.0})
    async with client:
        result = await service.automation_report(datetime(2026, 1, 2), datetime(2026, 1, 3))
    assert result.total_sessions == 0
    assert result.without_transfer_sessions == 0
    assert result.transferred_sessions == 0
    assert result.share is None


async def test_automation_report_clamps_when_without_exceeds_total() -> None:
    def handler(request: httpx.Request) -> Any:
        transfer = next(f for f in _filters(request) if f["key"] == "TRANSFER_TO_OPERATOR")[
            "option"
        ]
        return {"stats": [], "totalCount": 10.0 if transfer == "ANY" else 12.0}

    service, client, _ = _make(handler)
    async with client:
        result = await service.automation_report(datetime(2026, 1, 2), datetime(2026, 1, 3))
    assert result.total_sessions == 10
    assert result.without_transfer_sessions == 12
    assert result.transferred_sessions == 0
    assert result.share == 1.0


@pytest.mark.parametrize("bad_total", [1.5, -1.0, float("nan"), float("inf")])
async def test_automation_report_rejects_invalid_counters(bad_total: float) -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        raw = {"stats": [], "totalCount": bad_total}
        return httpx.Response(
            200, content=json.dumps(raw).encode(), headers={"content-type": "application/json"}
        )

    service, client, _ = _make(handler)
    async with client:
        with pytest.raises(ReportPlatformError):
            await service.automation_report(datetime(2026, 1, 2), datetime(2026, 1, 3))


async def test_automation_report_rejects_invalid_second_counter() -> None:
    calls = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        total = 10.0 if calls == 1 else 1.5
        raw = {"stats": [], "totalCount": total}
        return httpx.Response(
            200, content=json.dumps(raw).encode(), headers={"content-type": "application/json"}
        )

    service, client, _ = _make(handler)
    async with client:
        with pytest.raises(ReportPlatformError):
            await service.automation_report(datetime(2026, 1, 2), datetime(2026, 1, 3))


@pytest.mark.parametrize(
    "filters",
    [
        [
            DateTimeRangeFilter(
                key="MESSAGE_TIME", from_=datetime(2026, 1, 2), to=datetime(2026, 1, 3)
            )
        ],
        [RadioFilter(key="TRANSFER_TO_OPERATOR", option="NO")],
        [
            TextFilter(key="COMMENT_TEXT", values=["a"]),
            TextFilter(key="COMMENT_TEXT", values=["b"]),
        ],
    ],
)
async def test_automation_report_rejects_forbidden_or_duplicate_filters(
    filters: list[AnalyticsFilter],
) -> None:
    service, client, api = _make(lambda _: STATS)
    async with client:
        with pytest.raises(ConfigurationError):
            await service.automation_report(
                datetime(2026, 1, 2), datetime(2026, 1, 3), filters=filters
            )
    assert api.requests == []


async def test_automation_report_rejects_reversed_period() -> None:
    service, client, api = _make(lambda _: STATS)
    async with client:
        with pytest.raises(ConfigurationError):
            await service.automation_report(datetime(2026, 1, 3), datetime(2026, 1, 2))
    assert api.requests == []
