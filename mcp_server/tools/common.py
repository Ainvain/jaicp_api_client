"""Общие помощники MCP-инструментов."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any, NoReturn, TypeVar

from mcp.server.fastmcp import Context
from pydantic import BeforeValidator

from mcp_server.context import get_runtime
from mcp_server.runtime import Runtime
from mcp_server.serialization import tool_error


def _reject_bool(value: object) -> object:
    if isinstance(value, bool):
        raise ValueError("значение bool не допускается")
    return value


def _reject_bool_deep(value: object) -> object:
    if isinstance(value, bool):
        raise ValueError("значение bool не допускается")
    if isinstance(value, list):
        return [_reject_bool_deep(item) for item in value]
    return value


StrictInt = Annotated[int, BeforeValidator(_reject_bool)]
StrictFloat = Annotated[float, BeforeValidator(_reject_bool)]
StrictIntOptional = Annotated[int | None, BeforeValidator(_reject_bool)]
StrictIntList = Annotated[int | list[int], BeforeValidator(_reject_bool_deep)]
StrictIntOrStrOptional = Annotated[int | str | None, BeforeValidator(_reject_bool)]

F = TypeVar("F", bound=Callable[..., Any])


def register_tool(mcp: Any, **kwargs: Any) -> Callable[[F], F]:
    """Типизированная обёртка над mcp.tool для mypy strict."""
    decorator: Callable[[F], F] = mcp.tool(**kwargs)
    return decorator


def runtime_of(ctx: Context[Any, Any, Any]) -> Runtime:
    """Получить Runtime текущей сессии."""
    return get_runtime(ctx)


def opt_str(value: str) -> str | None:
    """Преобразовать sentinel-пустую строку в None."""
    return value if value else None


def raise_safe(exc: BaseException, runtime: Runtime) -> NoReturn:
    """Поднять безопасный ToolError с маскированием известных секретов."""
    raise tool_error(exc, secrets=runtime.sensitive_values) from None


def ok() -> dict[str, Any]:
    return {"ok": True}
