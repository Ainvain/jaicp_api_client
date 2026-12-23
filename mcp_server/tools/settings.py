"""MCP-инструменты переменных среды и секретов проекта."""

from __future__ import annotations

from typing import Annotated, Any

from mcp.server.fastmcp import Context
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from jaicp_api_client import Secret
from mcp_server.serialization import to_jsonable
from mcp_server.tools.common import ok, raise_safe, register_tool, runtime_of


def _secret_text(value: str) -> str:
    if not value:
        raise ToolError("значение не может быть пустым")
    return value


def register(mcp: Any) -> None:
    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def envvars_list(
        project_short_name: Annotated[str, Field(description="short name проекта")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Получить переменные среды проекта (значения замаскированы)."""
        runtime = runtime_of(ctx)
        try:
            items = await (await runtime.web()).envvars.list(project_short_name)
            return {"items": to_jsonable(items)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp)
    async def envvars_create(
        project_short_name: Annotated[str, Field(description="short name проекта")],
        name: Annotated[str, Field(description="имя переменной")],
        value: Annotated[str, Field(description="значение переменной (секрет)")],
        is_exported: Annotated[bool, Field(description="экспортировать в архив")] = False,
        auto_apply: Annotated[bool | None, Field(description="сразу применить изменения")] = None,
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Создать переменную среды проекта."""
        runtime = runtime_of(ctx)
        try:
            raw = _secret_text(value)
            runtime.add_sensitive(raw)
            await (await runtime.web()).envvars.create(
                project_short_name,
                name,
                Secret(raw),
                is_exported=is_exported,
                auto_apply=auto_apply,
            )
            return ok()
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp)
    async def envvars_update(
        project_short_name: Annotated[str, Field(description="short name проекта")],
        name: Annotated[str, Field(description="имя переменной")],
        value: Annotated[str, Field(description="новое значение (секрет)")],
        is_exported: Annotated[bool | None, Field(description="экспортировать в архив")] = None,
        auto_apply: Annotated[bool | None, Field(description="сразу применить изменения")] = None,
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Изменить переменную среды проекта."""
        runtime = runtime_of(ctx)
        try:
            raw = _secret_text(value)
            runtime.add_sensitive(raw)
            await (await runtime.web()).envvars.update(
                project_short_name,
                name,
                Secret(raw),
                is_exported=is_exported,
                auto_apply=auto_apply,
            )
            return ok()
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(destructiveHint=True))
    async def envvars_delete(
        project_short_name: Annotated[str, Field(description="short name проекта")],
        name: Annotated[str, Field(description="имя переменной")],
        auto_apply: Annotated[bool | None, Field(description="сразу применить изменения")] = None,
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Удалить переменную среды проекта."""
        runtime = runtime_of(ctx)
        try:
            await (await runtime.web()).envvars.delete(
                project_short_name, name, auto_apply=auto_apply
            )
            return ok()
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp)
    async def envvars_apply(
        project_short_name: Annotated[str, Field(description="short name проекта")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Опубликовать изменения переменных среды проекта."""
        runtime = runtime_of(ctx)
        try:
            await (await runtime.web()).envvars.apply(project_short_name)
            return ok()
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def secrets_list(
        project_short_name: Annotated[str, Field(description="short name проекта")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Получить имена и метаданные секретов проекта."""
        runtime = runtime_of(ctx)
        try:
            items = await (await runtime.web()).secrets.list(project_short_name)
            return {"items": to_jsonable(items)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp)
    async def secrets_create(
        project_short_name: Annotated[str, Field(description="short name проекта")],
        name: Annotated[str, Field(description="имя секрета")],
        value: Annotated[str, Field(description="значение секрета")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Создать секрет проекта (значение не возвращается)."""
        runtime = runtime_of(ctx)
        try:
            raw = _secret_text(value)
            runtime.add_sensitive(raw)
            await (await runtime.web()).secrets.create(project_short_name, name, Secret(raw))
            return ok()
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp)
    async def secrets_update(
        project_short_name: Annotated[str, Field(description="short name проекта")],
        name: Annotated[str, Field(description="имя секрета")],
        value: Annotated[str, Field(description="новое значение секрета")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Обновить (ротировать) секрет проекта."""
        runtime = runtime_of(ctx)
        try:
            raw = _secret_text(value)
            runtime.add_sensitive(raw)
            await (await runtime.web()).secrets.update(project_short_name, name, Secret(raw))
            return ok()
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(destructiveHint=True))
    async def secrets_delete(
        project_short_name: Annotated[str, Field(description="short name проекта")],
        name: Annotated[str, Field(description="имя секрета")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Удалить секрет проекта."""
        runtime = runtime_of(ctx)
        try:
            await (await runtime.web()).secrets.delete(project_short_name, name)
            return ok()
        except Exception as exc:
            raise_safe(exc, runtime)
