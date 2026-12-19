"""Тесты моделей тестового чат-виджета веб-контура."""

from __future__ import annotations

import math
from datetime import UTC, datetime

import pytest

from jaicp_api_client.errors import ModelDecodeError
from jaicp_api_client.models.base import parse_into
from jaicp_api_client.web.models import TestWidget, TestWidgetMessage

_SCRIPT_URL = "https://widget.example/chatwidget/acct:tok/justwidget.js"


def test_test_widget_parses_script_url() -> None:
    widget = parse_into(TestWidget, {"scriptUrl": _SCRIPT_URL})

    assert widget.script_url == _SCRIPT_URL


@pytest.mark.parametrize(
    ("payload", "expected_path"),
    [
        ({"scriptUrl": "https://evil.example/api/secret-value"}, "scriptUrl"),
        ({"scriptUrl": ""}, "scriptUrl"),
        ({"scriptUrl": 12345}, "scriptUrl"),
        ({"scriptUrl": None}, "scriptUrl"),
        ({}, "scriptUrl"),
    ],
)
def test_test_widget_rejects_bad_script_url_without_values(
    payload: dict[str, object],
    expected_path: str,
) -> None:
    with pytest.raises(ModelDecodeError) as exc_info:
        parse_into(TestWidget, payload)

    error = exc_info.value
    assert error.model == "TestWidget"
    assert error.field_path == expected_path
    assert "secret-value" not in str(error)
    assert "evil.example" not in str(error)
    assert "12345" not in str(error)
    assert error.__cause__ is None
    assert error.__suppress_context__ is True


def test_test_widget_repr_hides_script_url_and_token() -> None:
    widget = parse_into(TestWidget, {"scriptUrl": _SCRIPT_URL})

    for text in (repr(widget), str(widget)):
        assert "script_url" not in text
        assert "acct:tok" not in text
        assert "justwidget" not in text
        assert "widget.example" not in text


def test_test_widget_message_parses_fields() -> None:
    message = parse_into(
        TestWidgetMessage,
        {
            "text": "hello",
            "timestamp": 1797680964799,
            "markup": "html",
            "hiddenMessage": True,
            "errorStacktrace": "trace-line",
        },
    )

    assert message.text == "hello"
    assert message.timestamp == datetime(2026, 12, 19, 11, 49, 24, 799000, tzinfo=UTC)
    assert message.timestamp is not None
    assert message.timestamp.tzinfo is UTC
    assert message.markup == "html"
    assert message.hidden_message is True
    assert message.error_stacktrace == "trace-line"


def test_test_widget_message_defaults_optional_fields_to_none() -> None:
    message = parse_into(TestWidgetMessage, {"text": "hello"})

    assert message.timestamp is None
    assert message.markup is None
    assert message.hidden_message is False
    assert message.error_stacktrace is None


def test_test_widget_message_treats_zero_timestamp_as_none() -> None:
    message = parse_into(TestWidgetMessage, {"text": "hello", "timestamp": 0})

    assert message.timestamp is None


def test_test_widget_message_keeps_unknown_fields_in_model_extra() -> None:
    message = parse_into(
        TestWidgetMessage,
        {
            "text": "hello",
            "channelId": "acct:tok",
            "buttons": [{"text": "yes"}],
            "debugData": {"k": "v"},
        },
    )

    assert message.model_extra == {
        "channelId": "acct:tok",
        "buttons": [{"text": "yes"}],
        "debugData": {"k": "v"},
    }


@pytest.mark.parametrize(
    ("payload", "expected_path"),
    [
        ({}, "text"),
        ({"text": 12345}, "text"),
        ({"text": None}, "text"),
        ({"text": "ok", "timestamp": True}, "timestamp"),
        ({"text": "ok", "timestamp": False}, "timestamp"),
        ({"text": "ok", "timestamp": "not-a-timestamp"}, "timestamp"),
        ({"text": "ok", "timestamp": math.nan}, "timestamp"),
        ({"text": "ok", "timestamp": math.inf}, "timestamp"),
        ({"text": "ok", "hiddenMessage": "true"}, "hiddenMessage"),
        ({"text": "ok", "hiddenMessage": 1}, "hiddenMessage"),
        ({"text": "ok", "hiddenMessage": None}, "hiddenMessage"),
        ({"text": "ok", "hiddenMessage": []}, "hiddenMessage"),
    ],
)
def test_test_widget_message_rejects_bad_fields_without_values(
    payload: dict[str, object],
    expected_path: str,
) -> None:
    with pytest.raises(ModelDecodeError) as exc_info:
        parse_into(TestWidgetMessage, payload)

    error = exc_info.value
    assert error.model == "TestWidgetMessage"
    assert error.field_path == expected_path
    assert "12345" not in str(error)
    assert "not-a-timestamp" not in str(error)
    assert "nan" not in str(error)
    assert "inf" not in str(error)


def test_test_widget_message_repr_hides_content_and_extra() -> None:
    message = parse_into(
        TestWidgetMessage,
        {
            "text": "secret-text-value",
            "timestamp": 1797680964799,
            "errorStacktrace": "secret-stacktrace",
            "channelId": "acct:secret-token",
            "debugData": {"k": "secret-debug"},
        },
    )

    for text in (repr(message), str(message)):
        assert "timestamp" in text
        assert "secret-text-value" not in text
        assert "secret-stacktrace" not in text
        assert "error_stacktrace" not in text
        assert "model_extra" not in text
        assert "secret-token" not in text
        assert "secret-debug" not in text
