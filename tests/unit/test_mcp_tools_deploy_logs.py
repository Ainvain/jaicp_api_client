"""Проверки MCP-инструментов публикации и логов."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest

pytest.importorskip("mcp")

from mcp.shared.memory import create_connected_server_and_client_session
from mcp_server.config import MCPSettings
from mcp_server.server import create_server

from jaicp_api_client import (
    ApiError,
    DeploymentResult,
    DeployRequest,
    DeploySyntaxError,
    DeploySyntaxIssue,
    DeployTestError,
    DeployTestsFailedError,
    DeployTimeoutError,
    JaicpConfig,
    Secret,
    ServerLogStream,
)


class FakeDeploy:
    def __init__(self) -> None:
        self.calls: list[Any] = []
        self.status_result: Any = DeploymentResult(
            status="ok", output="userLogin=secret", bot_id="bot"
        )
        self.status_error: Exception | None = None

    async def deploy(self, request: DeployRequest) -> Any:
        self.calls.append(request)
        return SimpleNamespace(request_id="req-1")

    async def wait_for_deploy(
        self, request_id: str, *, timeout: float = 300.0, poll_interval: float = 1.0
    ) -> Any:
        self.calls.append(("wait", request_id, timeout, poll_interval))
        if self.status_error is not None:
            raise self.status_error
        return self.status_result


class FakeLogIterator:
    def __init__(
        self,
        entries: list[Any],
        error: Exception | None = None,
        error_on_next: Exception | None = None,
        wait_forever: bool = False,
    ) -> None:
        self.entries = entries
        self.error = error
        self.error_on_next = error_on_next
        self.wait_forever = wait_forever
        self.closed = False

    async def __aenter__(self) -> FakeLogIterator:
        if self.error is not None:
            raise self.error
        return self

    async def __aexit__(self, *args: object) -> None:
        self.closed = True

    def __aiter__(self) -> FakeLogIterator:
        return self

    async def __anext__(self) -> Any:
        if self.wait_forever:
            import asyncio

            await asyncio.sleep(3600)
        if self.error_on_next is not None:
            raise self.error_on_next
        if not self.entries:
            raise StopAsyncIteration
        return self.entries.pop(0)


class FakeLogs:
    def __init__(self) -> None:
        self.entries: list[Any] = [
            SimpleNamespace(
                timestamp=datetime(2026, 1, 1, tzinfo=UTC),
                message="log token=env-secret-token and created-secret-value",
            )
        ]
        self.error: Exception | None = None
        self.error_on_next: Exception | None = None
        self.wait_forever = False
        self.iterators: list[FakeLogIterator] = []
        self.watch_calls: list[str] = []
        self.iter_calls: list[tuple[Any, float]] = []

    async def watch(self, project_short_name: str) -> ServerLogStream:
        self.watch_calls.append(project_short_name)
        return ServerLogStream(
            log_stream_url="/restapi/serverLogs/v2/42:stream",
            bot_id="bot",
            client_id="client",
        )

    def iter_logs(self, stream: Any, *, idle_timeout: float = 60.0) -> FakeLogIterator:
        self.iter_calls.append((stream, idle_timeout))
        iterator = FakeLogIterator(
            list(self.entries), self.error, self.error_on_next, self.wait_forever
        )
        self.iterators.append(iterator)
        return iterator


class FakeSecrets:
    async def create(self, project_short_name: str, name: str, value: Any) -> None:
        pass


class FakeWeb:
    def __init__(self) -> None:
        self.logs = FakeLogs()
        self.secrets = FakeSecrets()

    async def aclose(self) -> None:
        pass


class FakePublic:
    def __init__(self) -> None:
        self.deploy = FakeDeploy()

    async def aclose(self) -> None:
        pass


class FakeFactory:
    def __init__(self) -> None:
        self.public_client = FakePublic()
        self.web_client = FakeWeb()

    def public(self) -> Any:
        return self.public_client

    def web(self) -> Any:
        return self.web_client

    async def nlp_token(self, project_short_name: str) -> str:
        raise AssertionError("not expected")

    def nlp_client(self, token: str) -> Any:
        raise AssertionError("not expected")

    def chat(self) -> Any:
        raise AssertionError("not expected")


def make_settings(public_token: str | None = "env-secret-token") -> MCPSettings:
    return MCPSettings(
        config=JaicpConfig(base_url="https://<host>"),
        public_token=Secret(public_token) if public_token is not None else None,
    )


async def test_deploy_tools() -> None:
    factory = FakeFactory()
    server = create_server(make_settings("env-secret-token"), factory=factory)
    async with create_connected_server_and_client_session(server) as session:
        result = await session.call_tool(
            "deploy_start",
            {
                "project_short_name": "demo",
                "bot_id": "bot-1",
                "skip_tests": True,
                "force_deploy": True,
            },
        )
        assert not result.isError
        assert result.structuredContent == {"request_id": "req-1"}
        request = factory.public_client.deploy.calls[-1]
        assert isinstance(request, DeployRequest)
        assert request.skip_tests is True and request.force_deploy is True

        result = await session.call_tool("deploy_status", {"request_id": "req-1"})
        assert not result.isError
        assert result.structuredContent["result"]["status"] == "ok"
        assert "output" not in result.structuredContent["result"]
        assert "secret" not in str(result.structuredContent)

        factory.public_client.deploy.status_error = DeployTimeoutError(
            "timeout", request_id="req-1", timeout=1.0
        )
        result = await session.call_tool("deploy_status", {"request_id": "req-1"})
        assert not result.isError
        assert result.structuredContent == {"request_id": "req-1", "status": "pending"}

        factory.public_client.deploy.status_error = DeploySyntaxError(
            "syntax",
            issues=[DeploySyntaxIssue(file="main.sc", line=1, column=1, message="bad syntax")],
        )
        result = await session.call_tool("deploy_status", {"request_id": "req-1"})
        assert result.isError
        assert "bad syntax" in str(result.content)

        factory.public_client.deploy.status_error = DeployTestsFailedError(
            "failed", test_errors=[DeployTestError(test_case="test hello", message="failed")]
        )
        result = await session.call_tool("deploy_status", {"request_id": "req-1"})
        assert result.isError
        assert "test hello" in str(result.content)


async def test_logs_tools_mask_secrets_and_hide_stream_url() -> None:
    factory = FakeFactory()
    server = create_server(make_settings("env-secret-token"), factory=factory)
    async with create_connected_server_and_client_session(server) as session:
        list_result = await session.list_tools()
        annotations = {tool.name: tool.annotations for tool in list_result.tools}
        assert annotations["logs_watch"] is not None
        assert annotations["logs_watch"].readOnlyHint is True
        result = await session.call_tool("logs_watch", {"project_short_name": "demo"})
        assert not result.isError
        stream_id = result.structuredContent["stream_id"]
        assert "serverLogs" not in str(result.structuredContent)

        result = await session.call_tool(
            "secrets_create",
            {"project_short_name": "demo", "name": "KEY", "value": "created-secret-value"},
        )
        assert not result.isError

        result = await session.call_tool(
            "logs_read", {"stream_id": stream_id, "idle_timeout": 10.0}
        )
        assert not result.isError
        entries = result.structuredContent["entries"]
        assert len(entries) == 1
        message = entries[0]["message"]
        assert "env-secret-token" not in message
        assert "created-secret-value" not in message
        assert "***" in message
        assert factory.web_client.logs.iterators[-1].closed

        result = await session.call_tool("logs_read", {"stream_id": stream_id, "idle_timeout": 30})
        assert result.isError

        result = await session.call_tool("logs_read", {"stream_id": "unknown"})
        assert result.isError


async def test_logs_read_error_hides_stream_path() -> None:
    factory = FakeFactory()
    factory.web_client.logs.error = ApiError(
        "HTTP 403 для GET https://<host>/restapi/serverLogs/v2/42:stream",
        status_code=403,
        method="GET",
        url="https://<host>/restapi/serverLogs/v2/42:stream",
    )
    server = create_server(make_settings("env-secret-token"), factory=factory)
    async with create_connected_server_and_client_session(server) as session:
        result = await session.call_tool("logs_watch", {"project_short_name": "demo"})
        stream_id = result.structuredContent["stream_id"]
        result = await session.call_tool("logs_read", {"stream_id": stream_id})
        assert result.isError
        text = "".join(getattr(block, "text", "") for block in result.content)
        assert "serverLogs" not in text
        assert "env-secret-token" not in text


async def test_logs_read_closes_iterator_on_iteration_error_and_cancel() -> None:
    factory = FakeFactory()
    factory.web_client.logs.error_on_next = RuntimeError("boom-secret-message")
    server = create_server(make_settings("env-secret-token"), factory=factory)
    async with create_connected_server_and_client_session(server) as session:
        result = await session.call_tool("logs_watch", {"project_short_name": "demo"})
        stream_id = result.structuredContent["stream_id"]
        result = await session.call_tool("logs_read", {"stream_id": stream_id})
        assert result.isError
        assert factory.web_client.logs.iterators[-1].closed
        assert "env-secret-token" not in str(result.content)

        factory.web_client.logs.error_on_next = None
        before_iter_calls = len(factory.web_client.logs.iter_calls)
        result = await session.call_tool(
            "logs_read", {"stream_id": stream_id, "idle_timeout": True}
        )
        assert result.isError
        assert len(factory.web_client.logs.iter_calls) == before_iter_calls


async def test_logs_read_closes_iterator_on_cancellation() -> None:
    import asyncio

    factory = FakeFactory()
    factory.web_client.logs.wait_forever = True
    server = create_server(make_settings("env-secret-token"), factory=factory)
    async with create_connected_server_and_client_session(server) as session:
        result = await session.call_tool("logs_watch", {"project_short_name": "demo"})
        stream_id = result.structuredContent["stream_id"]
        timed_out = False
        try:
            async with asyncio.timeout(0.05):
                await session.call_tool("logs_read", {"stream_id": stream_id})
        except TimeoutError:
            timed_out = True
        assert timed_out
    assert factory.web_client.logs.iterators[-1].closed
