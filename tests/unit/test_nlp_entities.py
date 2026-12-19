"""Тесты EntitiesService: сущности, имена и записи словарей."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import ApiError, ConfigurationError, ModelDecodeError, NotFoundError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.nlp.entities import EntitiesService
from jaicp_api_client.nlp.models import (
    EntityRecord,
    EntityRecordInput,
    EntityRecordsPage,
    NamedEntity,
    NamedEntityCreate,
    NamedEntityUpdate,
)


def _entity_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "id": 7,
        "name": "menu",
        "type": "dictionary",
        "enabled": True,
        "priority": 7,
        "noSpelling": True,
        "noMorph": False,
        "phoneticSearch": True,
        "fuzzySearch": False,
        "client": False,
        "hidden": False,
        "shared": False,
        "itemsCount": None,
        "futureField": {"keep": 1},
    }
    payload.update(overrides)
    return payload


def _record_payload(record_id: int = 33) -> dict[str, Any]:
    return {
        "id": record_id,
        "type": "synonyms",
        "rule": ["пицца", "пиццы"],
        "value": "pizza",
        "clientId": "cli-1",
    }


def _page_payload() -> dict[str, Any]:
    return {
        "paging": {"pageNum": 0, "pageSize": 20, "totalCount": 1},
        "records": [_record_payload()],
    }


class Api:
    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.response: Any = None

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


async def _make(api: Api) -> tuple[EntitiesService, httpx.AsyncClient]:
    base = "https://jaicp.example"
    client = httpx.AsyncClient(transport=httpx.MockTransport(api.handler), base_url=base)
    transport = HttpTransport(base_url=base, config=JaicpConfig(base_url=base), client=client)
    return EntitiesService(transport), client


def _json_body(request: httpx.Request) -> Any:
    return json.loads(request.content)


async def test_list_get_names_and_create() -> None:
    api = Api()

    def handle(request: httpx.Request) -> Any:
        path = request.url.path
        if request.method == "GET" and path == "/entities":
            return [_entity_payload()]
        if request.method == "GET" and path == "/entities/7":
            return _entity_payload()
        if request.method == "GET" and path == "/entities-by-name/menu list":
            return {
                "entity": _entity_payload(name="menu list"),
                "records": [_record_payload()],
            }
        if request.method == "GET" and path == "/entities/get-by-names":
            return [_entity_payload(), _entity_payload(id=8, name="city")]
        if request.method == "GET" and path == "/entities/all-names":
            return ["menu", "city"]
        if request.method == "POST" and path == "/entities":
            body = _json_body(request)
            return httpx.Response(
                201, json=_entity_payload(id=99, **{k: v for k, v in body.items() if k != "id"})
            )
        raise AssertionError((request.method, path))

    api.response = handle
    service, client = await _make(api)
    async with client:
        entities = await service.list(with_records_count=True)
        default_entities = await service.list()
        entity = await service.get(7)
        by_name = await service.get_by_name("menu list")
        by_names = await service.get_by_names(["menu", "city"])
        names = await service.all_names()
        created = await service.create(NamedEntityCreate(name="drink", type="dictionary"))

    assert [item.name for item in entities] == ["menu"]
    assert isinstance(entities[0], NamedEntity)
    assert service is not None
    assert default_entities[0].id == 7
    assert entity.priority == 7
    assert by_name.entity.name == "menu list"
    assert by_name.records[0].value == "pizza"
    assert [item.name for item in by_names] == ["menu", "city"]
    assert names == ["menu", "city"]
    assert created.id == 99 and created.name == "drink"

    list_request = api.requests[0]
    assert list_request.url.params["withRecordsCount"] == "true"
    assert api.requests[1].url.params["withRecordsCount"] == "false"
    assert api.requests[4].url.params.get_list("names") == ["menu", "city"]
    assert _json_body(api.requests[6]) == {"name": "drink", "type": "dictionary"}


async def test_update_reads_merges_and_omits_read_only_fields() -> None:
    api = Api()
    current = _entity_payload()

    def handle(request: httpx.Request) -> Any:
        if request.method == "GET" and request.url.path == "/entities/7":
            return current
        if request.method == "PUT" and request.url.path == "/entities/7":
            body = _json_body(request)
            return {**current, **body}
        raise AssertionError((request.method, request.url.path))

    api.response = handle
    service, client = await _make(api)
    async with client:
        updated = await service.update(7, NamedEntityUpdate(priority=9, enabled=False))

    assert len(api.requests) == 2
    assert updated.priority == 9
    assert updated.enabled is False
    body = _json_body(api.requests[1])
    assert body["id"] == 7
    assert body["name"] == "menu"
    assert body["type"] == "dictionary"
    assert body["enabled"] is False
    assert body["priority"] == 9
    assert body["noSpelling"] is True
    assert body["noMorph"] is False
    assert body["phoneticSearch"] is True
    assert body["fuzzySearch"] is False
    assert body["client"] is False
    for read_only in ("hidden", "shared", "itemsCount", "futureField"):
        assert read_only not in body


async def test_delete_and_delete_by_names() -> None:
    api = Api()
    api.response = lambda request: httpx.Response(204)
    service, client = await _make(api)
    async with client:
        await service.delete(1)
        await service.delete([2, 3])
        await service.delete_by_names(["menu", "city"])

    assert [r.url.path for r in api.requests] == [
        "/entities/delete-multiple",
        "/entities/delete-multiple",
        "/entities/delete-multiple-by-name",
    ]
    assert [r.method for r in api.requests] == ["POST", "POST", "POST"]
    assert [_json_body(r) for r in api.requests] == [[1], [2, 3], ["menu", "city"]]


async def test_entity_validation_before_requests() -> None:
    api = Api()
    service, client = await _make(api)
    async with client:
        with pytest.raises(ConfigurationError):
            await service.get(0)
        with pytest.raises(ConfigurationError):
            await service.get_by_name("  ")
        with pytest.raises(ConfigurationError):
            await service.get_by_names([])
        with pytest.raises(ConfigurationError):
            await service.get_by_names(["menu", " "])
        with pytest.raises(ConfigurationError):
            await service.delete([])
        with pytest.raises(ConfigurationError):
            await service.delete([1, 0])
        with pytest.raises(ConfigurationError):
            await service.delete_by_names([])
        with pytest.raises(ConfigurationError):
            await service.delete_by_names(["menu", ""])
        with pytest.raises(ConfigurationError):
            await service.update(0, NamedEntityUpdate(priority=1))

    assert api.requests == []


async def test_entity_errors_and_bad_all_names_response() -> None:
    api = Api()
    api.response = lambda request: httpx.Response(
        400, json={"errors": [{"errorCode": "caila.entities.bad", "message": "bad"}]}
    )
    service, client = await _make(api)
    async with client:
        with pytest.raises(ApiError) as info:
            await service.list()
        assert "caila.entities.bad" not in str(info.value)

        api.response = lambda request: httpx.Response(404, json={})
        with pytest.raises(NotFoundError):
            await service.get(99)

        api.response = lambda request: {"not": "a list"}
        with pytest.raises(ModelDecodeError):
            await service.all_names()


# --- Записи словарей ---


async def test_records_list_by_id_and_name() -> None:
    api = Api()

    def handle(request: httpx.Request) -> Any:
        if request.method == "GET" and request.url.path == "/entities/7/records":
            return _page_payload()
        if request.method == "GET" and request.url.path == "/entities-by-names/menu list/records":
            return _page_payload()
        raise AssertionError((request.method, request.url.path))

    api.response = handle
    service, client = await _make(api)
    async with client:
        page = await service.list_records(7, page=2, size=50, search_query="пиц", client_id="cli-1")
        defaults = await service.list_records(7)
        by_name = await service.list_records_by_name(
            "menu list", page=1, size=10, search_query="x", client_id="cli-2"
        )

    assert isinstance(page, EntityRecordsPage)
    assert page.records[0].id == 33
    assert page.paging.page_size == 20
    first = api.requests[0]
    assert first.url.params["page"] == "2"
    assert first.url.params["size"] == "50"
    assert first.url.params["searchQuery"] == "пиц"
    assert first.url.params["clientId"] == "cli-1"
    second = api.requests[1]
    assert second.url.params["page"] == "0"
    assert second.url.params["size"] == "20"
    assert "searchQuery" not in second.url.params
    assert "clientId" not in second.url.params
    by = api.requests[2]
    assert by.url.path == "/entities-by-names/menu list/records"
    assert by.url.params["page"] == "1"
    assert by.url.params["size"] == "10"
    assert by.url.params["searchQuery"] == "x"
    assert by.url.params["clientId"] == "cli-2"
    assert defaults.records[0].type == "synonyms"
    assert by_name.records[0].id == 33


async def test_create_and_update_record_wrap_data_and_add_optional_client_id() -> None:
    api = Api()
    api.response = lambda request: httpx.Response(
        200 if request.method == "PUT" else 201, json=_record_payload()
    )
    record = EntityRecordInput(type="synonyms", rule=["пицца"], value="pizza")
    service, client = await _make(api)
    async with client:
        created = await service.create_record(7, record, client_id="cli-1")
        created_no_client = await service.create_record(7, record)
        updated = await service.update_record(7, 33, record, client_id="cli-2")

    assert isinstance(created, EntityRecord)
    assert created.id == 33
    assert isinstance(updated, EntityRecord)
    assert api.requests[0].url.path == "/entities/7/records"
    assert _json_body(api.requests[0]) == {
        "data": {"type": "synonyms", "rule": ["пицца"], "value": "pizza"},
        "clientId": "cli-1",
    }
    assert _json_body(api.requests[1]) == {
        "data": {"type": "synonyms", "rule": ["пицца"], "value": "pizza"}
    }
    assert api.requests[2].method == "PUT"
    assert api.requests[2].url.path == "/entities/7/records/33"
    assert _json_body(api.requests[2]) == {
        "data": {"type": "synonyms", "rule": ["пицца"], "value": "pizza"},
        "clientId": "cli-2",
    }
    assert created_no_client.id == 33


async def test_replace_records_allows_empty_list_and_client_id_in_body() -> None:
    api = Api()
    api.response = lambda request: (
        [] if _json_body(request)["data"] == [] else [_record_payload(1), _record_payload(2)]
    )
    record = EntityRecordInput(type="pattern", rule=["@menu"], value="pizza")
    service, client = await _make(api)
    async with client:
        replaced = await service.replace_records(7, [record, record], client_id="cli-1")
        emptied = await service.replace_records(7, [])

    assert [item.id for item in replaced] == [1, 2]
    assert emptied == []
    assert api.requests[0].method == "PUT"
    assert api.requests[0].url.path == "/entities/7/records"
    assert _json_body(api.requests[0]) == {
        "data": [
            {"type": "pattern", "rule": ["@menu"], "value": "pizza"},
            {"type": "pattern", "rule": ["@menu"], "value": "pizza"},
        ],
        "clientId": "cli-1",
    }
    assert _json_body(api.requests[1]) == {"data": []}


async def test_delete_records_puts_client_id_in_query_not_body() -> None:
    api = Api()
    api.response = lambda request: httpx.Response(204)
    service, client = await _make(api)
    async with client:
        await service.delete_records(7, 33, client_id="cli-1")
        await service.delete_records(7, [1, 2])
        await service.delete_records_by_name("menu", [3, 4], client_id="cli-2")
        await service.delete_records_by_name("menu", 5)

    paths = [r.url.path for r in api.requests]
    assert paths == [
        "/entities/7/records/delete-multiple",
        "/entities/7/records/delete-multiple",
        "/entities-by-names/menu/records/delete-multiple",
        "/entities-by-names/menu/records/delete-multiple",
    ]
    assert api.requests[0].url.params["clientId"] == "cli-1"
    assert _json_body(api.requests[0]) == [33]
    assert "clientId" not in api.requests[1].url.params
    assert _json_body(api.requests[1]) == [1, 2]
    assert api.requests[2].url.params["clientId"] == "cli-2"
    assert _json_body(api.requests[2]) == [3, 4]
    assert "clientId" not in api.requests[3].url.params
    assert _json_body(api.requests[3]) == [5]
    for request in api.requests:
        body = _json_body(request)
        assert isinstance(body, list)


async def test_records_by_name_create_update_replace() -> None:
    api = Api()
    api.response = lambda request: (
        [_record_payload()]
        if request.method == "PUT" and request.url.path.endswith("/records")
        else _record_payload()
    )
    record = EntityRecordInput(type="synonyms", rule=["пицца"], value="pizza")
    service, client = await _make(api)
    async with client:
        created = await service.create_record_by_name("menu list", record, client_id="cli-1")
        updated = await service.update_record_by_name("menu", 33, record)
        replaced = await service.replace_records_by_name("menu", [record], client_id="cli-2")

    assert created.id == 33
    assert updated.id == 33
    assert isinstance(replaced[0], EntityRecord)
    assert api.requests[0].method == "POST"
    assert api.requests[0].url.raw_path == b"/entities-by-names/menu%20list/records"
    assert _json_body(api.requests[0]) == {
        "data": {"type": "synonyms", "rule": ["пицца"], "value": "pizza"},
        "clientId": "cli-1",
    }
    assert api.requests[1].method == "PUT"
    assert api.requests[1].url.path == "/entities-by-names/menu/records/33"
    assert _json_body(api.requests[1]) == {
        "data": {"type": "synonyms", "rule": ["пицца"], "value": "pizza"}
    }
    assert api.requests[2].method == "PUT"
    assert api.requests[2].url.path == "/entities-by-name/menu/records"
    assert _json_body(api.requests[2]) == {
        "data": [{"type": "synonyms", "rule": ["пицца"], "value": "pizza"}],
        "clientId": "cli-2",
    }


async def test_upload_records_csv_multipart() -> None:
    api = Api()
    api.response = lambda request: [_record_payload()]
    content = b"type,rule,value\nsynonyms,\\u043f\\u0438\\u0446\\u0446\\u0430,pizza\n"
    service, client = await _make(api)
    async with client:
        uploaded = await service.upload_records_csv(7, content, filename="dict.csv")

    assert uploaded[0].id == 33
    request = api.requests[0]
    assert request.method == "POST"
    assert request.url.path == "/entities/7/records/upload"
    assert request.url.params["type"] == "zb-csv"
    assert "multipart/form-data" in request.headers["content-type"]
    assert b'filename="dict.csv"' in request.content
    assert content in request.content


async def test_records_validation_before_requests() -> None:
    api = Api()
    record = EntityRecordInput(type="synonyms", rule=["x"], value="y")
    service, client = await _make(api)
    async with client:
        with pytest.raises(ConfigurationError):
            await service.list_records(0)
        with pytest.raises(ConfigurationError):
            await service.list_records(7, page=-1)
        with pytest.raises(ConfigurationError):
            await service.list_records(7, size=0)
        with pytest.raises(ConfigurationError):
            await service.list_records_by_name(" ")
        with pytest.raises(ConfigurationError):
            await service.create_record(0, record)
        with pytest.raises(ConfigurationError):
            await service.update_record(7, 0, record)
        with pytest.raises(ConfigurationError):
            await service.delete_records(7, [])
        with pytest.raises(ConfigurationError):
            await service.delete_records(7, [1, -2])
        with pytest.raises(ConfigurationError):
            await service.upload_records_csv(0, b"x")
        with pytest.raises(ConfigurationError):
            await service.replace_records(7, "not-seq")  # type: ignore[arg-type]

    assert api.requests == []
