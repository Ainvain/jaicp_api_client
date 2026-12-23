"""Проверки MCP-сервера: lifespan сессий, SafeFastMCP и CLI."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from pathlib import Path
from typing import Annotated, Any

import pytest

pytest.importorskip("mcp")

from mcp.server.fastmcp import Context
from mcp.server.fastmcp.exceptions import ToolError
from mcp.shared.memory import create_connected_server_and_client_session
from mcp_server import cli
from mcp_server.config import MCPSettings
from mcp_server.context import get_runtime
from mcp_server.server import create_server
from pydantic import Field

from jaicp_api_client import JaicpConfig

ROOT = Path(__file__).resolve().parents[2]


class DummyClient:
    def __init__(self, name: str) -> None:
        self.name = name
        self.closed = False

    async def aclose(self) -> None:
        self.closed = True


class DummyFactory:
    def __init__(self) -> None:
        self.web_calls = 0
        self.created: list[DummyClient] = []

    def public(self) -> Any:
        client = DummyClient("public")
        self.created.append(client)
        return client

    def web(self) -> Any:
        self.web_calls += 1
        client = DummyClient(f"web-{self.web_calls}")
        self.created.append(client)
        return client

    async def nlp_token(self, project_short_name: str) -> str:
        return f"nlp-{project_short_name}"

    def nlp_client(self, token: str) -> Any:
        client = DummyClient(f"nlp-{token}")
        self.created.append(client)
        return client

    def chat(self) -> Any:
        client = DummyClient("chat")
        self.created.append(client)
        return client


def make_settings() -> MCPSettings:
    return MCPSettings(config=JaicpConfig(base_url="https://<host>"), public_token=None)


async def test_sessions_have_separate_runtime_and_close_clients() -> None:
    factory = DummyFactory()
    server = create_server(make_settings(), factory=factory)

    @server.tool()
    async def probe(ctx: Context[Any, Any, Any]) -> dict[str, Any]:
        runtime = get_runtime(ctx)
        client = await runtime.web()
        return {"runtime_id": id(runtime), "client": client.name}

    async with create_connected_server_and_client_session(server) as first:
        result = await first.call_tool("probe", {})
        assert not result.isError
        assert result.structuredContent["client"] == "web-1"
        first_runtime = result.structuredContent["runtime_id"]
    assert factory.created[0].closed

    async with create_connected_server_and_client_session(server) as second:
        result = await second.call_tool("probe", {})
        assert not result.isError
        assert result.structuredContent["client"] == "web-2"
        assert result.structuredContent["runtime_id"] != first_runtime
    assert factory.created[1].closed
    assert factory.web_calls == 2


async def test_parallel_sessions_do_not_close_each_other_runtime() -> None:
    factory = DummyFactory()
    server = create_server(make_settings(), factory=factory)

    @server.tool()
    async def probe(ctx: Context[Any, Any, Any]) -> dict[str, Any]:
        runtime = get_runtime(ctx)
        client = await runtime.web()
        return {"runtime_id": id(runtime), "client": client.name, "closed": client.closed}

    async with (
        create_connected_server_and_client_session(server) as first,
        create_connected_server_and_client_session(server) as second,
    ):
        result1, result2 = await _gather(
            first.call_tool("probe", {}), second.call_tool("probe", {})
        )
        assert not result1.isError and not result2.isError
        assert result1.structuredContent["runtime_id"] != result2.structuredContent["runtime_id"]
        assert result1.structuredContent["closed"] is False
        assert result2.structuredContent["closed"] is False
    assert all(client.closed for client in factory.created)


async def _gather(first: Any, second: Any) -> tuple[Any, Any]:
    import asyncio

    return await asyncio.gather(first, second)


async def test_safe_fastmcp_sanitizes_argument_validation_errors() -> None:
    server = create_server(make_settings(), factory=DummyFactory())

    @server.tool()
    async def secret_tool(
        value: Annotated[str, Field(description="секретное значение")],
    ) -> dict[str, Any]:
        return {"len": len(value)}

    async with create_connected_server_and_client_session(server) as session:
        result = await session.call_tool("secret_tool", {"value": {"token": "top-secret-value"}})
        assert result.isError
        text = "".join(getattr(block, "text", "") for block in result.content)
        assert "top-secret-value" not in text
        assert "Неверные параметры" in text


async def test_safe_fastmcp_keeps_safe_tool_error_with_similar_text() -> None:
    server = create_server(make_settings(), factory=DummyFactory())

    @server.tool()
    async def platform_error() -> dict[str, Any]:
        raise ToolError("validation error in platform message")

    async with create_connected_server_and_client_session(server) as session:
        result = await session.call_tool("platform_error", {})
        assert result.isError
        text = "".join(getattr(block, "text", "") for block in result.content)
        assert "validation error in platform message" in text


def test_create_server_passes_transport_settings_and_loggers() -> None:
    server = create_server(make_settings(), factory=DummyFactory(), host="127.0.0.1", port=8123)
    assert server.settings.host == "127.0.0.1"
    assert server.settings.port == 8123
    for name in ("httpx", "httpcore", "mcp"):
        assert logging.getLogger(name).level >= logging.WARNING


def test_cli_help() -> None:
    with pytest.raises(SystemExit) as info:
        cli.main(["--help"])
    assert info.value.code == 0


def test_cli_missing_base_url(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("JAICP_BASE_URL", raising=False)
    code = cli.main([])
    captured = capsys.readouterr()
    assert code == 2
    assert "JAICP_BASE_URL" in captured.err


def test_cli_without_mcp_extra(tmp_path: Path) -> None:
    stub = tmp_path / "mcp.py"
    stub.write_text("raise ModuleNotFoundError(\"No module named 'mcp'\")\n", encoding="utf-8")
    env = os.environ.copy()
    env["PYTHONPATH"] = str(tmp_path)
    result = subprocess.run(
        [sys.executable, "-m", "mcp_server"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2
    assert "mcp" in result.stderr.lower()


def test_core_does_not_import_mcp() -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys, jaicp_api_client; "
            "assert 'mcp' not in sys.modules and 'mcp_server' not in sys.modules",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_runtime_import_does_not_need_mcp(tmp_path: Path) -> None:
    stub = tmp_path / "mcp.py"
    stub.write_text("raise ModuleNotFoundError(\"No module named 'mcp'\")\n", encoding="utf-8")
    env = os.environ.copy()
    env["PYTHONPATH"] = str(tmp_path)
    result = subprocess.run(
        [sys.executable, "-c", "import mcp_server.config, mcp_server.runtime"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
