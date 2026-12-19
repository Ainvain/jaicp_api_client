"""Тесты IntentsService (NLP Direct API)."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import (
    ApiError,
    ConfigurationError,
    ModelDecodeError,
    NotFoundError,
)
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.nlp.intents import IntentsService
from jaicp_api_client.nlp.models import (
    Intent,
    IntentCreate,
    IntentSearchCriteria,
    IntentSummary,
    IntentUpdate,
)


def _intent_payload() -> dict[str, Any]:
    return {
        "id": 10,
        "path": "/order",
        "description": "Старое описание",
        "answer": "Старый ответ",
        "customData": '{"old": true}',
        "enabled": True,
        "phrases": [{"text": "заказать пиццу"}],
        "patterns": ["заказать @dish"],
        "slots": [
            {
                "name": "dish",
                "entity": "menu",
                "required": True,
                "prompts": ["Что заказать?"],
                "array": False,
            }
        ],
        "priority": 5,
        "shared": False,
        "classificationRules": {"refs": ["/pizza"]},
    }


def _summary_payload() -> dict[str, Any]:
    return {
        "id": 10,
        "path": "/order",
        "enabled": True,
        "itemsCount": 2,
        "stagedPhrases": [0],
    }


class Api:
    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.response: httpx.Response | Any = None

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        spec = self.response
        if callable(spec):
            result = spec(request)
            if isinstance(result, httpx.Response):
                return result
            return httpx.Response(200, json=result)
        if isinstance(spec, httpx.Response):
            spec.request = request
            return spec
        return httpx.Response(200, json=spec)


async def _make(api: Api) -> tuple[IntentsService, httpx.AsyncClient]:
    base = "https://jaicp.example"
    client = httpx.AsyncClient(transport=httpx.MockTransport(api.handler), base_url=base)
    transport = HttpTransport(base_url=base, config=JaicpConfig(base_url=base), client=client)
    return IntentsService(transport), client


def _json_body(request: httpx.Request) -> Any:
    return json.loads(request.content)


async def test_list_get_and_create() -> None:
    api = Api()

    def handle(request: httpx.Request) -> Any:
        if request.method == "GET" and request.url.path == "/intents":
            return [_summary_payload()]
        if request.method == "GET" and request.url.path == "/intents/10":
            return _intent_payload()
        if request.method == "POST" and request.url.path == "/intents":
            created = _intent_payload()
            created.update(_json_body(request))
            return httpx.Response(201, json=created)
        raise AssertionError((request.method, request.url.path))

    api.response = handle
    service, client = await _make(api)
    async with client:
        summaries = await service.list()
        intent = await service.get(10)
        created = await service.create(IntentCreate(path="/order"))

    assert isinstance(summaries[0], IntentSummary)
    assert summaries[0].path == "/order"
    assert isinstance(intent, Intent)
    assert intent.id == 10
    assert isinstance(created, Intent)
    assert created.path == "/order"
    assert _json_body(api.requests[2]) == {"path": "/order"}


async def test_create_rejects_bad_intent_path() -> None:
    api = Api()
    service, client = await _make(api)
    async with client:
        with pytest.raises(ConfigurationError):
            await service.create(IntentCreate(path="order"))

    assert api.requests == []


async def test_get_by_paths_sends_repeated_query_params() -> None:
    api = Api()
    api.response = [_intent_payload(), {**_intent_payload(), "id": 11, "path": "/pizza"}]
    service, client = await _make(api)
    async with client:
        items = await service.get_by_paths(["/order", "/pizza"])

    request = api.requests[0]
    assert request.method == "GET"
    assert request.url.path == "/intents/get-by-paths"
    assert request.url.params.get_list("paths") == ["/order", "/pizza"]
    assert [item.path for item in items] == ["/order", "/pizza"]

    with pytest.raises(ConfigurationError):
        await service.get_by_paths([])
    with pytest.raises(ConfigurationError):
        await service.get_by_paths(["/order", "pizza"])


async def test_search_sends_only_set_fields() -> None:
    api = Api()
    api.response = [_summary_payload()]
    service, client = await _make(api)
    async with client:
        result = await service.search(IntentSearchCriteria(path="/ord", answer="ответ"))

    request = api.requests[0]
    assert request.method == "POST"
    assert request.url.path == "/intents/search"
    assert _json_body(request) == {"path": "/ord", "answer": "ответ"}
    assert result[0].id == 10


async def test_update_reads_merges_and_sends_all_writable_fields() -> None:
    api = Api()
    current = {**_intent_payload(), "futureField": {"keep": 1}}
    current["description"] = "Старое описание"

    def handle(request: httpx.Request) -> Any:
        if request.method == "GET" and request.url.path == "/intents/10":
            return current
        if request.method == "POST" and request.url.path == "/intents/10/recursive-update":
            body = _json_body(request)
            return {
                "updatedIntent": {**_intent_payload(), "answer": body["answer"]},
                "affectedRecords": [_summary_payload()],
            }
        raise AssertionError((request.method, request.url.path))

    api.response = handle
    service, client = await _make(api)
    async with client:
        result = await service.update(10, IntentUpdate(answer="Новый ответ"))

    assert len(api.requests) == 2
    assert result.updated_intent.answer == "Новый ответ"
    assert result.affected_records[0].id == 10
    body = _json_body(api.requests[1])
    assert body["id"] == 10
    assert body["path"] == "/order"
    assert body["description"] == "Старое описание"
    assert body["answer"] == "Новый ответ"
    assert body["customData"] == '{"old": true}'
    assert body["enabled"] is True
    assert body["phrases"] == [{"text": "заказать пиццу"}]
    assert body["patterns"] == ["заказать @dish"]
    assert body["slots"][0]["name"] == "dish"
    assert body["priority"] == 5
    assert body["classificationRules"] == {"refs": ["/pizza"]}
    assert "shared" not in body
    assert "futureField" not in body


async def test_update_omits_absent_priority_and_classification_rules() -> None:
    api = Api()
    current = {
        "id": 10,
        "path": "/order",
        "description": "Описание",
    }

    def handle(request: httpx.Request) -> Any:
        if request.method == "GET":
            return current
        return {
            "updatedIntent": {**current, "enabled": False},
            "affectedRecords": [],
        }

    api.response = handle
    service, client = await _make(api)
    async with client:
        await service.update(10, IntentUpdate(enabled=False))

    body = _json_body(api.requests[1])
    assert "priority" not in body
    assert "classificationRules" not in body
    assert body["enabled"] is False
    assert body["answer"] is None
    assert body["description"] == "Описание"


async def test_update_validates_path_and_id_before_requests() -> None:
    api = Api()
    service, client = await _make(api)
    api2 = Api()
    service2, client2 = await _make(api2)
    async with client2:
        with pytest.raises(ConfigurationError):
            await service2.get(0)
        with pytest.raises(ConfigurationError):
            await service2.get(-1)
    assert api2.requests == []

    async with client:
        with pytest.raises(ConfigurationError):
            await service.update(0, IntentUpdate(answer="x"))
        with pytest.raises(ConfigurationError):
            await service.update(10, IntentUpdate(path="bad"))

    assert api.requests == []


async def test_delete_single_list_and_validation() -> None:
    api = Api()
    api.response = lambda request: httpx.Response(204)
    service, client = await _make(api)
    async with client:
        await service.delete(1)
        await service.delete([2, 3])

    assert [r.method for r in api.requests] == ["POST", "POST"]
    assert [r.url.path for r in api.requests] == [
        "/intents/delete-multiple",
        "/intents/delete-multiple",
    ]
    assert [_json_body(r) for r in api.requests] == [[1], [2, 3]]

    with pytest.raises(ConfigurationError):
        await service.delete([])
    with pytest.raises(ConfigurationError):
        await service.delete(0)
    with pytest.raises(ConfigurationError):
        await service.delete([1, -2])


async def test_delete_by_paths_and_validation() -> None:
    api = Api()
    api.response = lambda request: httpx.Response(204)
    service, client = await _make(api)
    async with client:
        await service.delete_by_paths(["/order", "/order/child"])

    request = api.requests[0]
    assert request.method == "POST"
    assert request.url.path == "/intents/delete-multiple-by-paths"
    assert _json_body(request) == ["/order", "/order/child"]

    with pytest.raises(ConfigurationError):
        await service.delete_by_paths([])
    with pytest.raises(ConfigurationError):
        await service.delete_by_paths(["order"])


async def test_export_and_import_file_bytes_and_models() -> None:
    api = Api()
    exported = b'[{"path": "/order"}]'
    summaries = [_summary_payload()]

    def handle(request: httpx.Request) -> Any:
        if request.method == "GET" and request.url.path == "/intents/export-file":
            return httpx.Response(
                200, content=exported, headers={"content-type": "application/octet-stream"}
            )
        if request.method == "POST" and request.url.path == "/intents/import":
            return httpx.Response(200, json=summaries)
        raise AssertionError((request.method, request.url.path))

    api.response = handle
    service, client = await _make(api)
    async with client:
        file_bytes = await service.export_file()
        imported_bytes = await service.import_file(file_bytes, strategy="merge")
        imported_models = await service.import_file(
            [IntentCreate(path="/order"), Intent(id=10, path="/other")]
        )

    assert file_bytes == exported
    export_request = api.requests[0]
    assert export_request.headers["accept"] == "application/octet-stream"
    assert [item.path for item in imported_bytes] == ["/order"]
    assert [item.path for item in imported_models] == ["/order"]

    import_bytes = api.requests[1]
    assert import_bytes.url.params["strategy"] == "merge"
    assert "multipart/form-data" in import_bytes.headers["content-type"]
    assert exported in import_bytes.content
    assert b'filename="intents.json"' in import_bytes.content

    import_models = api.requests[2]
    assert import_models.url.params["strategy"] == "overwrite"
    assert b'[{"path": "/order"}' in import_models.content
    assert b'{"id": 10, "path": "/other"}' in import_models.content


async def test_errors_are_mapped_and_response_validated() -> None:
    api = Api()
    api.response = lambda request: httpx.Response(
        400, json={"errors": [{"errorCode": "caila.intents.bad", "message": "bad"}]}
    )
    service, client = await _make(api)
    async with client:
        with pytest.raises(ApiError) as bad:
            await service.list()
        assert "caila.intents.bad" not in str(bad.value)

        api.response = lambda request: httpx.Response(404, json={"error": "not found"})
        with pytest.raises(NotFoundError):
            await service.get(999)

        api.response = lambda request: httpx.Response(405, json={"error": 405})
        with pytest.raises(ApiError):
            await service.get(10)

        api.response = lambda request: {"not": "a list"}
        with pytest.raises(ModelDecodeError):
            await service.list()
