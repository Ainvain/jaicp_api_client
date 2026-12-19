"""Тесты ReporterService: создание отчётов, ожидание и задачи."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

import httpx
import pytest

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import (
    ConfigurationError,
    ModelDecodeError,
    ReportGenerationError,
    ReportPlatformError,
    ReportTimeoutError,
    ResponseDecodeError,
)
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.reporter import (
    DailyReportRequest,
    ReportHandle,
    ReportRequest,
    ReportSettings,
    ReportTask,
    TextFilter,
)
from jaicp_api_client.services.reporter import ReporterService

BASE = "https://jaicp.example"
REPORTS_PATH = "/api/v1/reporter/reports"
SESSIONS_REPORT_PATH = "/api/v1/async/reporter/reports/sessions"
MESSAGES_REPORT_PATH = "/api/v1/async/reporter/reports/messages"
CLIENTS_REPORT_PATH = "/api/v1/async/reporter/reports/clients"
DAILY_REPORT_PATH = "/api/v1/async/reporter/reports/daily"
EVENTS_PATH = "/api/v1/async/events"

TASK_PAYLOAD: dict[str, Any] = {
    "taskId": "task-1",
    "accountId": 1001,
    "creationTime": 1797686588387,
    "status": "COMPLETED",
    "reportType": "SESSIONS",
    "settings": {"fileType": "CSV"},
    "projectShortName": "demo",
    "writeCount": 1,
    "totalCount": 2,
    "fileName": "sessions_2026-12-19_2026-12-19",
    "isAdminReport": False,
    "launchCount": 1,
}

DETAIL_PAYLOAD: dict[str, Any] = {
    **TASK_PAYLOAD,
    "creationTime": "2026-12-19T13:22:47.944Z",
    "fileUrl": "/api/reporter/accounts/1001/reports/tasks/task-1/download",
}


class Clock:
    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.now

    async def sleep(self, delay: float) -> None:
        self.sleeps.append(delay)
        self.now += delay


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


def _make(
    handler: Any, clock: Clock | None = None
) -> tuple[ReporterService, httpx.AsyncClient, Api]:
    api = Api(handler)
    config = JaicpConfig(base_url=BASE, max_retries=0)
    client = httpx.AsyncClient(transport=httpx.MockTransport(api), base_url=BASE)
    transport = HttpTransport(base_url=BASE, config=config, client=client)
    if clock is None:
        return ReporterService(transport), client, api
    return (
        ReporterService(transport, sleep=clock.sleep, monotonic=clock.monotonic),
        client,
        api,
    )


def _body(request: httpx.Request) -> Any:
    return json.loads(request.content)


def _event(
    *,
    request_id: str = "req-1",
    payload: Any = TASK_PAYLOAD,
    is_ok: bool = True,
    error: Any = None,
) -> dict[str, Any]:
    return {
        "isOk": is_ok,
        "requestId": request_id,
        "requestTime": "2026-12-19 13:23:08.315",
        "responseTime": "2026-12-19 13:23:08.383",
        "payload": payload,
        "error": error,
    }


class EventsHandler:
    def __init__(self, responses: list[list[dict[str, Any]]]) -> None:
        self._responses = responses
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> Any:
        self.requests.append(request)
        items = self._responses.pop(0) if self._responses else []
        return {"response": items}


def _report_request() -> ReportRequest:
    return ReportRequest(
        filters=[TextFilter(key="COMMENT_TEXT", values=["x"])],
        settings=ReportSettings(file_type="CSV"),
    )


async def test_create_sessions_report_posts_request_and_reads_header() -> None:
    service, client, api = _make(lambda _: httpx.Response(200, headers={"Z-Request-id": "req-1"}))
    async with client:
        handle = await service.create_sessions_report(_report_request(), project_short_name="demo")
    assert handle == ReportHandle(request_id="req-1")
    request = api.requests[0]
    assert request.method == "POST"
    assert request.url.path == SESSIONS_REPORT_PATH
    assert request.url.params["projectShortName"] == "demo"
    body = _body(request)
    assert body["filters"] == [
        {
            "key": "COMMENT_TEXT",
            "type": "TEXT",
            "values": ["x"],
            "comparisonType": "NOT_IMPORTANT",
            "isCaseSensitive": False,
        }
    ]
    assert body["settings"]["fileType"] == "CSV"
    assert body["settings"]["withHeader"] is True
    assert body["settings"]["delimiter"] == ","


async def test_create_messages_and_clients_reports_use_their_paths() -> None:
    service, client, api = _make(lambda _: httpx.Response(200, headers={"Z-Request-id": "req-1"}))
    async with client:
        await service.create_messages_report(_report_request())
        await service.create_clients_report(_report_request())
    assert api.requests[0].url.path == MESSAGES_REPORT_PATH
    assert "projectShortName" not in api.requests[0].url.params
    assert api.requests[1].url.path == CLIENTS_REPORT_PATH
    assert "projectShortName" not in api.requests[1].url.params


async def test_create_daily_report_posts_date_and_settings_without_project() -> None:
    service, client, api = _make(lambda _: httpx.Response(200, headers={"Z-Request-id": "req-1"}))
    request = DailyReportRequest(date=date(2026, 12, 19), settings=ReportSettings(file_type="XLSX"))
    async with client:
        handle = await service.create_daily_report(request)
    assert handle.request_id == "req-1"
    sent = api.requests[0]
    assert sent.method == "POST"
    assert sent.url.path == DAILY_REPORT_PATH
    assert "projectShortName" not in sent.url.params
    assert _body(sent) == {
        "date": "2026-12-19",
        "settings": {"fileType": "XLSX", "withHeader": True, "delimiter": ","},
    }


@pytest.mark.parametrize("headers", [{}, {"Z-Request-id": ""}, {"Z-Request-id": "   "}])
async def test_create_report_missing_request_id_raises_decode_error(
    headers: dict[str, str],
) -> None:
    service, client, _ = _make(lambda _: httpx.Response(200, headers=headers))
    async with client:
        with pytest.raises(ResponseDecodeError) as info:
            await service.create_sessions_report(_report_request())
    assert info.value.method == "POST"
    assert info.value.url == SESSIONS_REPORT_PATH


@pytest.mark.parametrize("project", ["", "   ", " demo", "demo "])
async def test_create_report_rejects_bad_project_name(project: str) -> None:
    service, client, api = _make(lambda _: httpx.Response(200))
    async with client:
        with pytest.raises(ConfigurationError):
            await service.create_sessions_report(_report_request(), project_short_name=project)
    assert api.requests == []


async def test_list_tasks_gets_and_parses_tasks() -> None:
    service, client, api = _make(lambda _: {"tasks": [DETAIL_PAYLOAD]})
    async with client:
        tasks = await service.list_tasks()
    assert [task.task_id for task in tasks] == ["task-1"]
    request = api.requests[0]
    assert request.method == "GET"
    assert request.url.path == REPORTS_PATH


async def test_get_task_gets_task_by_id() -> None:
    service, client, api = _make(lambda _: DETAIL_PAYLOAD)
    async with client:
        task = await service.get_task("task-1")
    assert isinstance(task, ReportTask)
    assert task.file_url == "/api/reporter/accounts/1001/reports/tasks/task-1/download"
    request = api.requests[0]
    assert request.method == "GET"
    assert request.url.path == f"{REPORTS_PATH}/tasks/task-1"


@pytest.mark.parametrize("task_id", ["", "   ", "a/b", "..", "a\\b"])
async def test_get_task_rejects_bad_task_id(task_id: str) -> None:
    service, client, api = _make(lambda _: DETAIL_PAYLOAD)
    async with client:
        with pytest.raises(ConfigurationError):
            await service.get_task(task_id)
    assert api.requests == []


async def test_delete_task_and_delete_completed_tasks() -> None:
    service, client, api = _make(lambda _: httpx.Response(200, json={}))
    async with client:
        await service.delete_task("task-1")
        await service.delete_completed_tasks()
    assert api.requests[0].method == "DELETE"
    assert api.requests[0].url.path == f"{REPORTS_PATH}/tasks/task-1"
    assert api.requests[1].method == "DELETE"
    assert api.requests[1].url.path == REPORTS_PATH


async def test_wait_for_report_polls_async_events_and_ignores_other_requests() -> None:
    clock = Clock()
    events = EventsHandler(
        [
            [],
            [_event(request_id="other", payload={}), _event()],
        ]
    )
    service, client, _ = _make(
        lambda request: events(request) if request.url.path == EVENTS_PATH else httpx.Response(200),
        clock,
    )
    async with client:
        task = await service.wait_for_report("req-1", timeout=10.0, poll_interval=1.0)
    assert task.task_id == "task-1"
    assert task.status == "COMPLETED"
    assert len(events.requests) == 2
    for request in events.requests:
        assert request.url.params["requestId"] == "req-1"
        assert int(request.url.params["timeout"]) >= 1
    assert clock.sleeps


@pytest.mark.parametrize("status", ["CREATED", "STARTED"])
async def test_wait_for_report_continues_on_nonterminal_status(status: str) -> None:
    clock = Clock()
    nonterminal = {**TASK_PAYLOAD, "status": status}
    events = EventsHandler(
        [
            [_event(payload=nonterminal)],
            [_event(payload={**TASK_PAYLOAD, "status": "COMPLETED"})],
        ]
    )
    service, client, _ = _make(
        lambda request: events(request) if request.url.path == EVENTS_PATH else httpx.Response(200),
        clock,
    )
    async with client:
        task = await service.wait_for_report("req-1", timeout=10.0, poll_interval=0.5)
    assert task.status == "COMPLETED"
    assert len(events.requests) == 2


@pytest.mark.parametrize("status", ["FAILED", "STOPPED", "DELETED"])
async def test_wait_for_report_raises_generation_error_on_error_status(
    status: str,
) -> None:
    events = EventsHandler([[_event(payload={**TASK_PAYLOAD, "status": status})]])
    service, client, _ = _make(
        lambda request: events(request) if request.url.path == EVENTS_PATH else httpx.Response(200)
    )
    async with client:
        with pytest.raises(ReportGenerationError) as info:
            await service.wait_for_report("req-1", timeout=10.0, poll_interval=0.5)
    assert info.value.request_id == "req-1"
    assert info.value.task_id == "task-1"
    assert info.value.status == status


@pytest.mark.parametrize(
    ("is_ok", "error", "code"),
    [
        (False, None, None),
        (True, {"error": "reporter.failed", "message": "raw-error-message"}, "reporter.failed"),
        (True, "raw-error-message", None),
    ],
)
async def test_wait_for_report_raises_platform_error_on_event_error(
    is_ok: bool, error: Any, code: str | None
) -> None:
    events = EventsHandler([[_event(is_ok=is_ok, error=error)]])
    service, client, _ = _make(
        lambda request: events(request) if request.url.path == EVENTS_PATH else httpx.Response(200)
    )
    async with client:
        with pytest.raises(ReportPlatformError) as info:
            await service.wait_for_report("req-1", timeout=10.0, poll_interval=0.5)
    assert info.value.error_code == code
    assert "raw-error-message" not in str(info.value)
    assert "raw-error-message" not in repr(info.value)


@pytest.mark.parametrize("payload", [None, ["not", "dict"], "text"])
async def test_wait_for_report_rejects_non_dict_payload(payload: Any) -> None:
    events = EventsHandler([[_event(payload=payload)]])
    service, client, _ = _make(
        lambda request: events(request) if request.url.path == EVENTS_PATH else httpx.Response(200)
    )
    async with client:
        with pytest.raises(ReportPlatformError):
            await service.wait_for_report("req-1", timeout=10.0, poll_interval=0.5)


@pytest.mark.parametrize("payload", [{}, {"taskId": "task-1"}])
async def test_wait_for_report_invalid_payload_raises_model_decode_error(
    payload: dict[str, Any],
) -> None:
    events = EventsHandler([[_event(payload=payload)]])
    service, client, _ = _make(
        lambda request: events(request) if request.url.path == EVENTS_PATH else httpx.Response(200)
    )
    async with client:
        with pytest.raises(ModelDecodeError):
            await service.wait_for_report("req-1", timeout=10.0, poll_interval=0.5)


async def test_wait_for_report_unknown_status_raises_platform_error() -> None:
    events = EventsHandler([[_event(payload={**TASK_PAYLOAD, "status": "WEIRD"})]])
    service, client, _ = _make(
        lambda request: events(request) if request.url.path == EVENTS_PATH else httpx.Response(200)
    )
    async with client:
        with pytest.raises(ReportPlatformError):
            await service.wait_for_report("req-1", timeout=10.0, poll_interval=0.5)


async def test_wait_for_report_timeout_raises_timeout_error() -> None:
    clock = Clock()
    events = EventsHandler([])
    service, client, _ = _make(
        lambda request: events(request) if request.url.path == EVENTS_PATH else httpx.Response(200),
        clock,
    )
    async with client:
        with pytest.raises(ReportTimeoutError) as info:
            await service.wait_for_report("req-1", timeout=1.0, poll_interval=0.5)
    assert info.value.request_id == "req-1"
    assert info.value.timeout == 1.0
    assert len(events.requests) >= 2


@pytest.mark.parametrize(
    "kwargs",
    [
        {"timeout": 0},
        {"timeout": -1},
        {"timeout": True},
        {"timeout": float("nan")},
        {"timeout": float("inf")},
        {"poll_interval": 0},
        {"poll_interval": False},
        {"poll_interval": float("inf")},
    ],
)
async def test_wait_for_report_validates_seconds(kwargs: dict[str, Any]) -> None:
    service, client, api = _make(lambda _: {})
    async with client:
        with pytest.raises(ConfigurationError):
            await service.wait_for_report("req-1", **kwargs)
    assert api.requests == []


@pytest.mark.parametrize("request_id", ["", "   ", " req-1", "req-1 "])
async def test_wait_for_report_rejects_bad_request_id(request_id: str) -> None:
    service, client, api = _make(lambda _: {})
    async with client:
        with pytest.raises(ConfigurationError):
            await service.wait_for_report(request_id)
    assert api.requests == []
