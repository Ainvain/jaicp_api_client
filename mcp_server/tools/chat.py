"""MCP-инструменты Chat API."""

from __future__ import annotations

from typing import Annotated, Any

from mcp.server.fastmcp import Context
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from jaicp_api_client import ChatClientInfo
from mcp_server.serialization import to_jsonable, validate_model, validate_type
from mcp_server.tools.common import (
    StrictInt,
    StrictIntOptional,
    StrictIntOrStrOptional,
    opt_str,
    raise_safe,
    register_tool,
    runtime_of,
)


def _validate_send_args(query: str, event: str) -> tuple[str | None, str | None]:
    query_value = opt_str(query)
    event_value = opt_str(event)
    if (query_value is None) == (event_value is None):
        raise ToolError("Укажите ровно одно из query или event")
    return query_value, event_value


def _client_info(value: dict[str, Any] | None) -> ChatClientInfo | None:
    if value is None:
        return None
    return validate_model(ChatClientInfo, value)


def register(mcp: Any) -> None:
    @register_tool(mcp)
    async def chat_send(
        client_id: Annotated[str, Field(description="идентификатор клиента")],
        query: Annotated[str, Field(description="текст запроса пользователя")] = "",
        event: Annotated[str, Field(description="событие клиента")] = "",
        data: Annotated[
            dict[str, Any] | None, Field(description="произвольные метаданные запроса")
        ] = None,
        client_info: Annotated[
            dict[str, Any] | None, Field(description="данные клиента (ChatClientInfo)")
        ] = None,
        timestamp: Annotated[
            str, Field(description="время сообщения (ISO-дата/строка платформы)")
        ] = "",
        cid: Annotated[str, Field(description="идентификатор корреляции")] = "",
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Синхронно отправить запрос клиента в Chat API."""
        runtime = runtime_of(ctx)
        try:
            query_value, event_value = _validate_send_args(query, event)
            info = _client_info(client_info)
            response = await (await runtime.chat()).send(
                client_id,
                query=query_value,
                event=event_value,
                data=data,
                client_info=info,
                timestamp=opt_str(timestamp),
                cid=opt_str(cid),
            )
            return {"response": to_jsonable(response)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp)
    async def chat_send_async(
        client_id: Annotated[str, Field(description="идентификатор клиента")],
        query: Annotated[str, Field(description="текст запроса пользователя")] = "",
        event: Annotated[str, Field(description="событие клиента")] = "",
        data: Annotated[
            dict[str, Any] | None, Field(description="произвольные метаданные запроса")
        ] = None,
        client_info: Annotated[
            dict[str, Any] | None, Field(description="данные клиента (ChatClientInfo)")
        ] = None,
        timestamp: Annotated[
            str, Field(description="время сообщения (ISO-дата/строка платформы)")
        ] = "",
        cid: Annotated[str, Field(description="идентификатор корреляции")] = "",
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Асинхронно отправить запрос в Chat API и вернуть question_id."""
        runtime = runtime_of(ctx)
        try:
            query_value, event_value = _validate_send_args(query, event)
            info = _client_info(client_info)
            question = await (await runtime.chat()).send_async(
                client_id,
                query=query_value,
                event=event_value,
                data=data,
                client_info=info,
                timestamp=opt_str(timestamp),
                cid=opt_str(cid),
            )
            return {"question_id": question.question_id}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def chat_events(
        client_id: Annotated[str, Field(description="идентификатор клиента")],
        all: Annotated[
            bool, Field(description="включать все события, а не только ответы оператора")
        ] = True,
        cid: Annotated[str, Field(description="идентификатор корреляции")] = "",
        ts: Annotated[
            StrictIntOrStrOptional,
            Field(description="стартовая отметка времени (epoch-мс или строка)"),
        ] = None,
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Получить события чата (long polling до read_timeout ~30 с).

        Задайте таймаут вызова MCP-клиента с запасом.
        """
        runtime = runtime_of(ctx)
        try:
            page = await (await runtime.chat()).get_events(
                client_id, all=all, cid=opt_str(cid), ts=ts
            )
            return {"page": to_jsonable(page)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def chat_history(
        client_id: Annotated[str, Field(description="идентификатор клиента")],
        date_from: Annotated[
            StrictIntOptional, Field(description="начало периода, epoch-мс")
        ] = None,
        date_to: Annotated[StrictIntOptional, Field(description="конец периода, epoch-мс")] = None,
        page_size: Annotated[StrictInt, Field(description="размер страницы")] = 10,
        page_num: Annotated[StrictInt, Field(description="номер страницы")] = 0,
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Получить страницу истории переписки."""
        runtime = runtime_of(ctx)
        try:
            page = await (await runtime.chat()).history(
                client_id,
                date_from=date_from,
                date_to=date_to,
                page_size=page_size,
                page_num=page_num,
            )
            return {"page": to_jsonable(page)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def chat_get_state(
        client_id: Annotated[str, Field(description="идентификатор клиента")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Загрузить состояние чат-приложения для клиента."""
        runtime = runtime_of(ctx)
        try:
            state = await (await runtime.chat()).get_state(client_id)
            return {"state": to_jsonable(state.root)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp)
    async def chat_save_state(
        client_id: Annotated[str, Field(description="идентификатор клиента")],
        state: Annotated[dict[str, Any], Field(description="JSON-объект состояния")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Сохранить состояние чат-приложения для клиента."""
        runtime = runtime_of(ctx)
        try:
            value = validate_type(dict[str, Any], state)
            await (await runtime.chat()).save_state(client_id, value)
            return {"ok": True}
        except Exception as exc:
            raise_safe(exc, runtime)
