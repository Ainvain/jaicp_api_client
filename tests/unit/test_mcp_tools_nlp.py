"""Проверки MCP-инструментов NLP Direct."""

from __future__ import annotations

from typing import Any

import pytest

pytest.importorskip("mcp")

from mcp.shared.memory import create_connected_server_and_client_session
from mcp_server.clients import DefaultClientFactory
from mcp_server.config import MCPSettings
from mcp_server.server import create_server

from jaicp_api_client import (
    AnalyzeRequest,
    EntityRecordInput,
    InferenceRequest,
    IntentCreate,
    IntentSearchCriteria,
    IntentUpdate,
    JaicpConfig,
    NamedEntityCreate,
    NamedEntityUpdate,
    Secret,
    TrainingStatus,
)


class FakeIntents:
    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []

    async def list(self) -> Any:
        self.calls.append(("list", None))
        return [{"id": 1, "path": "/hello"}]

    async def get(self, intent_id: int) -> Any:
        self.calls.append(("get", intent_id))
        return {"id": intent_id, "path": "/hello"}

    async def create(self, payload: IntentCreate) -> Any:
        self.calls.append(("create", payload))
        return {"id": 2, "path": payload.path}

    async def update(self, intent_id: int, payload: IntentUpdate) -> Any:
        self.calls.append(("update", intent_id, payload))
        return {"updated_intent": {"id": intent_id}, "affected_records": []}

    async def delete(self, intent_ids: Any) -> None:
        self.calls.append(("delete", intent_ids))

    async def search(self, criteria: IntentSearchCriteria) -> Any:
        self.calls.append(("search", criteria))
        return [{"id": 1, "path": "/hello"}]


class FakeEntities:
    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []

    async def list(self, *, with_records_count: bool = False) -> Any:
        self.calls.append(("list", with_records_count))
        return [{"id": 1, "name": "menu"}]

    async def get(self, entity_id: int) -> Any:
        self.calls.append(("get", entity_id))
        return {"id": entity_id, "name": "menu"}

    async def get_by_name(self, name: str) -> Any:
        self.calls.append(("get_by_name", name))
        return {"entity": {"id": 1, "name": name}, "records": []}

    async def create(self, payload: NamedEntityCreate) -> Any:
        self.calls.append(("create", payload))
        return {"id": 1, "name": payload.name}

    async def update(self, entity_id: int, payload: NamedEntityUpdate) -> Any:
        self.calls.append(("update", entity_id, payload))
        return {"id": entity_id}

    async def delete(self, entity_ids: Any) -> None:
        self.calls.append(("delete", entity_ids))

    async def list_records(self, entity_id: int, **kwargs: Any) -> Any:
        self.calls.append(("list_records", entity_id, kwargs))
        return {"records": [{"id": 1}], "paging": {"total_count": 1}}

    async def replace_records(self, entity_id: int, records: Any, **kwargs: Any) -> Any:
        self.calls.append(("replace_records", entity_id, records, kwargs))
        return [{"id": 1}]


class FakeTraining:
    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []

    async def status(self) -> TrainingStatus:
        self.calls.append(("status", None))
        return TrainingStatus(training_status="READY", last_error="raw-error-value")

    async def train(self, *, incremental: bool = True) -> None:
        self.calls.append(("train", incremental))


class FakeInference:
    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []

    async def simple_inference(self, query: str, **kwargs: Any) -> Any:
        self.calls.append(("simple_inference", query, kwargs))
        return {"intent": {"path": "/hello"}, "confidence": 0.9}

    async def inference(self, request: InferenceRequest, **kwargs: Any) -> Any:
        self.calls.append(("inference", request, kwargs))
        return {"phrase": request.phrase, "variants": []}

    async def analyze(self, request: AnalyzeRequest, **kwargs: Any) -> Any:
        self.calls.append(("analyze", request, kwargs))
        return {"markup": None, "entities_lookup": None, "inference": None}

    async def entities_lookup(self, text: str, **kwargs: Any) -> Any:
        self.calls.append(("entities_lookup", text, kwargs))
        return {"text": text, "entities": []}


