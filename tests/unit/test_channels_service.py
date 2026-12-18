"""Тесты ChannelService через HttpTransport и httpx.MockTransport."""

from __future__ import annotations

import json
from collections.abc import Callable

import httpx
import pytest

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import (
    ApiError,
    AuthenticationError,
    ConfigurationError,
    ModelDecodeError,
    NotFoundError,
    ServerError,
)
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.channel import ChannelCreate, ChannelUpdate, RepositoryReference
from jaicp_api_client.models.project import ProjectSettings
from jaicp_api_client.services.channels import ChannelService

BASE = "https://jaicp.example"


def _channel_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "id": 11,
        "botId": "demo-11",
        "channelName": "Demo",
        "channelType": "CHAT_API",
        "accessToken": "channel-access-token",
        "verifyToken": None,
        "applicationToken": None,
        "isAutoDeploy": False,
        "repositoryReference": {"type": "BRANCH", "value": "master"},
        "isRemoved": False,
        "isAutoCreated": False,
        "isBlocked": False,
        "creationTime": "2026-01-15T10:00:00Z",
        "modificationTime": "2026-01-15T10:00:00Z",
        "createdBy": 1001,
    }
    payload.update(overrides)
    return payload


def _service(handler: Callable[[httpx.Request], httpx.Response]) -> ChannelService:
    client = httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler))
    transport = HttpTransport(base_url=BASE, config=JaicpConfig(base_url=BASE), client=client)
    return ChannelService(transport)


def _json(data: object, status: int = 200) -> httpx.Response:
    return httpx.Response(status, json=data)


async def test_list_passes_project_id_and_parses_items() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json({"items": [_channel_payload()]})

    channels = await _service(handler).list(7)

    assert seen[0].method == "GET"
    assert seen[0].url.path == "/api/v1/bot-channels"
    assert dict(seen[0].url.params) == {"projectId": "7"}
    assert [channel.id for channel in channels] == [11]


@pytest.mark.parametrize(
    "data",
    [{"channels": []}, {"items": "oops"}, {"items": [{"id": "x"}]}, []],
)
async def test_list_reports_bad_envelope_as_channel_list(data: object) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return _json(data)

    with pytest.raises(ModelDecodeError) as exc_info:
        await _service(handler).list(7)

    error = exc_info.value
    assert error.model == "ChannelList"
    if isinstance(data, dict) and "items" in data:
        assert error.field_path is not None
        assert error.field_path.startswith("items")


async def test_list_rejects_bad_project_id() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    for bad in (0, -1):
        with pytest.raises(ConfigurationError):
            await _service(handler).list(bad)


async def test_get_builds_path_and_validates_id() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json(_channel_payload())

    channel = await _service(handler).get(11)

    assert channel.id == 11
    assert seen[0].url.path == "/api/v1/bot-channels/11"

    with pytest.raises(ConfigurationError):
        await _service(handler).get(0)


async def test_get_by_bot_id_quotes_segment() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json(_channel_payload())

    await _service(handler).get_by_bot_id("demo 11")

    assert seen[0].url.raw_path == b"/api/v1/bot-channels/demo%2011/by-bot-id"


@pytest.mark.parametrize("bot_id", ["", "   ", ".", "..", "a/b", "a\\b"])
async def test_get_by_bot_id_rejects_bad_segment(bot_id: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    with pytest.raises(ConfigurationError):
        await _service(handler).get_by_bot_id(bot_id)


async def test_create_passes_project_id_and_body() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json(_channel_payload())

    channel = await _service(handler).create(
        7,
        ChannelCreate(
            channel_type="CHAT_API",
            channel_name="Demo",
            repository_reference=RepositoryReference(type="BRANCH", value="main"),
        ),
    )

    assert channel.id == 11
    assert seen[0].method == "POST"
    assert seen[0].url.path == "/api/v1/bot-channels"
    assert dict(seen[0].url.params) == {"projectId": "7"}
    assert json.loads(seen[0].content) == {
        "channelType": "CHAT_API",
        "channelName": "Demo",
        "repositoryReference": {"type": "BRANCH", "value": "main"},
    }


async def test_create_validates_project_id_and_type() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    service = _service(handler)
    with pytest.raises(ConfigurationError):
        await service.create(0, ChannelCreate(channel_type="CHAT_API"))
    with pytest.raises(ConfigurationError):
        await service.create(7, ChannelCreate(channel_type="  "))


async def test_delete_returns_channel() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json(_channel_payload(isRemoved=True))

    deleted = await _service(handler).delete(11)

    assert deleted.is_removed is True
    assert seen[0].method == "DELETE"
    assert seen[0].url.path == "/api/v1/bot-channels/11"


async def test_delete_validates_id() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    with pytest.raises(ConfigurationError):
        await _service(handler).delete(-3)


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (400, ApiError),
        (401, AuthenticationError),
        (404, NotFoundError),
        (500, ServerError),
    ],
)
async def test_errors_are_propagated(status: int, expected: type[Exception]) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json={"error": "x", "message": "y"})

    with pytest.raises(expected):
        await _service(handler).get(11)


