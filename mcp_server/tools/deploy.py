"""MCP-инструменты публикации в канал."""

from __future__ import annotations

from typing import Annotated, Any

from mcp.server.fastmcp import Context
from mcp.types import ToolAnnotations
from pydantic import Field

from jaicp_api_client import DeployRequest, DeployTimeoutError
from mcp_server.serialization import to_jsonable
from mcp_server.tools.common import raise_safe, register_tool, runtime_of


def register(mcp: Any) -> None:
    @register_tool(mcp)
    async def deploy_start(
        project_short_name: Annotated[str, Field(description="short name проекта")],
        bot_id: Annotated[str, Field(description="идентификатор бота в канале")],
        skip_tests: Annotated[bool, Field(description="не запускать автотесты")] = False,
        run_tests_in_background: Annotated[
            bool, Field(description="запустить тесты в фоне")
        ] = False,
        force_deploy: Annotated[bool, Field(description="принудительная публикация")] = False,
        skip_notifications: Annotated[bool, Field(description="не отправлять уведомления")] = False,
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Запустить публикацию в канал без ожидания завершения."""
        runtime = runtime_of(ctx)
        try:
            request = DeployRequest(
                project_short_name=project_short_name,
                bot_id=bot_id,
                skip_tests=skip_tests,
                run_tests_in_background=run_tests_in_background,
                force_deploy=force_deploy,
                skip_notifications=skip_notifications,
            )
            handle = await (await runtime.public()).deploy.deploy(request)
            return {"request_id": handle.request_id}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def deploy_status(
        request_id: Annotated[str, Field(description="request_id из deploy_start")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Проверить статус публикации (короткое ожидание до 1 секунды)."""
        runtime = runtime_of(ctx)
        try:
            try:
                result = await (await runtime.public()).deploy.wait_for_deploy(
                    request_id, timeout=1.0, poll_interval=0.2
                )
            except DeployTimeoutError:
                return {"request_id": request_id, "status": "pending"}
            return {"request_id": request_id, "result": to_jsonable(result)}
        except Exception as exc:
            raise_safe(exc, runtime)
