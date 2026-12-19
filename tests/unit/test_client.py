"""Тесты фасада PublicClient."""

from __future__ import annotations

import logging
from collections.abc import Callable

import httpx
import pytest

from jaicp_api_client.client import PublicClient
from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import ConfigurationError
from jaicp_api_client.http.auth import BearerAuth, WebSessionAuth
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.services.channels import ChannelService
from jaicp_api_client.services.projects import ProjectService
from jaicp_api_client.services.reporter import ReporterService

BASE = "https://jaicp.example"


def _channel_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "id": 11,
        "botId": "demo-11",
        "channelName": "Demo",
        "channelType": "CHAT_API",
        "accessToken": "access-secret-xyz",
        "isAutoDeploy": False,
        "isRemoved": False,
        "isAutoCreated": False,
        "isBlocked": False,
        "creationTime": "2026-01-15T10:00:00Z",
        "modificationTime": "2026-01-15T10:00:00Z",
        "createdBy": 1001,
        "customData": {
            "extraProvider": {"secret": "provider-secret-xyz"}  # pragma: allowlist secret
        },  # pragma: allowlist secret
    }
    payload.update(overrides)
    return payload


def _transport(handler: Callable[[httpx.Request], httpx.Response]) -> HttpTransport:
    client = httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler))
    return HttpTransport(base_url=BASE, config=JaicpConfig(base_url=BASE), client=client)


def test_init_creates_services() -> None:
    client = PublicClient(config=JaicpConfig(base_url=BASE), auth=BearerAuth("token-abc"))

    assert isinstance(client.projects, ProjectService)
    assert isinstance(client.channels, ChannelService)
    assert isinstance(client.reporter, ReporterService)


def test_init_rejects_non_bearer_auth() -> None:
    web_auth = WebSessionAuth("user@example.invalid", "password")

    with pytest.raises(ConfigurationError):
        PublicClient(config=JaicpConfig(base_url=BASE), auth=web_auth)


async def test_from_transport_uses_given_transport_and_does_not_close_it() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"items": [_channel_payload()]})

    transport = _transport(handler)
    client = PublicClient.from_transport(transport)

    channels = await client.channels.list(7)
    await client.aclose()

    assert [channel.id for channel in channels] == [11]
    assert transport._client.is_closed is False  # type: ignore[attr-defined]


async def test_context_manager_closes_owned_transport() -> None:
    async with PublicClient(config=JaicpConfig(base_url=BASE), auth=BearerAuth("token")) as client:
        assert isinstance(client, PublicClient)
        owned = client._transport  # type: ignore[attr-defined]

    assert owned._client.is_closed is True  # type: ignore[attr-defined]


async def test_logs_do_not_contain_tokens_or_custom_data_secrets(
    caplog: pytest.LogCaptureFixture,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_channel_payload())

    client = PublicClient.from_transport(_transport(handler))
    caplog.set_level(logging.DEBUG, logger="jaicp_api_client")

    channel = await client.channels.get(11)

    assert channel.id == 11
    assert "access-secret-xyz" not in caplog.text
    assert "provider-secret-xyz" not in caplog.text


async def test_async_events_and_deploy_services_are_bound() -> None:
    from jaicp_api_client.models.deploy import DeployRequest
    from jaicp_api_client.services.async_events import AsyncEventService
    from jaicp_api_client.services.deploy import DeployService

    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path == "/api/v1/async/events":
            return httpx.Response(200, json={"response": []})
        if request.url.path == "/api/v1/async/bot-channels/deploy":
            return httpx.Response(200, headers={"Z-Request-id": "req-1"})
        return httpx.Response(500)

    transport = _transport(handler)
    client = PublicClient.from_transport(transport)

    assert isinstance(client.async_events, AsyncEventService)
    assert isinstance(client.deploy, DeployService)
    assert client.async_events._transport is transport  # type: ignore[attr-defined]
    assert client.deploy._transport is transport  # type: ignore[attr-defined]

    events = await client.async_events.get_events(request_id="req-1")
    handle = await client.deploy.deploy(DeployRequest(project_short_name="demo", bot_id="demo-bot"))

    assert events == []
    assert handle.request_id == "req-1"
    assert [request.url.path for request in seen] == [
        "/api/v1/async/events",
        "/api/v1/async/bot-channels/deploy",
    ]


async def test_reporter_service_is_bound_and_uses_client_transport() -> None:
    import jaicp_api_client.services as services

    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=[])

    transport = _transport(handler)
    client = PublicClient.from_transport(transport)

    assert isinstance(client.reporter, ReporterService)
    assert client.reporter._transport is transport  # type: ignore[attr-defined]
    assert "ReporterService" in services.__all__

    filters = await client.reporter.list_filters("SESSIONS")
    assert filters == []
    assert [(request.method, request.url.path) for request in seen] == [
        ("GET", "/api/v1/reporter/filters")
    ]
