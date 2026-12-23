"""Регистрация MCP-инструментов по доменам."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mcp_server.server import SafeFastMCP


def register_tools(mcp: SafeFastMCP) -> None:
    """Зарегистрировать инструменты доменов на сервере."""
    from mcp_server.tools import channels, chat, deploy, logs, nlp, projects, reports, settings

    projects.register(mcp)
    channels.register(mcp)
    settings.register(mcp)
    nlp.register(mcp)
    deploy.register(mcp)
    logs.register(mcp)
    reports.register(mcp)
    chat.register(mcp)
