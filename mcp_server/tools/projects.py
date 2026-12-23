"""MCP-инструменты проектов."""

from __future__ import annotations

from typing import Annotated, Any

from mcp.server.fastmcp import Context
from mcp.types import ToolAnnotations
from pydantic import Field

from jaicp_api_client import ProjectCreate, ProjectSortField, ProjectUpdate
from mcp_server.serialization import to_jsonable, validate_model, validate_type
from mcp_server.tools.common import StrictInt, opt_str, raise_safe, register_tool, runtime_of


def register(mcp: Any) -> None:
    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def projects_list(
        page: Annotated[StrictInt, Field(description="номер страницы, начиная с 0")] = 0,
        size: Annotated[StrictInt, Field(description="размер страницы")] = 20,
        sort_by: Annotated[
            str, Field(description="поле сортировки: short_name, name, last_modification_time")
        ] = "",
        descending: Annotated[bool, Field(description="сортировать по убыванию")] = False,
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Получить страницу проектов с пагинацией и клиентской сортировкой."""
        runtime = runtime_of(ctx)
        try:
            sort_value = opt_str(sort_by)
            sort_field = validate_type(ProjectSortField, sort_value) if sort_value else None
            page_data = await (await runtime.public()).projects.list(
                page=page, size=size, sort_by=sort_field, descending=descending
            )
            return {
                "projects": to_jsonable(page_data.projects),
                "paging": to_jsonable(page_data.paging),
            }
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def projects_get(
        project_id: Annotated[StrictInt, Field(description="числовой id проекта")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Получить проект по числовому id."""
        runtime = runtime_of(ctx)
        try:
            project = await (await runtime.public()).projects.get(project_id)
            return {"project": to_jsonable(project)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def projects_get_by_short_name(
        short_name: Annotated[str, Field(description="короткое имя проекта")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Получить проект по short name."""
        runtime = runtime_of(ctx)
        try:
            project = await (await runtime.public()).projects.get_by_short_name(short_name)
            return {"project": to_jsonable(project)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp)
    async def projects_create(
        name: Annotated[str, Field(description="имя проекта")],
        default_branch: Annotated[str, Field(description="ветка по умолчанию")] = "",
        content_directory: Annotated[str, Field(description="каталог содержимого")] = "",
        template_name: Annotated[str, Field(description="имя шаблона проекта")] = "",
        project_settings: Annotated[
            dict[str, Any] | None, Field(description="настройки проекта")
        ] = None,
        git_repository: Annotated[
            dict[str, Any] | None, Field(description="параметры Git-репозитория")
        ] = None,
        git_integration: Annotated[
            dict[str, Any] | None, Field(description="параметры Git-интеграции")
        ] = None,
        cleanup: Annotated[
            dict[str, Any] | None, Field(description="настройки очистки диалогов")
        ] = None,
        bot_channels_type: Annotated[str, Field(description="тип каналов бота")] = "",
        telephony_params: Annotated[
            dict[str, Any] | None, Field(description="параметры телефонии")
        ] = None,
        jaicf: Annotated[dict[str, Any] | None, Field(description="настройки JAICF")] = None,
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Создать проект."""
        runtime = runtime_of(ctx)
        try:
            payload: dict[str, Any] = {"name": name}
            for key, value in (
                ("default_branch", opt_str(default_branch)),
                ("content_directory", opt_str(content_directory)),
                ("project_settings", project_settings),
                ("git_repository", git_repository),
                ("git_integration", git_integration),
                ("cleanup", cleanup),
                ("bot_channels_type", opt_str(bot_channels_type)),
                ("telephony_params", telephony_params),
                ("jaicf", jaicf),
            ):
                if value is not None:
                    payload[key] = value
            template = opt_str(template_name)
            if template is not None:
                payload["template"] = {"name": template}
            request = validate_model(ProjectCreate, payload)
            project = await (await runtime.public()).projects.create(request)
            return {"project": to_jsonable(project)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp)
    async def projects_update(
        project_id: Annotated[StrictInt, Field(description="числовой id проекта")],
        name: Annotated[str, Field(description="новое имя проекта (обязательно)")],
        description: Annotated[str, Field(description="новое описание")] = "",
        project_settings: Annotated[
            dict[str, Any] | None, Field(description="настройки проекта")
        ] = None,
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Изменить проект: отправляются только переданные поля."""
        runtime = runtime_of(ctx)
        try:
            payload: dict[str, Any] = {"name": name}
            desc = opt_str(description)
            if desc is not None:
                payload["description"] = desc
            if project_settings is not None:
                payload["project_settings"] = project_settings
            request = validate_model(ProjectUpdate, payload)
            project = await (await runtime.public()).projects.update(project_id, request)
            return {"project": to_jsonable(project)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp)
    async def projects_clone(
        project_id: Annotated[StrictInt, Field(description="id исходного проекта")],
        name: Annotated[str, Field(description="имя копии")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Клонировать проект."""
        runtime = runtime_of(ctx)
        try:
            project = await (await runtime.public()).projects.clone(project_id, name)
            return {"project": to_jsonable(project)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(destructiveHint=True))
    async def projects_delete(
        project_id: Annotated[StrictInt, Field(description="числовой id проекта")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Удалить проект."""
        runtime = runtime_of(ctx)
        try:
            project = await (await runtime.public()).projects.delete(project_id)
            return {"deleted": to_jsonable(project)}
        except Exception as exc:
            raise_safe(exc, runtime)
