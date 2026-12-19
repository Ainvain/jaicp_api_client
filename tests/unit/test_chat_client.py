"""Тесты клиента Chat API."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import quote

import httpx
import pytest

from jaicp_api_client.chat import ChatClient
from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import (
    AuthenticationError,
    ChatChannelNotFoundError,
    ChatPlatformError,
    ChatStateNotFoundError,
    ChatValidationError,
    ConfigurationError,
    ModelDecodeError,
    ResponseDecodeError,
    TransportError,
)
from jaicp_api_client.http.auth import BearerAuth, WebSessionAuth
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.chat import (
    ChatClientInfo,
    ChatEvent,
    ChatEventsPage,
    ChatHistoryMessage,
    ChatHistoryPage,
    ChatQuestion,
    ChatRequest,
    ChatResponse,
    ChatState,
)
from jaicp_api_client.secrets import Secret

BASE = "https://api.example"
CHAT_BASE = "https://chat.example"
TOKEN = "channel-token-secret"
UNIFIED_TOKEN = "unified-token-secret"


def _transport(
    handler: Callable[[httpx.Request], object],
    *,
    base_url: str = BASE,
    auth: BearerAuth | None = None,
) -> HttpTransport:
    client = httpx.AsyncClient(
        base_url=base_url,
        transport=httpx.MockTransport(handler),  # type: ignore[arg-type]
    )
    return HttpTransport(
        base_url=base_url,
        config=JaicpConfig(base_url=BASE, chat_base_url=CHAT_BASE, max_retries=0),
        auth=auth,
        client=client,
    )


def _response_payload() -> dict[str, Any]:
    return {
        "token": TOKEN,
        "clientId": "client-1",
        "questionId": "question-1",
        "data": {
            "nlpClass": "/Hello",
            "confidence": 0.9,
            "answer": "hello-ok",
            "replies": [{"type": "text", "text": "hello-ok", "state": "/Hello"}],
            "newSessionStarted": True,
            "transitionHistory": ["/Hello"],
            "stateHistory": ["/Hello"],
            "isNewClient": True,
            "isNeedToSaveToReporter": True,
            "endSession": False,
            "messageTimestamp": 1797694778498,
        },
        "timestamp": "2026-12-19T15:39:38.501",
        "blockForm": False,
        "status": "SENT",
    }


@pytest.mark.parametrize(
    "token",
    [
        123,
        Secret(""),
        Secret(None),
        "",
        "   ",
        " a ",
        "a b",
        "a/b",
        "a\\b",
        "a?b",
        "a#b",
        "a%b",
        "a\nb",
        ".",
        "..",
    ],
)
def test_rejects_invalid_channel_token(token: object) -> None:
    transport = _transport(lambda request: httpx.Response(200, json={}))

    with pytest.raises(ConfigurationError):
        ChatClient.from_transport(transport, token=token)  # type: ignore[arg-type]


def test_channel_mode_requires_chat_base_url() -> None:
    with pytest.raises(ConfigurationError):
        ChatClient(config=JaicpConfig(base_url=BASE), token=TOKEN)


def test_rejects_invalid_config_and_auth() -> None:
    transport = _transport(lambda request: httpx.Response(200, json={}))

    with pytest.raises(ConfigurationError):
        ChatClient(config="bad", token=TOKEN)  # type: ignore[arg-type]
    with pytest.raises(ConfigurationError):
        ChatClient.from_transport(transport, token=TOKEN, unified="yes")  # type: ignore[arg-type]
    with pytest.raises(ConfigurationError):
        ChatClient(
            config=JaicpConfig(base_url=BASE),
            token=TOKEN,
            auth=WebSessionAuth("user@example.invalid", "password"),  # type: ignore[arg-type]
        )


def test_constructor_modes_paths_and_repr() -> None:
    channel = ChatClient(
        config=JaicpConfig(base_url=BASE, chat_base_url=CHAT_BASE),
        token="abcd:efgh",
    )
    assert channel._prefix == "/chatapi/abcd:efgh"  # type: ignore[attr-defined]
    assert channel._transport._base_url == CHAT_BASE  # type: ignore[attr-defined]
    assert repr(channel) == "ChatClient()"
    assert "abcd:efgh" not in repr(channel)

    unified = ChatClient(
        config=JaicpConfig(base_url=BASE),
        token=Secret(TOKEN),
        auth=BearerAuth(UNIFIED_TOKEN),
    )
    assert unified._prefix == "/api/v1/messaging/chatapi"  # type: ignore[attr-defined]
    assert unified._transport._base_url == BASE  # type: ignore[attr-defined]
    assert repr(unified) == "ChatClient()"


async def test_channel_mode_sends_path_token_and_no_auth_header() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_response_payload())

    transport = _transport(handler)
    client = ChatClient.from_transport(transport, token="abcd:efgh")
    response = await client.send("client-1", query="hello")

    assert isinstance(response, ChatResponse)
    assert response.data.answer == "hello-ok"
    assert seen[0].method == "POST"
    assert seen[0].url.path == "/chatapi/abcd:efgh"
    assert "authorization" not in seen[0].headers
    assert json.loads(seen[0].content) == {"clientId": "client-1", "query": "hello"}


async def test_channel_token_is_masked_in_transport_errors() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("network down", request=request)

    transport = _transport(handler)
    client = ChatClient.from_transport(transport, token="abcd:efgh")

    with pytest.raises(TransportError) as exc_info:
        await client.send("client-1", query="hello")

    assert "abcd:efgh" not in exc_info.value.url
    assert "abcd:efgh" not in str(exc_info.value)


async def test_from_transport_path_mode_registers_sensitive_values_on_external_transport() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("network down", request=request)

    transport = _transport(handler)
    token = "канал:ток"
    client = ChatClient.from_transport(transport, token=token)

    with pytest.raises(TransportError) as exc_info:
        await client.send("client-1", query="hello")

    assert token not in exc_info.value.url
    assert "канал:ток" not in str(exc_info.value)


async def test_unified_mode_sends_bearer_and_channel_token_header() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_response_payload())

    transport = _transport(handler, auth=BearerAuth(UNIFIED_TOKEN))
    client = ChatClient.from_transport(transport, token="abcd:efgh", unified=True)
    await client.send("client-1", query="hello")

    assert seen[0].url.path == "/api/v1/messaging/chatapi"
    assert seen[0].headers["Authorization"] == f"Bearer {UNIFIED_TOKEN}"
    assert seen[0].headers["CHAT-API-TOKEN"] == "abcd:efgh"


def test_from_transport_can_use_unified_without_auth_in_tests() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_response_payload())

    transport = _transport(handler)
    client = ChatClient.from_transport(transport, token="abcd:efgh", unified=True)
    # Внешний транспорт без Bearer: проверяем только заголовок канала.
    import asyncio

    asyncio.run(client.send("client-1", query="hello"))
    assert seen[0].headers["CHAT-API-TOKEN"] == "abcd:efgh"


async def test_from_transport_does_not_close_external_and_context_closes_owned() -> None:
    external = _transport(lambda request: httpx.Response(200, json=_response_payload()))
    client = ChatClient.from_transport(external, token="abcd:efgh")
    await client.aclose()
    assert external._client.is_closed is False  # type: ignore[attr-defined]

    config = JaicpConfig(base_url=BASE, chat_base_url=CHAT_BASE)
    async with ChatClient(config=config, token="abcd:efgh") as owned:
        owned_transport = owned._transport  # type: ignore[attr-defined]
        assert owned_transport._client.is_closed is False  # type: ignore[attr-defined]
    assert owned_transport._client.is_closed is True  # type: ignore[attr-defined]


async def test_send_builds_full_payload_and_parses_response() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_response_payload())

    transport = _transport(handler)
    client = ChatClient.from_transport(transport, token="abcd:efgh")
    info = ChatClientInfo(first_name="Ivan", last_name="Petrov")
    timestamp = datetime(2026, 12, 19, 18, 0, 0, 123456, tzinfo=timezone(timedelta(hours=3)))

    response = await client.send(
        "client-1",
        event="customEvent",
        data={"key": "value", "nested": {"n": 1}},
        client_info=info,
        timestamp=timestamp,
        cid="connection-1",
    )

    assert isinstance(response.token, Secret)
    assert response.data.answer == "hello-ok"
    assert json.loads(seen[0].content) == {
        "clientId": "client-1",
        "event": "customEvent",
        "data": {"key": "value", "nested": {"n": 1}},
        "clientInfo": {"firstName": "Ivan", "lastName": "Petrov"},
        "timestamp": "2026-12-19T15:00:00.123",
        "cid": "connection-1",
    }


async def test_send_accepts_timestamp_string_and_naive_datetime() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_response_payload())

    client = ChatClient.from_transport(_transport(handler), token="abcd:efgh")
    await client.send(
        "client-1",
        query="hello",
        timestamp="2026-12-19T15:39:38.123",
    )
    assert json.loads(seen[0].content)["timestamp"] == "2026-12-19T15:39:38.123"

    await client.send(
        "client-1",
        query="hello",
        timestamp=datetime(2026, 12, 19, 15, 39, 38, 123456),
    )
    assert json.loads(seen[1].content)["timestamp"] == "2026-12-19T15:39:38.123"


@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        {"query": "hello", "event": "custom"},
        {"query": ""},
        {"query": "   "},
        {"event": 123},
        {"query": "hello", "data": "not-object"},
        {"query": "hello", "data": {1: "value"}},
        {"query": "hello", "data": {"x": object()}},
        {"query": "hello", "data": {"x": float("nan")}},
        {"query": "hello", "client_info": {"firstName": "Ivan"}},
        {"query": "hello", "cid": ""},
        {"query": "hello", "cid": " c "},
        {"query": "hello", "cid": "c\n"},
        {"query": "hello", "timestamp": 123},
        {"query": "hello", "timestamp": "2026-13-45T99:99:99.999"},
        {"query": "hello", "timestamp": "2026-12-19 15:00:00.000"},
    ],
)
async def test_send_rejects_invalid_arguments_before_request(kwargs: dict[str, Any]) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_response_payload())

    client = ChatClient.from_transport(_transport(handler), token="abcd:efgh")

    with pytest.raises(ConfigurationError):
        await client.send("client-1", **kwargs)
    assert seen == []


@pytest.mark.parametrize(
    "client_id",
    ["", "   ", " client", "client ", "cli\nent", 123],
)
async def test_send_rejects_invalid_client_id_before_request(client_id: object) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_response_payload())

    client = ChatClient.from_transport(_transport(handler), token="abcd:efgh")

    with pytest.raises(ConfigurationError):
        await client.send(client_id, query="hello")  # type: ignore[arg-type]
    assert seen == []


@pytest.mark.parametrize(
    ("status", "body", "expected", "attrs"),
    [
        (
            404,
            {"error": "chatadapter.validation.token_not_found", "message": "token=secret"},
            ChatChannelNotFoundError,
            "chatadapter.validation.token_not_found",
        ),
        (
            400,
            {"error": "chatadapter.validation.parameter_must_be_filled", "message": "raw"},
            ChatValidationError,
            "chatadapter.validation.parameter_must_be_filled",
        ),
        (
            500,
            {"error": "chatadapter.common.internal_error", "message": "raw-error"},
            ChatPlatformError,
            "chatadapter.common.internal_error",
        ),
    ],
)
async def test_send_translates_chat_adapter_errors(
    status: int,
    body: dict[str, str],
    expected: type[Exception],
    attrs: str,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json=body)

    client = ChatClient.from_transport(_transport(handler), token="abcd:efgh")

    with pytest.raises(expected) as exc_info:
        await client.send("client-1", query="hello")

    error = exc_info.value
    assert getattr(error, "status_code", None) == status
    assert getattr(error, "error_code", None) == attrs
    assert "secret" not in str(error)
    assert "secret" not in repr(error)
    assert "raw" not in str(error)
    assert "raw" not in repr(error)


async def test_send_keeps_non_chat_adapter_errors() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"error": "Forbidden", "status": 403})

    client = ChatClient.from_transport(_transport(handler), token="abcd:efgh")

    with pytest.raises(AuthenticationError):
        await client.send("client-1", query="hello")


def test_token_with_dot_inside_is_allowed() -> None:
    transport = _transport(lambda request: httpx.Response(200, json={}))

    client = ChatClient.from_transport(transport, token="abcd.efgh")
    assert repr(client) == "ChatClient()"


def test_unified_mode_rejects_non_ascii_token_before_request() -> None:
    transport = _transport(lambda request: httpx.Response(200, json={}))
    token = "канал:ток"

    with pytest.raises(ConfigurationError):
        ChatClient.from_transport(transport, token=token, unified=True)
    with pytest.raises(ConfigurationError):
        ChatClient(
            config=JaicpConfig(base_url=BASE),
            token=token,
            auth=BearerAuth(UNIFIED_TOKEN),
        )


async def test_channel_token_percent_encoded_is_masked() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("network down", request=request)

    token = "канал:ток"
    encoded = quote(token, safe=":")
    client = ChatClient.from_transport(_transport(handler), token=token)

    with pytest.raises(TransportError) as exc_info:
        await client.send("client-1", query="hello")

    assert encoded not in exc_info.value.url
    assert token not in exc_info.value.url
    assert encoded not in str(exc_info.value)


async def test_long_truncated_chat_error_body_is_still_translated() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            404,
            content=(
                '{"error":"chatadapter.validation.token_not_found","message":"' + "x" * 5000 + '"}'
            ).encode(),
            headers={"content-type": "application/json"},
        )

    client = ChatClient.from_transport(_transport(handler), token="abcd:efgh")

    with pytest.raises(ChatChannelNotFoundError) as exc_info:
        await client.send("client-1", query="hello")

    assert exc_info.value.error_code == "chatadapter.validation.token_not_found"
    assert "x" * 100 not in str(exc_info.value)


async def test_send_async_posts_to_async_endpoint_and_returns_question() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"questionId": "question-1"})

    client = ChatClient.from_transport(_transport(handler), token="abcd:efgh")
    question = await client.send_async(
        "client-1",
        query="hello",
        data={"key": "value"},
        cid="connection-1",
    )

    assert isinstance(question, ChatQuestion)
    assert question.question_id == "question-1"
    assert seen[0].method == "POST"
    assert seen[0].url.path == "/chatapi/abcd:efgh/async"
    assert json.loads(seen[0].content) == {
        "clientId": "client-1",
        "query": "hello",
        "data": {"key": "value"},
        "cid": "connection-1",
    }


async def test_send_async_unified_empty_body_raises_response_decode_error() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=b"")

    transport = _transport(handler, auth=BearerAuth(UNIFIED_TOKEN))
    client = ChatClient.from_transport(transport, token="abcd:efgh", unified=True)

    with pytest.raises(ResponseDecodeError) as exc_info:
        await client.send_async("client-1", query="hello")

    assert seen[0].url.path == "/api/v1/messaging/chatapi/async"
    assert "abcd:efgh" not in str(exc_info.value)
    assert "abcd:efgh" not in exc_info.value.url


async def test_send_async_channel_empty_body_masks_token() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"")

    token = "канал:ток"
    encoded = quote(token, safe=":")
    client = ChatClient.from_transport(_transport(handler), token=token)

    with pytest.raises(ResponseDecodeError) as exc_info:
        await client.send_async("client-1", query="hello")

    assert token not in str(exc_info.value)
    assert encoded not in str(exc_info.value)
    assert token not in exc_info.value.url
    assert encoded not in exc_info.value.url


async def test_send_async_invalid_json_is_response_decode_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, content=b"not-json", headers={"content-type": "application/json"}
        )

    client = ChatClient.from_transport(_transport(handler), token="abcd:efgh")

    with pytest.raises(ResponseDecodeError):
        await client.send_async("client-1", query="hello")


async def test_send_async_missing_question_id_is_model_decode_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"other": "value"})

    client = ChatClient.from_transport(_transport(handler), token="abcd:efgh")

    with pytest.raises(ModelDecodeError) as exc_info:
        await client.send_async("client-1", query="hello")

    assert exc_info.value.model == "ChatQuestion"


@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        {"query": "hello", "event": "custom"},
        {"query": ""},
        {"query": "hello", "data": {"x": object()}},
        {"query": "hello", "timestamp": "bad"},
    ],
)
async def test_send_async_rejects_invalid_arguments_before_request(kwargs: dict[str, Any]) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"questionId": "question-1"})

    client = ChatClient.from_transport(_transport(handler), token="abcd:efgh")

    with pytest.raises(ConfigurationError):
        await client.send_async("client-1", **kwargs)
    assert seen == []


def _events_payload() -> dict[str, Any]:
    return {
        "hasMore": False,
        "events": [
            {
                "timestamp": 0,
                "type": "request",
                "event": {
                    "clientId": "client-1",
                    "questionId": "question-1",
                    "query": "hello",
                    "timestamp": "2026-12-19T15:39:38.123",
                },
            },
            {
                "timestamp": 0,
                "type": "botResponse",
                "event": _response_payload(),
            },
        ],
    }


async def test_get_events_sends_query_and_parses_page() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_events_payload())

    client = ChatClient.from_transport(_transport(handler), token="abcd:efgh")
    page = await client.get_events("client-1", all=True, cid="conn-1", ts=0)

    assert isinstance(page, ChatEventsPage)
    assert page.has_more is False
    assert len(page.events) == 2
    assert isinstance(page.events[0], ChatEvent)
    assert isinstance(page.events[0].event, ChatRequest)
    assert isinstance(page.events[1].event, ChatResponse)
    assert seen[0].method == "GET"
    assert seen[0].url.path == "/chatapi/abcd:efgh/events"
    assert dict(seen[0].url.params) == {
        "clientId": "client-1",
        "all": "true",
        "cid": "conn-1",
        "ts": "0",
    }


async def test_get_events_defaults_all_true_and_omits_optional_params() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"hasMore": False, "events": []})

    client = ChatClient.from_transport(_transport(handler), token="abcd:efgh")

    page_default = await client.get_events("client-1")
    assert page_default.events == []
    assert dict(seen[0].url.params) == {"clientId": "client-1", "all": "true"}

    await client.get_events("client-1", all=False)
    assert dict(seen[1].url.params) == {"clientId": "client-1", "all": "false"}


async def test_get_events_formats_timestamps() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"hasMore": False, "events": []})

    client = ChatClient.from_transport(_transport(handler), token="abcd:efgh")
    await client.get_events("client-1", ts=datetime(2026, 12, 19, 15, 39, 38, 123456))
    assert seen[0].url.params["ts"] == "2026-12-19T15:39:38.123"

    aware = datetime(2026, 12, 19, 18, 39, 38, 123456, tzinfo=timezone(timedelta(hours=3)))
    await client.get_events("client-1", ts=aware)
    assert seen[1].url.params["ts"] == "2026-12-19T15:39:38.123"

    await client.get_events("client-1", ts="2026-12-19T15:39:38.123")
    assert seen[2].url.params["ts"] == "2026-12-19T15:39:38.123"


@pytest.mark.parametrize(
    "ts",
    [True, False, -1, 1.5, "bad", "2026-13-45T99:99:99.999", "2026-12-19 15:00:00.000", object()],
)
async def test_get_events_rejects_invalid_ts(ts: object) -> None:
    seen: list[httpx.Request] = []
    client = ChatClient.from_transport(
        _transport(lambda request: seen.append(request) or httpx.Response(200, json={})),
        token="abcd:efgh",
    )

    with pytest.raises(ConfigurationError):
        await client.get_events("client-1", ts=ts)  # type: ignore[arg-type]
    assert seen == []


@pytest.mark.parametrize("value", [0, 1, "true", None])
async def test_get_events_rejects_non_bool_all(value: object) -> None:
    seen: list[httpx.Request] = []
    client = ChatClient.from_transport(
        _transport(lambda request: seen.append(request) or httpx.Response(200, json={})),
        token="abcd:efgh",
    )

    with pytest.raises(ConfigurationError):
        await client.get_events("client-1", all=value)  # type: ignore[arg-type]
    assert seen == []


@pytest.mark.parametrize(
    ("client_id", "cid"),
    [
        ("", None),
        ("   ", None),
        (" client", None),
        ("client ", None),
        ("cli\nent", None),
        (123, None),
        ("client-1", ""),
        ("client-1", " c "),
        ("client-1", "c\n"),
    ],
)
async def test_get_events_rejects_invalid_ids_before_request(
    client_id: object, cid: object
) -> None:
    seen: list[httpx.Request] = []
    client = ChatClient.from_transport(
        _transport(lambda request: seen.append(request) or httpx.Response(200, json={})),
        token="abcd:efgh",
    )

    with pytest.raises(ConfigurationError):
        await client.get_events(client_id, cid=cid)  # type: ignore[arg-type]
    assert seen == []


async def test_get_events_read_timeout_is_transport_error_with_masked_url() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("read timeout", request=request)

    client = ChatClient.from_transport(_transport(handler), token="abcd:efgh")

    with pytest.raises(TransportError) as exc_info:
        await client.get_events("client-1")

    assert "abcd:efgh" not in exc_info.value.url
    assert "abcd:efgh" not in str(exc_info.value)


async def test_get_events_translates_chat_adapter_errors() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            400,
            json={
                "error": "chatadapter.validation.parameter_must_be_filled",
                "message": "Parameter clientId must be filled",
            },
        )

    client = ChatClient.from_transport(_transport(handler), token="abcd:efgh")

    with pytest.raises(ChatValidationError):
        await client.get_events("client-1")


def _history_payload() -> dict[str, Any]:
    return {
        "pageSize": 2,
        "pageNumber": 1,
        "total": 3,
        "messages": [
            {"type": "botResponse", "message": _response_payload()},
            {
                "type": "request",
                "message": {
                    "clientId": "client-1",
                    "questionId": "question-1",
                    "query": "hello",
                    "timestamp": "2026-12-19T15:39:38.123",
                },
            },
        ],
    }


def _history_transport(handler: Callable[[httpx.Request], object]) -> HttpTransport:
    return _transport(handler)


async def test_history_sends_query_and_parses_page() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_history_payload())

    client = ChatClient.from_transport(_history_transport(handler), token="abcd:efgh")
    page = await client.history("client-1", date_from=100, date_to=200, page_size=2, page_num=1)

    assert isinstance(page, ChatHistoryPage)
    assert page.page_size == 2
    assert page.page_number == 1
    assert page.total == 3
    assert len(page.messages) == 2
    assert isinstance(page.messages[0], ChatHistoryMessage)
    assert isinstance(page.messages[0].message, ChatResponse)
    assert isinstance(page.messages[1].message, ChatRequest)
    assert seen[0].method == "GET"
    assert seen[0].url.path == "/chatapi/abcd:efgh/client/client-1/history"
    assert dict(seen[0].url.params) == {
        "dateFrom": "100",
        "dateTo": "200",
        "pageSize": "2",
        "pageNum": "1",
    }


async def test_history_defaults_and_encoded_client_segment() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_history_payload())

    client = ChatClient.from_transport(_history_transport(handler), token="abcd:efgh")
    await client.history("client 1")
    await client.history("клиент")

    assert seen[0].url.raw_path.startswith(b"/chatapi/abcd:efgh/client/client%201/history")
    assert dict(seen[0].url.params) == {"pageSize": "10", "pageNum": "0"}
    assert seen[1].url.raw_path.startswith(
        b"/chatapi/abcd:efgh/client/%D0%BA%D0%BB%D0%B8%D0%B5%D0%BD%D1%82/history"
    )


@pytest.mark.parametrize(
    "client_id",
    ["", "   ", " client", "client ", "a/b", "a\\b", ".", "..", "a\nb", 123],
)
async def test_history_rejects_invalid_client_id_before_request(client_id: object) -> None:
    seen: list[httpx.Request] = []
    client = ChatClient.from_transport(
        _history_transport(lambda request: seen.append(request) or httpx.Response(200, json={})),
        token="abcd:efgh",
    )

    with pytest.raises(ConfigurationError):
        await client.history(client_id)  # type: ignore[arg-type]
    assert seen == []


@pytest.mark.parametrize(
    "kwargs",
    [
        {"date_from": True},
        {"date_from": -1},
        {"date_from": "100"},
        {"date_to": False},
        {"date_to": -1},
        {"date_to": 1.5},
        {"page_size": True},
        {"page_size": 0},
        {"page_size": -1},
        {"page_size": "10"},
        {"page_num": True},
        {"page_num": -1},
        {"page_num": "0"},
    ],
)
async def test_history_rejects_invalid_paging_and_dates_before_request(
    kwargs: dict[str, Any],
) -> None:
    seen: list[httpx.Request] = []
    client = ChatClient.from_transport(
        _history_transport(lambda request: seen.append(request) or httpx.Response(200, json={})),
        token="abcd:efgh",
    )

    with pytest.raises(ConfigurationError):
        await client.history("client-1", **kwargs)
    assert seen == []


async def test_history_translates_chat_adapter_errors() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            404,
            json={
                "error": "chatadapter.validation.token_not_found",
                "message": "token=secret",
            },
        )

    client = ChatClient.from_transport(_history_transport(handler), token="abcd:efgh")

    with pytest.raises(ChatChannelNotFoundError) as exc_info:
        await client.history("client-1")
    assert "secret" not in str(exc_info.value)


async def test_get_state_returns_state_and_hides_content() -> None:
    seen: list[httpx.Request] = []

    state_payload = {"step": 1, "secret": "state-secret"}  # pragma: allowlist secret

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=state_payload)

    client = ChatClient.from_transport(_transport(handler), token="abcd:efgh")
    state = await client.get_state("client-1")

    assert isinstance(state, ChatState)
    assert state.root == state_payload
    assert repr(state) == "ChatState(key_count=2)"
    assert "state-secret" not in repr(state)
    assert seen[0].method == "GET"
    assert seen[0].url.path == "/chatapi/abcd:efgh/client/client-1/state"


async def test_get_state_rejects_non_object_response() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=["not", "object"])

    client = ChatClient.from_transport(_transport(handler), token="abcd:efgh")

    with pytest.raises(ModelDecodeError) as exc_info:
        await client.get_state("client-1")

    assert exc_info.value.model == "ChatState"


async def test_get_state_not_found_is_translated() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            404,
            json={
                "error": "chatadapter.validation.chat_state_not_found",
                "message": "Chat state for token=secret-token not found",
            },
        )

    client = ChatClient.from_transport(_transport(handler), token="abcd:efgh")

    with pytest.raises(ChatStateNotFoundError) as exc_info:
        await client.get_state("client-1")

    error = exc_info.value
    assert error.error_code == "chatadapter.validation.chat_state_not_found"
    assert error.status_code == 404
    assert "secret-token" not in str(error)
    assert "secret-token" not in repr(error)


async def test_save_state_accepts_mapping_and_chat_state() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=b"")

    client = ChatClient.from_transport(_transport(handler), token="abcd:efgh")
    result = await client.save_state("client-1", {"step": 1, "nested": {"ok": True}})

    assert result is None
    assert seen[0].method == "POST"
    assert seen[0].url.path == "/chatapi/abcd:efgh/client/client-1/state"
    assert json.loads(seen[0].content) == {"step": 1, "nested": {"ok": True}}

    state = ChatState.model_validate({"step": 2, "flag": False})
    await client.save_state("client-1", state)
    assert json.loads(seen[1].content) == {"step": 2, "flag": False}


@pytest.mark.parametrize(
    "state",
    [
        ["not", "object"],
        "not-object",
        None,
        {"x": object()},
        {"x": float("nan")},
        {1: "nested-key"},
        ChatState.model_validate({"x": object()}),
    ],
)
async def test_save_state_rejects_invalid_state_before_request(state: object) -> None:
    seen: list[httpx.Request] = []
    client = ChatClient.from_transport(
        _transport(lambda request: seen.append(request) or httpx.Response(200, content=b"")),
        token="abcd:efgh",
    )

    with pytest.raises(ConfigurationError):
        await client.save_state("client-1", state)  # type: ignore[arg-type]
    assert seen == []


@pytest.mark.parametrize(
    "client_id",
    ["", "   ", " client", "client ", "a/b", "a\\b", ".", "..", "a\nb", 123],
)
async def test_state_methods_reject_invalid_client_id_before_request(client_id: object) -> None:
    seen: list[httpx.Request] = []
    client = ChatClient.from_transport(
        _transport(lambda request: seen.append(request) or httpx.Response(200, json={})),
        token="abcd:efgh",
    )

    with pytest.raises(ConfigurationError):
        await client.get_state(client_id)  # type: ignore[arg-type]
    with pytest.raises(ConfigurationError):
        await client.save_state(client_id, {"a": 1})  # type: ignore[arg-type]
    assert seen == []
