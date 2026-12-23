"""MCP-сервер: SafeFastMCP, сессионный lifespan и регистрация инструментов."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from typing import Any

import pydantic
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ContentBlock

from mcp_server.clients import ClientFactory, DefaultClientFactory
from mcp_server.config import MCPSettings
from mcp_server.runtime import Runtime
from mcp_server.tools import register_tools

_NOISY_LOGGERS = (
    "httpx",
    "httpcore",
    "mcp.server.lowlevel.server",
    "mcp.server.fastmcp",
    "mcp",
)


def _is_argument_validation_error(exc: BaseException) -> bool:
    current: BaseException | None = exc
    seen: set[int] = set()
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        if isinstance(current, pydantic.ValidationError):
            return True
        current = current.__cause__ or current.__context__
    text = str(exc)
    return "input_value=" in text or "Input should be" in text or "validation error for " in text


def _configure_loggers() -> None:
    for name in _NOISY_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)


class SafeFastMCP(FastMCP[Runtime]):
    """FastMCP с санитизацией ошибок валидации аргументов."""

    async def call_tool(
        self, name: str, arguments: dict[str, Any]
    ) -> Sequence[ContentBlock] | dict[str, Any]:
        try:
            return await super().call_tool(name, arguments)
        except ToolError as exc:
            if _is_argument_validation_error(exc):
                raise ToolError(
                    "Неверные параметры инструмента: проверьте типы аргументов"
                ) from None
            message = str(exc)
            prefix = f"Error executing tool {name}: "
            if message.startswith(prefix):
                message = message[len(prefix) :]
            raise ToolError(message) from None


def create_server(
    settings: MCPSettings | None = None,
    factory: ClientFactory | None = None,
    *,
    host: str = "127.0.0.1",
    port: int = 8000,
) -> SafeFastMCP:
    """Создать MCP-сервер с сессионным Runtime и зарегистрированными инструментами."""
    resolved_settings = settings if settings is not None else MCPSettings.from_env()
    resolved_factory = (
        factory
        if factory is not None
        else DefaultClientFactory(resolved_settings.config, resolved_settings)
    )
    _configure_loggers()

    @asynccontextmanager
    async def lifespan(_server: FastMCP[Runtime]) -> AsyncIterator[Runtime]:
        runtime = Runtime(resolved_settings, resolved_factory)
        try:
            yield runtime
        finally:
            await runtime.aclose()

    server: SafeFastMCP = SafeFastMCP(
        name="jaicp-mcp",
        instructions=(
            "Инструменты JAICP: проекты, каналы, переменные и секреты, NLU, "
            "публикация, логи, отчёты и Chat API."
        ),
        lifespan=lifespan,
        log_level="WARNING",
        host=host,
        port=port,
    )
    _configure_loggers()
    register_tools(server)
    return server
