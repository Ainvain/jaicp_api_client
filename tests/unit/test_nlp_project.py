"""Тесты NlpProjectService: экспорт и импорт NLU-данных проекта."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import (
    ApiError,
    ModelDecodeError,
    NotFoundError,
    RateLimitError,
    ServerError,
)
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.project import ProjectSettings
from jaicp_api_client.nlp.models import (
    Intent,
    NamedEntityWithRecords,
    NluProjectData,
    NluProjectInfo,
    NluSystemEntity,
    SpellerEntry,
)
from jaicp_api_client.nlp.project import NlpProjectService


def _project_data_payload() -> dict[str, Any]:
    return {
        "project": {"id": "p-1", "name": "Demo", "folder": "folder-1"},
        "settings": {
            "language": "ru",
            "spellingCorrection": True,
            "classificationAlgorithm": "sts",
            "timezone": "Europe/Moscow",
        },
        "intents": [
            {
                "id": 10,
                "path": "/order",
                "answer": "ok",
                "description": "Заказ",
            }
        ],
        "entities": [
            {
                "entity": {
                    "id": None,
                    "name": "menu",
                    "type": "dictionary",
                    "priority": 7,
                    "noSpelling": True,
                },
                "records": [
                    {
                        "id": None,
                        "type": "synonyms",
                        "rule": ["пицца"],
                        "value": "pizza",
                    }
                ],
            }
        ],
        "enabledSystemEntities": ["DATE"],
        "spellerDictionary": [{"word": "пицца", "frequency": 42}],
        "systemEntities": [{"name": "DATE", "version": "1", "enabled": True}],
        "faq": [{"question": "q", "answer": "a"}],
        "skills": [{"name": "skill-1"}],
        "futureField": {"x": 1},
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


async def _make(api: Api) -> tuple[NlpProjectService, httpx.AsyncClient]:
    base = "https://jaicp.example"
    client = httpx.AsyncClient(transport=httpx.MockTransport(api.handler), base_url=base)
    transport = HttpTransport(base_url=base, config=JaicpConfig(base_url=base), client=client)
    return NlpProjectService(transport), client


def _json_body(request: httpx.Request) -> Any:
    return json.loads(request.content)


async def test_export_parses_settings_and_keeps_unknown_fields() -> None:
    api = Api()
    api.response = _project_data_payload()
    service, client = await _make(api)
    async with client:
        exported = await service.export()

    assert isinstance(exported, NluProjectData)
    assert isinstance(exported.project, NluProjectInfo)
    assert exported.project.id == "p-1"
    assert isinstance(exported.settings, ProjectSettings)
    assert exported.settings.language == "ru"
    assert exported.settings.spelling_correction is True
    assert isinstance(exported.intents[0], Intent)
    assert exported.intents[0].path == "/order"
    assert isinstance(exported.entities[0], NamedEntityWithRecords)
    assert exported.entities[0].entity.name == "menu"
    assert exported.entities[0].records[0].value == "pizza"
    assert exported.enabled_system_entities == ["DATE"]
    assert exported.speller_dictionary == [SpellerEntry(word="пицца", frequency=42)]
    assert exported.system_entities == [NluSystemEntity(name="DATE", version="1", enabled=True)]
    assert exported.faq == [{"question": "q", "answer": "a"}]
    assert exported.skills == [{"name": "skill-1"}]
    assert exported.model_extra == {"futureField": {"x": 1}}
    assert api.requests[0].method == "POST"
    assert api.requests[0].url.path == "/export"


async def test_import_data_round_trip_sends_full_body_with_extras() -> None:
    api = Api()

    def handle(request: httpx.Request) -> Any:
        if request.url.path == "/export":
            return _project_data_payload()
        if request.url.path == "/import":
            return _project_data_payload()
        raise AssertionError(request.url.path)

    api.response = handle
    service, client = await _make(api)
    async with client:
        exported = await service.export()
        restored = await service.import_data(exported)

    assert restored == exported
    import_request = api.requests[1]
    assert import_request.method == "POST"
    assert import_request.url.path == "/import"
    sent = _json_body(import_request)
    assert sent["project"] == {"id": "p-1", "name": "Demo", "folder": "folder-1"}
    assert sent["settings"]["spellingCorrection"] is True
    assert sent["intents"][0]["path"] == "/order"
    assert sent["entities"][0]["entity"]["name"] == "menu"
    assert sent["enabledSystemEntities"] == ["DATE"]
    assert sent["spellerDictionary"] == [{"word": "пицца", "frequency": 42}]
    assert sent["systemEntities"] == [{"name": "DATE", "version": "1", "enabled": True}]
    assert sent["faq"] == [{"question": "q", "answer": "a"}]
    assert sent["skills"] == [{"name": "skill-1"}]
    assert sent["futureField"] == {"x": 1}


async def test_project_service_maps_errors_and_bad_response() -> None:
    api = Api()
    service, client = await _make(api)
    async with client:
        api.response = lambda request: httpx.Response(
            400, json={"errors": [{"errorCode": "caila.project.bad", "message": "bad"}]}
        )
        with pytest.raises(ApiError) as info:
            await service.export()
        assert "caila.project.bad" not in str(info.value)

        api.response = lambda request: httpx.Response(404, json={})
        with pytest.raises(NotFoundError):
            await service.import_data(
                NluProjectData(
                    project=NluProjectInfo(id="p", name="n", folder="f"),
                    settings=ProjectSettings(),
                )
            )

        api.response = lambda request: httpx.Response(
            429, content=b"slow", headers={"Retry-After": "1"}
        )
        with pytest.raises(RateLimitError):
            await service.export()

        api.response = lambda request: httpx.Response(500, content=b"boom")
        with pytest.raises(ServerError):
            await service.export()

        api.response = lambda request: {"not": "project data"}
        with pytest.raises(ModelDecodeError):
            await service.export()


def test_import_docstring_warns_about_replacement() -> None:
    doc = NlpProjectService.import_data.__doc__ or ""
    assert "заменяет" in doc.lower()


async def test_export_accepts_null_intent_id() -> None:
    api = Api()
    payload = _project_data_payload()
    payload["intents"][0]["id"] = None
    api.response = payload
    service, client = await _make(api)
    async with client:
        exported = await service.export()

    assert exported.intents[0].path == "/order"
    assert exported.intents[0].id is None
