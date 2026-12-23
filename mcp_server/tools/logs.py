"""MCP-инструменты серверных логов проекта."""

from __future__ import annotations

from typing import Annotated, Any

from mcp.server.fastmcp import Context
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from mcp_server.serialization import to_jsonable
from mcp_server.tools.common import StrictFloat, raise_safe, register_tool, runtime_of


def register(mcp: Any) -> None:
    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def logs_watch(
        project_short_name: Annotated[str, Field(description="short name проекта")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Открыть поток серверных логов; вернуть непрозрачный stream_id."""
        runtime = runtime_of(ctx)
        try:
            stream = await (await runtime.web()).logs.watch(project_short_name)
            stream_id = runtime.register_stream(stream)
            return {"stream_id": stream_id}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def logs_read(
        stream_id: Annotated[str, Field(description="stream_id из logs_watch")],
        idle_timeout: Annotated[
            StrictFloat,
            Field(
                description=(
                    "таймаут простоя, секунды (0 < x <= 25); "
                    "при отсутствии записей вызов ждёт до idle_timeout"
                )
            ),
        ] = 15.0,
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Прочитать новые записи потока логов.

        Сообщения могут содержать чувствительные данные: известные секреты
        маскируются, но не логируйте результаты без необходимости. При
        отсутствии записей вызов может ждать до idle_timeout — задайте таймаут
        MCP-клиента не меньше 30 с. Отмена long-poll может привести к потере
        пачки (см. docs/knowledge/logs.md).
        """
        runtime = runtime_of(ctx)
        try:
            if not 0 < idle_timeout <= 25:
                raise ToolError("idle_timeout должен быть больше 0 и не больше 25")
            stream = runtime.get_stream(stream_id)
            web = await runtime.web()
            entries: list[dict[str, Any]] = []
            async with web.logs.iter_logs(stream, idle_timeout=idle_timeout) as iterator:
                async for entry in iterator:
                    entries.append(
                        {
                            "timestamp": to_jsonable(entry.timestamp),
                            "message": runtime.mask_text(entry.message),
                        }
                    )
            return {"entries": entries}
        except Exception as exc:
            raise_safe(exc, runtime)
