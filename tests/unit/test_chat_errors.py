"""Тесты ошибок Chat API."""

from __future__ import annotations

import pytest

from jaicp_api_client.errors import (
    ChatChannelNotFoundError,
    ChatError,
    ChatPlatformError,
    ChatStateNotFoundError,
    ChatValidationError,
    JaicpError,
)


def test_chat_error_stores_details_and_hides_them() -> None:
    exc = ChatError(
        "Ошибка Chat API",
        status_code=404,
        error_code="chatadapter.validation.token_not_found",
        error_message="Requested token=secret-text not found",
    )

    assert isinstance(exc, JaicpError)
    assert str(exc) == "Ошибка Chat API"
    assert exc.status_code == 404
    assert exc.error_code == "chatadapter.validation.token_not_found"
    assert exc.error_message == "Requested token=secret-text not found"
    assert "secret-text" not in str(exc)
    assert "secret-text" not in repr(exc)
    assert "chatadapter" not in repr(exc)
    assert "404" not in repr(exc)


@pytest.mark.parametrize(
    "cls",
    [
        ChatChannelNotFoundError,
        ChatStateNotFoundError,
        ChatValidationError,
        ChatPlatformError,
    ],
)
def test_chat_error_subclasses_inherit_constructor(cls: type[ChatError]) -> None:
    exc = cls(
        "Ошибка канала",
        status_code=400,
        error_code="chatadapter.validation.parameter_must_be_filled",
        error_message="raw-message",
    )

    assert isinstance(exc, ChatError)
    assert isinstance(exc, JaicpError)
    assert str(exc) == "Ошибка канала"
    assert exc.status_code == 400
    assert exc.error_code == "chatadapter.validation.parameter_must_be_filled"
    assert exc.error_message == "raw-message"
    assert "raw-message" not in str(exc)
    assert "raw-message" not in repr(exc)