class FakeNlpClient:
    def __init__(self, token: str) -> None:
        self.token = token
        self.intents = FakeIntents()
        self.entities = FakeEntities()
        self.training = FakeTraining()
        self.inference = FakeInference()

    async def aclose(self) -> None:
        pass


class FakeFactory:
    def __init__(self) -> None:
        self.clients: dict[str, FakeNlpClient] = {}

    def public(self) -> Any:
        raise AssertionError("not expected")

    def web(self) -> Any:
        raise AssertionError("not expected")

    async def nlp_token(self, project_short_name: str) -> str:
        return f"token-{project_short_name}"

    def nlp_client(self, token: str) -> Any:
        client = FakeNlpClient(token)
        self.clients[token] = client
        return client

    def chat(self) -> Any:
        raise AssertionError("not expected")


def make_settings() -> MCPSettings:
    return MCPSettings(config=JaicpConfig(base_url="https://<host>"), public_token=None)


async def test_nlp_tools_registered_and_core_calls() -> None:
    factory = FakeFactory()
    server = create_server(make_settings(), factory=factory)
    async with create_connected_server_and_client_session(server) as session:
        names = {tool.name for tool in (await session.list_tools()).tools}
        assert {
            "intents_list",
            "intents_get",
            "intents_create",
            "intents_update",
            "intents_delete",
            "intents_search",
            "entities_list",
            "entities_get",
            "entities_create",
            "entities_update",
            "entities_delete",
            "entity_records_list",
            "entity_records_replace",
            "training_status",
            "training_start",
            "inference_simple",
            "inference_run",
            "inference_analyze",
            "entities_lookup",
        } <= names

        result = await session.call_tool("intents_list", {"project_short_name": "demo"})
        assert not result.isError
        assert result.structuredContent["items"][0]["path"] == "/hello"

        result = await session.call_tool(
            "intents_create", {"project_short_name": "demo", "payload": {"path": "/hello"}}
        )
        assert not result.isError
        assert isinstance(factory.clients["token-demo"].intents.calls[-1][1], IntentCreate)

        result = await session.call_tool(
            "intents_update",
            {"project_short_name": "demo", "intent_id": 2, "payload": {"answer": "ok"}},
        )
        assert not result.isError
        assert isinstance(factory.clients["token-demo"].intents.calls[-1][2], IntentUpdate)

        result = await session.call_tool(
            "intents_search",
            {"project_short_name": "demo", "criteria": {"path": "/hello"}},
        )
        assert not result.isError
        assert isinstance(factory.clients["token-demo"].intents.calls[-1][1], IntentSearchCriteria)

        result = await session.call_tool(
            "intents_delete", {"project_short_name": "demo", "intent_ids": [1, 2]}
        )
        assert not result.isError


