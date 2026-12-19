"""Тесты AsyncEventService (GET /api/v1/async/events)."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import ConfigurationError, ModelDecodeError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.deploy import AsyncEvent
from jaicp_api_client.services.async_events import AsyncEventService


def _event_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "isOk": True,
        "requestId": "req-1",
        "isAsync": True,
        "requestTime": "2026-12-19 07:52:09.346",
        "responseTime": "2026-12-19 07:52:09.545",
        "payload": {"status": "ok"},
        "error": None,
    }
    payload.update(overrides)
    return payload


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
        return httpx.Response(200, json=spec)


async def _make(api: Api, **config_overrides: Any) -> tuple[AsyncEventService, httpx.AsyncClient]:
    base = "https://jaicp.example"
    config = JaicpConfig(base_url=base, **config_overrides)
    client = httpx.AsyncClient(transport=httpx.MockTransport(api.handler), base_url=base)
    transport = HttpTransport(base_url=base, config=config, client=client)
    return AsyncEventService(transport), client


async def test_get_events_sends_query_parses_events_and_sets_read_timeout() -> None:
    api = Api()
    api.response = {"response": [_event_payload()]}
    service, client = await _make(
        api, read_timeout=2.0, connect_timeout=1.0, write_timeout=3.0, pool_timeout=4.0
    )
    async with client:
        events = await service.get_events(
            request_id="req-1", timeout=10, start_time=1_700_000_000_000
        )

    assert len(events) == 1
    assert isinstance(events[0], AsyncEvent)
    assert events[0].is_ok is True
    assert events[0].request_id == "req-1"
    request = api.requests[0]
    assert request.method == "GET"
    assert request.url.path == "/api/v1/async/events"
    assert request.url.params["requestId"] == "req-1"
    assert request.url.params["timeout"] == "10"
    assert request.url.params["startTime"] == "1700000000000"
    assert request.extensions["timeout"] == {
        "connect": 1.0,
        "read": 15.0,
        "write": 3.0,
        "pool": 4.0,
    }


async def test_get_events_does_not_lower_configured_read_timeout() -> None:
    api = Api()
    api.response = {"response": []}
    service, client = await _make(api, read_timeout=30.0)
    async with client:
        result = await service.get_events(request_id="req-1", timeout=0)

    assert result == []
    assert api.requests[0].url.params["timeout"] == "0"
    assert api.requests[0].extensions["timeout"]["read"] == 30.0


async def test_get_events_without_optional_params_omits_query() -> None:
    api = Api()
    api.response = {"response": []}
    service, client = await _make(api)
    async with client:
        assert await service.get_events() == []

    request = api.requests[0]
    assert "requestId" not in request.url.params
    assert "timeout" not in request.url.params
    assert "startTime" not in request.url.params


async def test_get_events_parses_stringified_response() -> None:
    api = Api()
    service, client = await _make(api)
    async with client:
        api.response = {"response": "[]"}
        assert await service.get_events() == []
        api.response = {"response": json.dumps([_event_payload(requestId="req-2")])}
        events = await service.get_events(request_id="req-2")

    assert [event.request_id for event in events] == ["req-2"]


async def test_get_events_validation_before_requests() -> None:
    api = Api()
    service, client = await _make(api)
    async with client:
        for kwargs in (
            {"request_id": ""},
            {"request_id": "   "},
            {"request_id": 123},
            {"timeout": -1},
            {"timeout": True},
            {"timeout": 1.5},
            {"timeout": "3"},
            {"start_time": -1},
            {"start_time": True},
            {"start_time": "1700000000000"},
        ):
            with pytest.raises(ConfigurationError):
                await service.get_events(**kwargs)  # type: ignore[arg-type]

    assert api.requests == []


@pytest.mark.parametrize(
    "bad",
    [
        [],
        {},
        {"response": None},
        {"response": {"a": 1}},
        {"response": "not-json"},
        {"response": json.dumps({"not": "list"})},
        {"response": [{"isOk": "bad"}]},
    ],
)
async def test_get_events_rejects_bad_response_without_raw_values(bad: Any) -> None:
    api = Api()
    api.response = bad
    service, client = await _make(api)
    async with client:
        with pytest.raises(ModelDecodeError) as info:
            await service.get_events()

    message = str(info.value)
    assert "not-json" not in message
    assert "bad" not in message
    assert info.value.model in {"AsyncResponses", "list[AsyncEvent]"}


def test_async_event_service_exported_from_services_package() -> None:
    import jaicp_api_client.services as services

    assert "AsyncEventService" in services.__all__
    assert services.AsyncEventService is AsyncEventService


async def test_get_events_without_timeout_preserves_client_default_timeout() -> None:
    api = Api()
    api.response = {"response": []}
    base = "https://jaicp.example"
    config = JaicpConfig(base_url=base, read_timeout=2.0)
    default_timeout = httpx.Timeout(1.0, connect=2.0, write=3.0, pool=4.0)
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(api.handler),
        base_url=base,
        timeout=default_timeout,
    )
    transport = HttpTransport(base_url=base, config=config, client=client)
    service = AsyncEventService(transport)
    async with client:
        await service.get_events()

    assert api.requests[0].extensions["timeout"] == {
        "connect": 2.0,
        "read": 1.0,
        "write": 3.0,
        "pool": 4.0,
    }
