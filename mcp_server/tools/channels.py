"""MCP-инструменты каналов."""

from __future__ import annotations

from typing import Annotated, Any

from mcp.server.fastmcp import Context
from mcp.types import ToolAnnotations
from pydantic import Field

from jaicp_api_client import ChannelCreate, ChannelUpdate, Secret
from mcp_server.serialization import to_jsonable, validate_model
from mcp_server.tools.common import StrictInt, opt_str, raise_safe, register_tool, runtime_of


def register(mcp: Any) -> None:
    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def channels_list(
        project_id: Annotated[StrictInt, Field(description="id проекта")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Получить неудалённые каналы проекта."""
        runtime = runtime_of(ctx)
        try:
            items = await (await runtime.public()).channels.list(project_id)
            return {"items": to_jsonable(items)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def channels_get(
        channel_id: Annotated[StrictInt, Field(description="id канала")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Получить канал по id."""
        runtime = runtime_of(ctx)
        try:
            channel = await (await runtime.public()).channels.get(channel_id)
            return {"channel": to_jsonable(channel)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def channels_get_by_bot_id(
        bot_id: Annotated[str, Field(description="строковый botId канала")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Получить канал по botId."""
        runtime = runtime_of(ctx)
        try:
            channel = await (await runtime.public()).channels.get_by_bot_id(bot_id)
            return {"channel": to_jsonable(channel)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp)
    async def channels_create(
        project_id: Annotated[StrictInt, Field(description="id проекта")],
        channel_type: Annotated[str, Field(description="тип канала, например CHAT_API")],
        channel_name: Annotated[str, Field(description="имя канала")] = "",
        access_token: Annotated[str, Field(description="токен доступа канала (секрет)")] = "",
        repository_reference: Annotated[
            dict[str, Any] | None, Field(description="привязка к ветке репозитория")
        ] = None,
        is_auto_deploy: Annotated[bool | None, Field(description="автопубликация")] = None,
        operator_channel_id: Annotated[str, Field(description="id канала оператора")] = "",
        chat_widget_params: Annotated[
            dict[str, Any] | None, Field(description="параметры чат-виджета")
        ] = None,
        telephony_params: Annotated[
            dict[str, Any] | None, Field(description="параметры телефонии")
        ] = None,
        custom_data: Annotated[
            dict[str, Any] | None, Field(description="пользовательские данные канала")
        ] = None,
        jaicf_channel_id: Annotated[str, Field(description="id канала JAICF")] = "",
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Создать канал в проекте."""
        runtime = runtime_of(ctx)
        try:
            payload: dict[str, Any] = {"channel_type": channel_type}
            for key, value in (
                ("channel_name", opt_str(channel_name)),
                ("repository_reference", repository_reference),
                ("is_auto_deploy", is_auto_deploy),
                ("operator_channel_id", opt_str(operator_channel_id)),
                ("chat_widget_params", chat_widget_params),
                ("telephony_params", telephony_params),
                ("custom_data", custom_data),
                ("jaicf_channel_id", opt_str(jaicf_channel_id)),
            ):
                if value is not None:
                    payload[key] = value
            if opt_str(access_token) is not None:
                payload["access_token"] = Secret(access_token)
                runtime.add_sensitive(access_token)
            request = validate_model(ChannelCreate, payload)
            channel = await (await runtime.public()).channels.create(project_id, request)
            return {"channel": to_jsonable(channel)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp)
    async def channels_update(
        channel_id: Annotated[StrictInt, Field(description="id канала")],
        channel_name: Annotated[str, Field(description="новое имя канала")] = "",
        access_token: Annotated[str, Field(description="новый токен доступа (секрет)")] = "",
        repository_reference: Annotated[
            dict[str, Any] | None, Field(description="привязка к ветке репозитория")
        ] = None,
        is_auto_deploy: Annotated[bool | None, Field(description="автопубликация")] = None,
        operator_channel_id: Annotated[str, Field(description="id канала оператора")] = "",
        chat_widget_params: Annotated[
            dict[str, Any] | None, Field(description="параметры чат-виджета")
        ] = None,
        telephony_params: Annotated[
            dict[str, Any] | None, Field(description="параметры телефонии")
        ] = None,
        custom_data: Annotated[
            dict[str, Any] | None, Field(description="пользовательские данные канала")
        ] = None,
        is_block: Annotated[bool | None, Field(description="заблокировать канал")] = None,
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Изменить канал: отправляются только переданные поля."""
        runtime = runtime_of(ctx)
        try:
            payload: dict[str, Any] = {}
            for key, value in (
                ("channel_name", opt_str(channel_name)),
                ("repository_reference", repository_reference),
                ("is_auto_deploy", is_auto_deploy),
                ("operator_channel_id", opt_str(operator_channel_id)),
                ("chat_widget_params", chat_widget_params),
                ("telephony_params", telephony_params),
                ("custom_data", custom_data),
                ("is_block", is_block),
            ):
                if value is not None:
                    payload[key] = value
            if opt_str(access_token) is not None:
                payload["access_token"] = Secret(access_token)
                runtime.add_sensitive(access_token)
            request = validate_model(ChannelUpdate, payload)
            channel = await (await runtime.public()).channels.update(channel_id, request)
            return {"channel": to_jsonable(channel)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(destructiveHint=True))
    async def channels_delete(
        channel_id: Annotated[StrictInt, Field(description="id канала")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Удалить канал."""
        runtime = runtime_of(ctx)
        try:
            channel = await (await runtime.public()).channels.delete(channel_id)
            return {"deleted": to_jsonable(channel)}
        except Exception as exc:
            raise_safe(exc, runtime)