async def test_entities_tools() -> None:
    factory = FakeFactory()
    server = create_server(make_settings(), factory=factory)
    async with create_connected_server_and_client_session(server) as session:
        result = await session.call_tool(
            "entities_list", {"project_short_name": "demo", "with_records_count": True}
        )
        assert not result.isError

        result = await session.call_tool(
            "entities_get", {"project_short_name": "demo", "entity_id": 1}
        )
        assert not result.isError
        result = await session.call_tool(
            "entities_get", {"project_short_name": "demo", "name": "menu"}
        )
        assert not result.isError
        for arguments in (
            {"project_short_name": "demo"},
            {"project_short_name": "demo", "entity_id": 1, "name": "menu"},
        ):
            result = await session.call_tool("entities_get", arguments)
            assert result.isError

        result = await session.call_tool(
            "entities_create",
            {"project_short_name": "demo", "payload": {"name": "menu", "type": "dictionary"}},
        )
        assert not result.isError
        assert isinstance(factory.clients["token-demo"].entities.calls[-1][1], NamedEntityCreate)

        result = await session.call_tool(
            "entities_update",
            {"project_short_name": "demo", "entity_id": 1, "payload": {"name": "menu2"}},
        )
        assert not result.isError
        assert isinstance(factory.clients["token-demo"].entities.calls[-1][2], NamedEntityUpdate)

        result = await session.call_tool(
            "entity_records_list",
            {"project_short_name": "demo", "entity_id": 1, "search_query": '{"q": 1}'},
        )
        assert not result.isError
        assert factory.clients["token-demo"].entities.calls[-1][2]["search_query"] == '{"q": 1}'

        result = await session.call_tool(
            "entity_records_replace",
            {
                "project_short_name": "demo",
                "entity_id": 1,
                "records": [{"type": "synonyms", "rule": ["a"], "value": "b"}],
            },
        )
        assert not result.isError
        records = factory.clients["token-demo"].entities.calls[-1][2]
        assert isinstance(records[0], EntityRecordInput)


async def test_training_and_inference_tools() -> None:
    factory = FakeFactory()
    server = create_server(make_settings(), factory=factory)
    async with create_connected_server_and_client_session(server) as session:
        result = await session.call_tool("training_status", {"project_short_name": "demo"})
        assert not result.isError
        assert "last_error" not in result.structuredContent["status"]
        result = await session.call_tool(
            "training_start", {"project_short_name": "demo", "incremental": False}
        )
        assert not result.isError
        assert factory.clients["token-demo"].training.calls[-1] == ("train", False)

        result = await session.call_tool(
            "inference_simple",
            {"project_short_name": "demo", "query": "hello", "timezone": '{"tz": 1}'},
        )
        assert not result.isError
        call = factory.clients["token-demo"].inference.calls[-1]
        assert call[1] == "hello" and call[2]["timezone"] == '{"tz": 1}'

        result = await session.call_tool(
            "inference_run",
            {"project_short_name": "demo", "request": {"phrase": {"text": "hello"}}},
        )
        assert not result.isError
        assert isinstance(factory.clients["token-demo"].inference.calls[-1][1], InferenceRequest)

        result = await session.call_tool(
            "inference_analyze",
            {"project_short_name": "demo", "request": {"data": {"phrase": {"text": "hello"}}}},
        )
        assert not result.isError
        assert isinstance(factory.clients["token-demo"].inference.calls[-1][1], AnalyzeRequest)

        result = await session.call_tool(
            "entities_lookup", {"project_short_name": "demo", "text": "hello"}
        )
        assert not result.isError


async def test_nlp_token_project_mismatch_rejected_before_network() -> None:
    settings = MCPSettings(
        config=JaicpConfig(base_url="https://<host>"),
        public_token=None,
        nlp_token=Secret("nlp-token"),
        nlp_project="a",
    )
    factory = DefaultClientFactory(settings.config, settings)
    server = create_server(settings, factory=factory)
    async with create_connected_server_and_client_session(server) as session:
        result = await session.call_tool("intents_list", {"project_short_name": "b"})
        assert result.isError
        text = "".join(getattr(block, "text", "") for block in result.content)
        assert "другого проекта" in text


async def test_bool_rejected_in_numeric_parameters() -> None:
    factory = FakeFactory()
    server = create_server(make_settings(), factory=factory)
    async with create_connected_server_and_client_session(server) as session:
        for name, arguments in (
            ("intents_delete", {"project_short_name": "demo", "intent_ids": True}),
            ("entities_get", {"project_short_name": "demo", "entity_id": True}),
            ("entity_records_list", {"project_short_name": "demo", "entity_id": 1, "page": True}),
        ):
            result = await session.call_tool(name, arguments)
            assert result.isError, name
    assert not factory.clients
