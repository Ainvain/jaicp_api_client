"""Тесты моделей Chat API."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from typing import Any

import pytest

from jaicp_api_client.errors import ModelDecodeError
from jaicp_api_client.models.base import parse_into
from jaicp_api_client.models.chat import (
    ChatClientInfo,
    ChatEvent,
    ChatEventsPage,
    ChatHistoryMessage,
    ChatHistoryPage,
    ChatQuestion,
    ChatRequest,
    ChatResponse,
    ChatResponseData,
    ChatState,
    parse_chat_state,
)
from jaicp_api_client.secrets import Secret


def _response_payload() -> dict[str, Any]:
    return {
        "token": "channel-token-secret",
        "clientId": "client-1",
        "questionId": "11111111-1111-1111-1111-111111111111",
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
            "customField": "custom-value",
        },
        "timestamp": "2026-12-19T15:39:38.501",
        "blockForm": False,
        "status": "SENT",
        "endSession": False,
        "extraField": "extra-secret",
    }


def test_chat_client_info_hides_values() -> None:
    info = ChatClientInfo(
        first_name="Ivan", last_name="Petrov", user_pic="https://example.invalid/u"
    )

    assert info.first_name == "Ivan"
    assert info.last_name == "Petrov"
    assert info.user_pic == "https://example.invalid/u"
    assert repr(info) == "ChatClientInfo()"
    assert str(info) == "ChatClientInfo()"
    assert "Ivan" not in repr(info)


def test_chat_response_parses_all_fields_and_hides_details() -> None:
    response = parse_into(ChatResponse, _response_payload())

    assert isinstance(response.token, Secret)
    assert response.token == Secret("channel-token-secret")
    assert response.client_id == "client-1"
    assert response.question_id == "11111111-1111-1111-1111-111111111111"
    data = response.data
    assert isinstance(data, ChatResponseData)
    assert data.nlp_class == "/Hello"
    assert data.confidence == 0.9
    assert data.answer == "hello-ok"
    assert data.replies == [{"type": "text", "text": "hello-ok", "state": "/Hello"}]
    assert data.new_session_started is True
    assert data.transition_history == ["/Hello"]
    assert data.state_history == ["/Hello"]
    assert data.is_new_client is True
    assert data.is_need_to_save_to_reporter is True
    assert data.end_session is False
    assert data.message_timestamp == datetime.fromtimestamp(1797694778498 / 1000, tz=UTC)
    assert data.model_extra == {"customField": "custom-value"}
    assert response.timestamp == datetime(2026, 12, 19, 15, 39, 38, 501000, tzinfo=UTC)
    assert response.block_form is False
    assert response.status == "SENT"
    assert response.end_session is False
    assert response.model_extra == {"extraField": "extra-secret"}
    assert repr(response) == "ChatResponse(timestamp='2026-12-19T15:39:38.501000+00:00')"
    assert str(response) == repr(response)
    for secret in (
        "channel-token-secret",
        "hello-ok",
        "client-1",
        "11111111-1111-1111-1111-111111111111",
        "custom-value",
        "extra-secret",
    ):
        assert secret not in repr(response)
        assert secret not in str(response)
    assert repr(data) == "ChatResponseData()"
    assert str(data) == "ChatResponseData()"


def test_chat_response_timestamp_converts_aware_datetime_to_utc() -> None:
    payload = _response_payload()
    payload["timestamp"] = "2026-12-19T18:39:38.501+03:00"

    response = parse_into(ChatResponse, payload)

    assert response.timestamp == datetime(2026, 12, 19, 15, 39, 38, 501000, tzinfo=UTC)


def test_chat_response_accepts_datetime_instance_and_normalizes() -> None:
    payload = _response_payload()
    naive = datetime(2026, 12, 19, 15, 0, 0)
    payload["timestamp"] = naive

    response = parse_into(ChatResponse, payload)
    assert response.timestamp == naive.replace(tzinfo=UTC)

    aware = datetime(2026, 12, 19, 18, 0, 0, tzinfo=timezone(timedelta(hours=3)))
    payload["timestamp"] = aware
    response2 = parse_into(ChatResponse, payload)
    assert response2.timestamp == aware.astimezone(UTC)


def test_chat_response_optional_nulls_and_defaults() -> None:
    payload = _response_payload()
    payload["blockForm"] = None
    payload["status"] = None
    payload["endSession"] = None
    data = payload["data"]
    assert isinstance(data, dict)
    data["transitionHistory"] = None
    data["replies"] = None
    data["messageTimestamp"] = 0

    response = parse_into(ChatResponse, payload)

    assert response.block_form is None
    assert response.status is None
    assert response.end_session is None
    assert response.data.transition_history is None
    assert response.data.replies == []
    assert response.data.message_timestamp is None

    payload2 = _response_payload()
    payload2["data"].pop("replies")
    payload2["data"].pop("messageTimestamp")
    response2 = parse_into(ChatResponse, payload2)
    assert response2.data.replies == []
    assert response2.data.message_timestamp is None


def test_chat_response_data_for_human_response() -> None:
    payload = _response_payload()
    payload["data"] = {"answer": "operator answer", "endSession": False}

    response = parse_into(ChatResponse, payload)

    assert response.data.answer == "operator answer"
    assert response.data.nlp_class is None
    assert response.data.replies == []
    assert response.data.end_session is False


@pytest.mark.parametrize(
    "mutator",
    [
        lambda p: p["data"].pop("answer"),
        lambda p: p["data"].__setitem__("confidence", True),
        lambda p: p["data"].__setitem__("confidence", 10**400),
        lambda p: p["data"].__setitem__("messageTimestamp", True),
        lambda p: p["data"].__setitem__("newSessionStarted", 1),
        lambda p: p.__setitem__("blockForm", 1),
        lambda p: p.__setitem__("timestamp", "not-a-date"),
        lambda p: p.__setitem__("timestamp", 123),
        lambda p: p.__setitem__("clientId", None),
    ],
)
def test_chat_response_rejects_invalid_values(mutator: Any) -> None:
    payload = _response_payload()
    mutator(payload)

    with pytest.raises(ModelDecodeError) as exc_info:
        parse_into(ChatResponse, payload)

    assert exc_info.value.model == "ChatResponse"
    assert "hello-ok" not in str(exc_info.value)


def test_chat_question_validates_and_hides_id() -> None:
    question = parse_into(ChatQuestion, {"questionId": "question-1"})

    assert question.question_id == "question-1"
    assert repr(question) == "ChatQuestion()"
    assert str(question) == "ChatQuestion()"
    assert "question-1" not in repr(question)


@pytest.mark.parametrize("value", ["", "   ", None, 123])
def test_chat_question_rejects_invalid_id(value: object) -> None:
    with pytest.raises(ModelDecodeError):
        parse_into(ChatQuestion, {"questionId": value})


def _request_payload() -> dict[str, Any]:
    return {
        "token": "channel-token-secret",
        "clientId": "client-1",
        "questionId": "question-1",
        "query": "secret query",
        "event": "customEvent",
        "data": {"secret": "value"},  # pragma: allowlist secret
        "clientInfo": {
            "firstName": "Ivan",
            "lastName": "Petrov",
            "userPic": "https://example.invalid/u",
        },
        "timestamp": "2026-12-19T15:39:38.123",
        "status": "SENT",
        "cid": "conn-1",
    }


def test_chat_request_parses_and_hides_details() -> None:
    request = parse_into(ChatRequest, _request_payload())

    assert isinstance(request.token, Secret)
    assert request.token == Secret("channel-token-secret")
    assert request.client_id == "client-1"
    assert request.question_id == "question-1"
    assert request.query == "secret query"
    assert request.event == "customEvent"
    assert request.data == {"secret": "value"}  # pragma: allowlist secret
    assert isinstance(request.client_info, ChatClientInfo)
    assert request.client_info.first_name == "Ivan"
    assert request.timestamp == datetime(2026, 12, 19, 15, 39, 38, 123000, tzinfo=UTC)
    assert request.status == "SENT"
    assert request.cid == "conn-1"
    assert repr(request) == "ChatRequest(timestamp='2026-12-19T15:39:38.123000+00:00')"
    assert str(request) == repr(request)
    for secret in ("channel-token-secret", "secret query", "Ivan", "secret"):
        assert secret not in repr(request)


def _event_payload(kind: str, event: dict[str, Any]) -> dict[str, Any]:
    return {"timestamp": 0, "type": kind, "event": event}


def test_chat_event_dispatches_known_types() -> None:
    request_event = parse_into(ChatEvent, _event_payload("request", _request_payload()))
    assert isinstance(request_event.event, ChatRequest)
    assert request_event.type == "request"
    assert request_event.timestamp == 0
    assert repr(request_event) == "ChatEvent(type='request', timestamp=0)"

    bot_payload = _response_payload()
    bot_event = parse_into(ChatEvent, _event_payload("botResponse", bot_payload))
    assert isinstance(bot_event.event, ChatResponse)
    assert bot_event.event.data.answer == "hello-ok"

    human_event = parse_into(ChatEvent, _event_payload("humanResponse", bot_payload))
    assert isinstance(human_event.event, ChatResponse)


def test_chat_event_keeps_unknown_type_as_dict() -> None:
    event = parse_into(
        ChatEvent,
        _event_payload("newEvent", {"token": "secret-token", "payload": "secret"}),
    )

    assert event.type == "newEvent"
    assert event.event == {"token": "secret-token", "payload": "secret"}
    assert "secret" not in repr(event)


@pytest.mark.parametrize("timestamp", [True, False, "0", 1.5, None])
def test_chat_event_rejects_invalid_timestamp(timestamp: object) -> None:
    with pytest.raises(ModelDecodeError):
        parse_into(
            ChatEvent, _event_payload("request", _request_payload()) | {"timestamp": timestamp}
        )


def test_chat_events_page_parses_and_hides_events() -> None:
    page = parse_into(
        ChatEventsPage,
        {
            "hasMore": False,
            "events": [
                _event_payload("request", _request_payload()),
                _event_payload("botResponse", _response_payload()),
            ],
        },
    )

    assert page.has_more is False
    assert len(page.events) == 2
    assert repr(page) == "ChatEventsPage(has_more=False, events=2)"
    assert str(page) == repr(page)
    assert "hello-ok" not in repr(page)
    assert "secret query" not in repr(page)


@pytest.mark.parametrize("value", [0, 1, "true", None])
def test_chat_events_page_rejects_non_bool_has_more(value: object) -> None:
    with pytest.raises(ModelDecodeError):
        parse_into(ChatEventsPage, {"hasMore": value, "events": []})


def test_chat_history_page_parses_messages_and_types() -> None:
    page = parse_into(
        ChatHistoryPage,
        {
            "pageSize": 2,
            "pageNumber": 0,
            "total": 3,
            "messages": [
                {"type": "botResponse", "message": _response_payload()},
                {"type": "request", "message": _request_payload()},
                {"type": "humanResponse", "message": _response_payload()},
                {"type": "unknown", "message": {"text": "secret-message"}},
            ],
        },
    )

    assert page.page_size == 2
    assert page.page_number == 0
    assert page.total == 3
    assert len(page.messages) == 4
    assert isinstance(page.messages[0], ChatHistoryMessage)
    assert isinstance(page.messages[0].message, ChatResponse)
    assert isinstance(page.messages[1].message, ChatRequest)
    assert isinstance(page.messages[2].message, ChatResponse)
    assert page.messages[3].message == {"text": "secret-message"}
    assert repr(page) == "ChatHistoryPage(page_size=2, page_number=0, total=3, messages=4)"
    assert "secret-message" not in repr(page)
    assert "hello-ok" not in repr(page)
    assert repr(page.messages[0]) == "ChatHistoryMessage(type='botResponse')"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("pageSize", True),
        ("pageSize", "2"),
        ("pageNumber", False),
        ("total", True),
        ("total", None),
    ],
)
def test_chat_history_page_rejects_invalid_numbers(field: str, value: object) -> None:
    payload: dict[str, object] = {
        "pageSize": 10,
        "pageNumber": 0,
        "total": 0,
        "messages": [],
    }
    payload[field] = value

    with pytest.raises(ModelDecodeError):
        parse_into(ChatHistoryPage, payload)


def test_chat_state_hides_content() -> None:
    state = ChatState.model_validate({"step": 1, "token": "secret-state-value"})

    assert isinstance(state, ChatState)
    assert state.root == {"step": 1, "token": "secret-state-value"}  # pragma: allowlist secret
    assert repr(state) == "ChatState(key_count=2)"
    assert str(state) == "ChatState(key_count=2)"
    assert "secret-state-value" not in repr(state)


def test_parse_chat_state_accepts_dict_and_rejects_non_object() -> None:
    parsed = parse_chat_state({"a": 1})
    assert isinstance(parsed, ChatState)
    assert parsed.root == {"a": 1}

    with pytest.raises(ModelDecodeError) as exc_info:
        parse_chat_state(["not", "object"])
    assert exc_info.value.model == "ChatState"


def test_unknown_event_type_keeps_model_like_dict() -> None:
    raw = {"clientId": "client-1", "timestamp": "2026-12-19T15:39:38.123"}
    event = parse_into(ChatEvent, _event_payload("newEvent", raw))

    assert type(event.event) is dict
    assert event.event == raw
    assert str(event) == repr(event)

    message = parse_into(
        ChatHistoryMessage,
        {"type": "unknown", "message": raw},
    )
    assert type(message.message) is dict
    assert message.message == raw
    assert str(message) == repr(message)