async def test_update_merges_required_fields_into_put() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.method == "GET":
            return _json(_channel_payload(isCheckStatus=None, massMessagingRestricted=False))
        body = json.loads(request.content)
        return _json(_channel_payload(channelName=body["channelName"]))

    updated = await _service(handler).update(
        11,
        ChannelUpdate(
            channel_name="Renamed",
            repository_reference=RepositoryReference(type="BRANCH", value="main"),
            is_auto_deploy=True,
        ),
    )

    assert updated.channel_name == "Renamed"
    assert seen[0].method == "GET"
    assert seen[0].url.path == "/api/v1/bot-channels/11"
    assert seen[1].method == "PUT"
    assert seen[1].url.path == "/api/v1/bot-channels/11"
    assert json.loads(seen[1].content) == {
        "accessToken": "channel-access-token",
        "channelName": "Renamed",
        "repositoryReference": {"type": "BRANCH", "value": "main"},
        "isAutoDeploy": True,
    }


async def test_update_does_not_send_read_only_or_unknown_fields() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.method == "GET":
            return _json(_channel_payload())
        return _json(_channel_payload())

    await _service(handler).update(11, ChannelUpdate(is_block=True))

    body = json.loads(seen[1].content)
    assert body == {"accessToken": "channel-access-token", "channelName": "Demo", "isBlock": True}
    assert "id" not in body
    assert "isCheckStatus" not in body
    assert "creationTime" not in body


async def test_update_none_for_name_and_token_means_do_not_change() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json(_channel_payload())

    await _service(handler).update(11, ChannelUpdate(channel_name=None, access_token=None))

    assert json.loads(seen[1].content) == {
        "accessToken": "channel-access-token",
        "channelName": "Demo",
    }


async def test_update_explicit_none_for_other_fields_sends_null() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json(_channel_payload())

    await _service(handler).update(11, ChannelUpdate(operator_channel_id=None))

    assert json.loads(seen[1].content) == {
        "accessToken": "channel-access-token",
        "channelName": "Demo",
        "operatorChannelId": None,
    }


async def test_update_rejects_empty_access_token() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json(_channel_payload())

    with pytest.raises(ConfigurationError):
        await _service(handler).update(11, ChannelUpdate(access_token=""))

    assert seen == []


async def test_update_overrides_access_token_and_validates_id() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json(_channel_payload())

    await _service(handler).update(11, ChannelUpdate(access_token="new-token-2"))

    assert json.loads(seen[1].content)["accessToken"] == "new-token-2"

    with pytest.raises(ConfigurationError):
        await _service(handler).update(0, ChannelUpdate(is_auto_deploy=True))


async def test_update_uses_project_settings_alias_inside_telephony() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json(_channel_payload())

    channel = await _service(handler).update(
        11,
        ChannelUpdate(
            telephony_params={
                "config": {
                    "asr": {"asrType": "YANDEX"},
                    "projectSettings": {"language": "ru"},
                }
            }
        ),
    )

    assert channel.id == 11
    body = json.loads(seen[1].content)
    assert body["telephonyParams"]["config"] == {
        "asr": {"asrType": "YANDEX"},
        "projectSettings": {"language": "ru"},
    }
    assert ProjectSettings.model_validate({"language": "ru"}).language == "ru"
