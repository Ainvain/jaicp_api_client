"""MCP-инструменты NLP Direct API."""

from __future__ import annotations

from typing import Annotated, Any

from mcp.server.fastmcp import Context
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from jaicp_api_client import (
    AnalyzeRequest,
    EntityRecordInput,
    InferenceRequest,
    IntentCreate,
    IntentSearchCriteria,
    IntentUpdate,
    NamedEntityCreate,
    NamedEntityUpdate,
)
from mcp_server.serialization import to_jsonable, validate_model, validate_type
from mcp_server.tools.common import (
    StrictInt,
    StrictIntList,
    StrictIntOptional,
    opt_str,
    raise_safe,
    register_tool,
    runtime_of,
)

_PROJECT = Annotated[str, Field(description="short name проекта")]


def _project_arg(project_short_name: str) -> str:
    if not project_short_name.strip():
        raise ToolError("project_short_name не может быть пустым")
    return project_short_name


def register(mcp: Any) -> None:
    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def intents_list(
        project_short_name: _PROJECT,
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Получить список интентов проекта."""
        runtime = runtime_of(ctx)
        try:
            project = _project_arg(project_short_name)
            items = await (await runtime.nlp(project)).intents.list()
            return {"items": to_jsonable(items)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def intents_get(
        project_short_name: _PROJECT,
        intent_id: Annotated[StrictInt, Field(description="id интента")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Получить интент по id."""
        runtime = runtime_of(ctx)
        try:
            project = _project_arg(project_short_name)
            intent = await (await runtime.nlp(project)).intents.get(intent_id)
            return {"intent": to_jsonable(intent)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp)
    async def intents_create(
        project_short_name: _PROJECT,
        payload: Annotated[
            dict[str, Any], Field(description="поля IntentCreate (path обязателен)")
        ],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Создать интент."""
        runtime = runtime_of(ctx)
        try:
            project = _project_arg(project_short_name)
            request = validate_model(IntentCreate, payload)
            intent = await (await runtime.nlp(project)).intents.create(request)
            return {"intent": to_jsonable(intent)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp)
    async def intents_update(
        project_short_name: _PROJECT,
        intent_id: Annotated[StrictInt, Field(description="id интента")],
        payload: Annotated[dict[str, Any], Field(description="поля IntentUpdate")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Обновить интент (read-merge-write)."""
        runtime = runtime_of(ctx)
        try:
            project = _project_arg(project_short_name)
            request = validate_model(IntentUpdate, payload)
            result = await (await runtime.nlp(project)).intents.update(intent_id, request)
            return {"result": to_jsonable(result)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(destructiveHint=True))
    async def intents_delete(
        project_short_name: _PROJECT,
        intent_ids: Annotated[StrictIntList, Field(description="id интента или список id")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Удалить один или несколько интентов."""
        runtime = runtime_of(ctx)
        try:
            project = _project_arg(project_short_name)
            await (await runtime.nlp(project)).intents.delete(intent_ids)
            return {"ok": True}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def intents_search(
        project_short_name: _PROJECT,
        criteria: Annotated[dict[str, Any], Field(description="поля IntentSearchCriteria")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Найти интенты по подстрокам полей."""
        runtime = runtime_of(ctx)
        try:
            project = _project_arg(project_short_name)
            request = validate_model(IntentSearchCriteria, criteria)
            items = await (await runtime.nlp(project)).intents.search(request)
            return {"items": to_jsonable(items)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def entities_list(
        project_short_name: _PROJECT,
        with_records_count: Annotated[bool, Field(description="вернуть счётчики записей")] = False,
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Получить список сущностей проекта."""
        runtime = runtime_of(ctx)
        try:
            project = _project_arg(project_short_name)
            items = await (await runtime.nlp(project)).entities.list(
                with_records_count=with_records_count
            )
            return {"items": to_jsonable(items)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def entities_get(
        project_short_name: _PROJECT,
        entity_id: Annotated[StrictIntOptional, Field(description="id сущности")] = None,
        name: Annotated[str, Field(description="имя сущности")] = "",
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Получить сущность по entity_id или name (ровно один из аргументов)."""
        runtime = runtime_of(ctx)
        try:
            project = _project_arg(project_short_name)
            entity_name = opt_str(name)
            if (entity_id is None) == (entity_name is None):
                raise ToolError("Укажите ровно один из аргументов: entity_id или name")
            entities = (await runtime.nlp(project)).entities
            if entity_id is not None:
                found = await entities.get(entity_id)
                return {"entity": to_jsonable(found)}
            assert entity_name is not None
            found_with_records = await entities.get_by_name(entity_name)
            return {"entity": to_jsonable(found_with_records)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp)
    async def entities_create(
        project_short_name: _PROJECT,
        payload: Annotated[dict[str, Any], Field(description="поля NamedEntityCreate")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Создать сущность."""
        runtime = runtime_of(ctx)
        try:
            project = _project_arg(project_short_name)
            request = validate_model(NamedEntityCreate, payload)
            entity = await (await runtime.nlp(project)).entities.create(request)
            return {"entity": to_jsonable(entity)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp)
    async def entities_update(
        project_short_name: _PROJECT,
        entity_id: Annotated[StrictInt, Field(description="id сущности")],
        payload: Annotated[dict[str, Any], Field(description="поля NamedEntityUpdate")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Обновить сущность (read-merge-write)."""
        runtime = runtime_of(ctx)
        try:
            project = _project_arg(project_short_name)
            request = validate_model(NamedEntityUpdate, payload)
            entity = await (await runtime.nlp(project)).entities.update(entity_id, request)
            return {"entity": to_jsonable(entity)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(destructiveHint=True))
    async def entities_delete(
        project_short_name: _PROJECT,
        entity_ids: Annotated[StrictIntList, Field(description="id сущности или список id")],
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Удалить одну или несколько сущностей."""
        runtime = runtime_of(ctx)
        try:
            project = _project_arg(project_short_name)
            await (await runtime.nlp(project)).entities.delete(entity_ids)
            return {"ok": True}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def entity_records_list(
        project_short_name: _PROJECT,
        entity_id: Annotated[StrictInt, Field(description="id сущности")],
        page: Annotated[StrictInt, Field(description="номер страницы")] = 0,
        size: Annotated[StrictInt, Field(description="размер страницы")] = 20,
        search_query: Annotated[str, Field(description="поиск по записям")] = "",
        client_id: Annotated[str, Field(description="идентификатор клиента")] = "",
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Получить страницу записей словаря сущности."""
        runtime = runtime_of(ctx)
        try:
            project = _project_arg(project_short_name)
            result = await (await runtime.nlp(project)).entities.list_records(
                entity_id,
                page=page,
                size=size,
                search_query=opt_str(search_query),
                client_id=opt_str(client_id),
            )
            return {"page": to_jsonable(result)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp)
    async def entity_records_replace(
        project_short_name: _PROJECT,
        entity_id: Annotated[StrictInt, Field(description="id сущности")],
        records: Annotated[
            list[dict[str, Any]], Field(description="список записей EntityRecordInput")
        ],
        client_id: Annotated[str, Field(description="идентификатор клиента")] = "",
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Заменить все записи словаря сущности."""
        runtime = runtime_of(ctx)
        try:
            project = _project_arg(project_short_name)
            validated = validate_type(list[EntityRecordInput], records)
            items = await (await runtime.nlp(project)).entities.replace_records(
                entity_id, validated, client_id=opt_str(client_id)
            )
            return {"items": to_jsonable(items)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def training_status(
        project_short_name: _PROJECT,
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Получить статус обучения NLP (без сырого last_error)."""
        runtime = runtime_of(ctx)
        try:
            project = _project_arg(project_short_name)
            status = await (await runtime.nlp(project)).training.status()
            return {"status": to_jsonable(status)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp)
    async def training_start(
        project_short_name: _PROJECT,
        incremental: Annotated[bool, Field(description="инкрементальное обучение")] = True,
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Запустить обучение NLP без ожидания завершения."""
        runtime = runtime_of(ctx)
        try:
            project = _project_arg(project_short_name)
            await (await runtime.nlp(project)).training.train(incremental=incremental)
            return {"ok": True}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def inference_simple(
        project_short_name: _PROJECT,
        query: Annotated[str, Field(description="фраза для разбора")],
        client_id: Annotated[str, Field(description="идентификатор клиента")] = "",
        timezone: Annotated[str, Field(description="часовой пояс")] = "",
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Разобрать фразу простым запросом NLU."""
        runtime = runtime_of(ctx)
        try:
            project = _project_arg(project_short_name)
            result = await (await runtime.nlp(project)).inference.simple_inference(
                query, client_id=opt_str(client_id), timezone=opt_str(timezone)
            )
            return {"result": to_jsonable(result)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def inference_run(
        project_short_name: _PROJECT,
        request: Annotated[dict[str, Any], Field(description="поля InferenceRequest")],
        timezone: Annotated[str, Field(description="часовой пояс")] = "",
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Выполнить разбор фразы через POST inference."""
        runtime = runtime_of(ctx)
        try:
            project = _project_arg(project_short_name)
            payload = validate_model(InferenceRequest, request)
            result = await (await runtime.nlp(project)).inference.inference(
                payload, timezone=opt_str(timezone)
            )
            return {"response": to_jsonable(result)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def inference_analyze(
        project_short_name: _PROJECT,
        request: Annotated[dict[str, Any], Field(description="поля AnalyzeRequest")],
        timezone: Annotated[str, Field(description="часовой пояс")] = "",
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Выполнить полный анализ фразы (разметка, сущности, интенты)."""
        runtime = runtime_of(ctx)
        try:
            project = _project_arg(project_short_name)
            payload = validate_model(AnalyzeRequest, request)
            result = await (await runtime.nlp(project)).inference.analyze(
                payload, timezone=opt_str(timezone)
            )
            return {"response": to_jsonable(result)}
        except Exception as exc:
            raise_safe(exc, runtime)

    @register_tool(mcp, annotations=ToolAnnotations(readOnlyHint=True))
    async def entities_lookup(
        project_short_name: _PROJECT,
        text: Annotated[str, Field(description="текст для поиска сущностей")],
        show_all: Annotated[bool, Field(description="показать все совпадения")] = False,
        client_id: Annotated[str, Field(description="идентификатор клиента")] = "",
        timezone: Annotated[str, Field(description="часовой пояс")] = "",
        ctx: Context[Any, Any, Any] = None,  # type: ignore[assignment]
    ) -> dict[str, Any]:
        """Найти сущности в тексте."""
        runtime = runtime_of(ctx)
        try:
            project = _project_arg(project_short_name)
            result = await (await runtime.nlp(project)).inference.entities_lookup(
                text,
                show_all=show_all,
                client_id=opt_str(client_id),
                timezone=opt_str(timezone),
            )
            return {"markup": to_jsonable(result)}
        except Exception as exc:
            raise_safe(exc, runtime)
