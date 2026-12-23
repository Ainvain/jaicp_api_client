"""Доступ инструментов к сессионному Runtime через MCP Context."""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import Context
from mcp.server.fastmcp.exceptions import ToolError

from mcp_server.runtime import Runtime


def get_runtime(ctx: Context[Any, Any, Any]) -> Runtime:
    """Вернуть Runtime текущей MCP-сессии из lifespan_context."""
    context = getattr(ctx, "request_context", None)
    runtime = getattr(context, "lifespan_context", None) if context is not None else None
    if not isinstance(runtime, Runtime):
        raise ToolError("Runtime MCP-сессии недоступен")
    return runtime
