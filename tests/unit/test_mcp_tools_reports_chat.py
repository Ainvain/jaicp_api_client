"""Проверки MCP-инструментов отчётов и Chat API."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

pytest.importorskip("mcp")

from mcp.shared.memory import create_connected_server_and_client_session
from mcp_server.clients import DefaultClientFactory
from mcp_server.config import MCPSettings
from mcp_server.server import create_server

from jaicp_api_client import (
    AsyncEvent,
    AutomationReport,
    ChatState,
    DailyReportRequest,
    JaicpConfig,
    ReportHandle,
    ReportRequest,
    ReportTask,
    Secret,
)


class FakeReporter:
    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []

    async def automation_report(
        self, period_from: Any, period_to: Any, **kwargs: Any
    ) -> AutomationReport:
        self.calls.append(("automation_report", period_from, period_to, kwargs))
        return AutomationReport(
            total_sessions=5,
            without_transfer_sessions=4,
            transferred_sessions=1,
            share=0.8,
        )

    async def _handle(self, name: str, request: Any, kwargs: dict[str, Any]) -> ReportHandle:
        self.calls.append((name, request, kwargs))
        return ReportHandle(request_id="req-report")

    async def create_sessions_report(self, request: ReportRequest, **kwargs: Any) -> ReportHandle:
        return await self._handle("sessions", request, kwargs)

    async def create_messages_report(self, request: ReportRequest, **kwargs: Any) -> ReportHandle:
        return await self._handle("messages", request, kwargs)

    async def create_clients_report(self, request: ReportRequest, **kwargs: Any) -> ReportHandle:
        return await self._handle("clients", request, kwargs)

    async def create_daily_report(self, request: DailyReportRequest) -> ReportHandle:
        return await self._handle("daily", request, {})

    async def list_tasks(self) -> list[ReportTask]:
        self.calls.append(("list_tasks",))
        return [self._task(file_url="https://<host>/file")]

    @staticmethod
    def _task(file_url: str | None = None, status: str = "COMPLETED") -> ReportTask:
        return ReportTask(
            task_id="task-1",
            account_id=1,
            creation_time=datetime(2026, 1, 1, tzinfo=UTC),
            status=status,
            report_type="SESSIONS",
            file_url=file_url,
        )


class FakeAsyncEvents:
    def __init__(self) -> None:
        self.events: list[AsyncEvent] = []
        self.calls: list[tuple[Any, Any]] = []

    async def get_events(
        self,
        *,
        request_id: str | None = None,
        timeout: int | None = None,
        start_time: int | None = None,
    ) -> list[AsyncEvent]:
        self.calls.append((request_id, timeout))
        return list(self.events)


class FakeTable:
    def __init__(self) -> None:
        self.headers = ("h1", "h2")
        self.rows = (("v1", "v2"),)


class FakeReportFile:
    filename = "report.xlsx"

    def parse(self) -> FakeTable:
        return FakeTable()


class FakeReports:
    def __init__(self) -> None:
        self.calls: list[Any] = []

    async def download(self, task: ReportTask, **kwargs: Any) -> FakeReportFile:
        self.calls.append(("download", task, kwargs))
        return FakeReportFile()


class FakePublic:
    def __init__(self) -> None:
        self.reporter = FakeReporter()
        self.async_events = FakeAsyncEvents()

    async def aclose(self) -> None:
        pass


class FakeWeb:
    def __init__(self) -> None:
        self.report_files = FakeReports()

    async def aclose(self) -> None:
        pass


class FakeChat:
    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []

    async def send(self, client_id: str, **kwargs: Any) -> Any:
        self.calls.append(("send", client_id, kwargs))
        return {"token": Secret("chat-token-value"), "data": {"answer": "ok"}}

    async def send_async(self, client_id: str, **kwargs: Any) -> Any:
        self.calls.append(("send_async", client_id, kwargs))
        return type("Question", (), {"question_id": "q-1"})()

    async def get_events(self, client_id: str, **kwargs: Any) -> Any:
        self.calls.append(("get_events", client_id, kwargs))
        return {"has_more": False, "events": []}

    async def history(self, client_id: str, **kwargs: Any) -> Any:
        self.calls.append(("history", client_id, kwargs))
        return {"messages": [], "total": 0}

    async def get_state(self, client_id: str) -> ChatState:
        self.calls.append(("get_state", client_id))
        return ChatState(root={"step": 1})

    async def save_state(self, client_id: str, state: Any) -> None:
        self.calls.append(("save_state", client_id, state))

    async def aclose(self) -> None:
        pass


class FakeFactory:
    def __init__(self) -> None:
        self.public_client = FakePublic()
        self.web_client = FakeWeb()
        self.chat_client = FakeChat()

    def public(self) -> Any:
        return self.public_client

    def web(self) -> Any:
        return self.web_client

    async def nlp_token(self, project_short_name: str) -> str:
        raise AssertionError("not expected")

    def nlp_client(self, token: str) -> Any:
        raise AssertionError("not expected")

    def chat(self) -> Any:
        return self.chat_client


def make_settings(public_token: Secret | None = None, **kwargs: Any) -> MCPSettings:
    return MCPSettings(
        config=JaicpConfig(base_url="https://<host>", chat_base_url="https://<chat-host>"),
        public_token=public_token,
        **kwargs,
    )


async def test_reports_tools() -> None:
    factory = FakeFactory()
    server = create_server(make_settings(), factory=factory)
    async with create_connected_server_and_client_session(server) as session:
        tools_list = (await session.list_tools()).tools
        names = {tool.name for tool in tools_list}
        annotations = {tool.name: tool.annotations for tool in tools_list}
        assert annotations["reports_download"] is not None
        assert annotations["reports_download"].readOnlyHint is True
        assert {
            "reports_automation",
            "reports_start",
            "reports_status",
            "reports_download",
            "reports_list_tasks",
        } <= names

        result = await session.call_tool(
            "reports_automation",
            {
                "period_from": "2026-01-01T00:00:00",
                "period_to": "2026-01-02T00:00:00Z",
                "filters": [{"type": "TEXT", "key": "MESSAGE_TEXT", "values": ["hi"]}],
            },
        )
        assert not result.isError
        call = factory.public_client.reporter.calls[-1]
        assert call[0] == "automation_report"
        assert call[1].tzinfo is not None and call[1].hour == 0
        assert call[2].tzinfo is not None

        result = await session.call_tool(
            "reports_automation",
            {"period_from": "bad-date", "period_to": "2026-01-02T00:00:00Z"},
        )
        assert result.isError

        result = await session.call_tool(
            "reports_start",
            {"kind": "sessions", "project_short_name": "demo", "file_type": "XLSX"},
        )
        assert not result.isError
        assert result.structuredContent == {"request_id": "req-report"}
        assert isinstance(factory.public_client.reporter.calls[-1][1], ReportRequest)

        for kind in ("messages", "clients"):
            result = await session.call_tool("reports_start", {"kind": kind})
            assert not result.isError

        result = await session.call_tool("reports_start", {"kind": "daily"})
        assert result.isError
        result = await session.call_tool(
            "reports_start", {"kind": "daily", "report_date": "2026-01-01"}
        )
        assert result.structuredContent == {"request_id": "req-report"}
        assert isinstance(factory.public_client.reporter.calls[-1][1], DailyReportRequest)

        result = await session.call_tool("reports_start", {"kind": "unknown"})
        assert result.isError

        result = await session.call_tool("reports_status", {"request_id": "req-report"})
        assert not result.isError
        assert result.structuredContent == {"request_id": "req-report", "status": "pending"}

        task = FakeReporter._task(file_url="https://<host>/file")
        factory.public_client.async_events.events = [
            AsyncEvent(is_ok=True, request_id="req-report", payload=task.model_dump())
        ]
        result = await session.call_tool("reports_status", {"request_id": "req-report"})
        assert not result.isError
        assert "file_url" not in result.structuredContent["task"]
        assert result.structuredContent["task"]["status"] == "COMPLETED"
        assert factory.public_client.async_events.calls[-1] == ("req-report", 1)

        result = await session.call_tool("reports_download", {"request_id": "req-report"})
        assert not result.isError
        assert result.structuredContent == {
            "file_name": "report.xlsx",
            "headers": ["h1", "h2"],
            "rows": [["v1", "v2"]],
        }
        download_task = factory.web_client.report_files.calls[-1][1]
        assert isinstance(download_task, ReportTask)

        factory.public_client.async_events.events = [
            AsyncEvent(is_ok=False, request_id="req-report", error={"error": "bad"})
        ]
        result = await session.call_tool("reports_status", {"request_id": "req-report"})
        assert result.isError

        result = await session.call_tool("reports_list_tasks", {})
        assert not result.isError
        assert "file_url" not in result.structuredContent["items"][0]


async def test_chat_tools() -> None:
    factory = FakeFactory()
    server = create_server(
        make_settings(Secret("public-token"), chat_token=Secret("chat-token-value")),
        factory=factory,
    )
    async with create_connected_server_and_client_session(server) as session:
        result = await session.call_tool(
            "chat_send",
            {
                "client_id": "client-1",
                "query": '{"a": 1}',
                "data": {"k": "v"},
                "client_info": {"first_name": "Ivan"},
                "timestamp": "2026-01-01T00:00:00Z",
                "cid": "cid-1",
            },
        )
        assert not result.isError
        assert result.structuredContent["response"]["token"] == "<secret>"
        assert "chat-token-value" not in str(result.structuredContent)
        call = factory.chat_client.calls[-1]
        assert call[0] == "send" and call[1] == "client-1"
        assert call[2]["query"] == '{"a": 1}'
        assert call[2]["event"] is None
        assert call[2]["client_info"].first_name == "Ivan"

        for arguments in (
            {"client_id": "c", "query": "q", "event": "e"},
            {"client_id": "c"},
        ):
            result = await session.call_tool("chat_send", arguments)
            assert result.isError

        result = await session.call_tool("chat_send_async", {"client_id": "c", "event": "e"})
        assert not result.isError
        assert result.structuredContent == {"question_id": "q-1"}

        result = await session.call_tool("chat_events", {"client_id": "c", "all": False, "ts": 0})
        assert not result.isError
        assert factory.chat_client.calls[-1][2]["all"] is False
        assert factory.chat_client.calls[-1][2]["ts"] == 0

        result = await session.call_tool(
            "chat_history", {"client_id": "c", "date_from": 1000, "page_size": 5}
        )
        assert not result.isError
        assert factory.chat_client.calls[-1][2]["page_size"] == 5

        result = await session.call_tool("chat_get_state", {"client_id": "c"})
        assert not result.isError
        assert result.structuredContent == {"state": {"step": 1}}

        result = await session.call_tool(
            "chat_save_state", {"client_id": "c", "state": {"step": 2}}
        )
        assert not result.isError
        assert factory.chat_client.calls[-1] == ("save_state", "c", {"step": 2})

        result = await session.call_tool(
            "chat_save_state", {"client_id": "c", "state": ["not", "object"]}
        )
        assert result.isError


async def test_chat_tools_require_token_lazily() -> None:
    settings = make_settings(chat_token=Secret("chat-token-value"), chat_unified="yes")
    factory = DefaultClientFactory(settings.config, settings)
    server = create_server(settings, factory=factory)
    async with create_connected_server_and_client_session(server) as session:
        result = await session.call_tool("chat_send", {"client_id": "c", "query": "hello"})
        assert result.isError
        text = "".join(getattr(block, "text", "") for block in result.content)
        assert "JAICP_TOKEN" in text


async def test_reports_validation_before_client_creation() -> None:
    settings = make_settings()
    factory = DefaultClientFactory(settings.config, settings)
    server = create_server(settings, factory=factory)
    async with create_connected_server_and_client_session(server) as session:
        result = await session.call_tool("reports_start", {"kind": "daily"})
        text = "".join(getattr(block, "text", "") for block in result.content)
        assert result.isError
        assert "report_date" in text
        assert "JAICP_TOKEN" not in text


async def test_chat_bool_rejected_in_numeric_parameters() -> None:
    factory = FakeFactory()
    server = create_server(
        make_settings(Secret("public-token"), chat_token=Secret("chat-token-value")),
        factory=factory,
    )
    async with create_connected_server_and_client_session(server) as session:
        for arguments in (
            {"client_id": "c", "page_size": True},
            {"client_id": "c", "page_num": True},
            {"client_id": "c", "date_from": True},
        ):
            result = await session.call_tool("chat_history", arguments)
            assert result.isError
        assert not factory.chat_client.calls
