"""MCP-инструменты отчётов Reporter API."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Annotated, Any, cast

from mcp.server.fastmcp import Context
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from jaicp_api_client import (
    AnalyticsFilter,
    AsyncEvent,
    DailyReportRequest,
    ReportRequest,
    ReportSettings,
    ReportTask,
)
from mcp_server.runtime import Runtime
from mcp_server.serialization import to_jsonable, validate_model, validate_type
from mcp_server.tools.common import opt_str, raise_safe, register_tool, runtime_of


def _parse_datetime(value: str, name: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        raise ToolError(f"{name}: ожидается ISO-дата") from None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _parse_date(value: str, name: str) -> date:
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        raise ToolError(f"{name}: ожидается дата ISO (YYYY-MM-DD)") from None


def _validate_filters(filters: list[dict[str, Any]] | None) -> list[Any]:
    if filters is None:
        return []
    return cast(list[Any], validate_type(list[AnalyticsFilter], filters))


async def _report_event(runtime: Runtime, request_id: str) -> AsyncEvent | None:
    public = await runtime.public()
    events = await public.async_events.get_events(request_id=request_id, timeout=1)
    return next((event for event in events if event.request_id == request_id), None)


def _task_from_event(request_id: str, event: AsyncEvent) -> dict[str, Any]:
    if not event.is_ok or event.error is not None:
        raise ToolError(f"Платформа вернула ошибку формирования отчёта (request_id={request_id})")
    if not isinstance(event.payload, dict):
        raise ToolError(f"Событие отчёта не содержит payload (request_id={request_id})")
    task = validate_model(ReportTask, event.payload)
    return {"request_id": request_id, "task": to_jsonable(task)}


def register(mcp: Any) -> None:
    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def reports_automation(
        period_from: Annotated[str, Field(description="начало периода, ISO-дата/время")],
        period_to: Annotated[str, Field(description="конец периода, ISO-дата/время")],
        project_short_name: Annotated[str, Field(description="short name проекта")] = "",
        filters: Annotated[
            list[dict[str, Any]] | None, Field(description="список фильтров аналитики")
        ] = None,
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Рассчитать долю сессий без перевода на оператора за период."""
        runtime = runtime_of(ctx)
        try:
            parsed_from = _parse_datetime(period_from, "period_from")
            parsed_to = _parse_datetime(period_to, "period_to")
            validated_filters = _validate_filters(filters)
            report = await (await runtime.public()).reporter.automation_report(
                parsed_from,
                parsed_to,
                project_short_name=opt_str(project_short_name),
                filters=validated_filters,
            )
            return {"report": to_jsonable(report)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp)
    async def reports_start(
        kind: Annotated[str, Field(description="тип отчёта: sessions, messages, clients, daily")],
        project_short_name: Annotated[str, Field(description="short name проекта")] = "",
        filters: Annotated[
            list[dict[str, Any]] | None, Field(description="список фильтров аналитики")
        ] = None,
        file_type: Annotated[str, Field(description="формат файла: XLSX или CSV")] = "XLSX",
        with_header: Annotated[bool, Field(description="добавить строку заголовков")] = True,
        delimiter: Annotated[str, Field(description="разделитель CSV (один символ)")] = "",
        date_time_format: Annotated[str, Field(description="формат даты и времени")] = "",
        report_date: Annotated[
            str, Field(description="дата дневного отчёта (YYYY-MM-DD), обязательна для daily")
        ] = "",
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Запустить асинхронный отчёт и вернуть request_id."""
        runtime = runtime_of(ctx)
        try:
            if kind not in {"sessions", "messages", "clients", "daily"}:
                raise ToolError("kind: ожидается sessions, messages, clients или daily")
            settings_payload: dict[str, Any] = {
                "file_type": file_type,
                "with_header": with_header,
            }
            for key, value in (
                ("delimiter", opt_str(delimiter)),
                ("date_time_format", opt_str(date_time_format)),
            ):
                if value is not None:
                    settings_payload[key] = value
            settings = validate_model(ReportSettings, settings_payload)
            daily_date: date | None = None
            if kind == "daily":
                if not opt_str(report_date):
                    raise ToolError("Для daily обязателен report_date")
                daily_date = _parse_date(report_date, "report_date")
            validated_filters = _validate_filters(filters)
            reporter = (await runtime.public()).reporter
            if kind == "daily":
                assert daily_date is not None
                daily_request = validate_model(
                    DailyReportRequest,
                    {"date": daily_date.isoformat(), "settings": settings.model_dump()},
                )
                handle = await reporter.create_daily_report(daily_request)
            else:
                report_request = validate_model(
                    ReportRequest,
                    {"filters": validated_filters, "settings": settings.model_dump()},
                )
                project = opt_str(project_short_name)
                if kind == "sessions":
                    handle = await reporter.create_sessions_report(
                        report_request, project_short_name=project
                    )
                elif kind == "messages":
                    handle = await reporter.create_messages_report(
                        report_request, project_short_name=project
                    )
                else:
                    handle = await reporter.create_clients_report(
                        report_request, project_short_name=project
                    )
            return {"request_id": handle.request_id}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def reports_status(
        request_id: Annotated[str, Field(description="request_id из reports_start")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Коротко опросить статус задачи отчёта (без сырых payload и file_url)."""
        runtime = runtime_of(ctx)
        try:
            event = await _report_event(runtime, request_id)
            if event is None:
                return {"request_id": request_id, "status": "pending"}
            return _task_from_event(request_id, event)
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def reports_download(
        request_id: Annotated[str, Field(description="request_id готового отчёта")],
        file_type: Annotated[str, Field(description="переопределить формат файла")] = "",
        with_header: Annotated[bool | None, Field(description="переопределить заголовки")] = None,
        delimiter: Annotated[str, Field(description="переопределить разделитель CSV")] = "",
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Скачать и разобрать готовый отчёт; строки могут содержать персональные данные."""
        runtime = runtime_of(ctx)
        try:
            event = await _report_event(runtime, request_id)
            if event is None:
                raise ToolError(f"Отчёт ещё не готов (request_id={request_id})")
            if not event.is_ok or event.error is not None:
                raise ToolError(
                    f"Платформа вернула ошибку формирования отчёта (request_id={request_id})"
                )
            if not isinstance(event.payload, dict):
                raise ToolError(f"Событие отчёта не содержит payload (request_id={request_id})")
            task = validate_model(ReportTask, event.payload)
            if task.status != "COMPLETED":
                raise ToolError(f"Отчёт ещё не готов: статус {task.status}")
            report_file = await (await runtime.web()).report_files.download(
                task,
                file_type=opt_str(file_type),
                with_header=with_header,
                delimiter=opt_str(delimiter),
            )
            table = report_file.parse()
            return {
                "file_name": report_file.filename,
                "headers": to_jsonable(table.headers),
                "rows": to_jsonable(table.rows),
            }
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def reports_list_tasks(
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Получить список задач отчётов (без file_url)."""
        runtime = runtime_of(ctx)
        try:
            tasks = await (await runtime.public()).reporter.list_tasks()
            return {"items": to_jsonable(tasks)}
        except Exception as exc:
            raise_safe(exc, runtime)
