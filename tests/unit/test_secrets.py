"""Тесты маскирующей обёртки `Secret`."""

from __future__ import annotations

import pytest
from pydantic import BaseModel

from jaicp_api_client.secrets import Secret


class _Model(BaseModel):
    access_token: Secret | None = None


def test_repr_and_str_mask_value() -> None:
    secret = Secret("token-123")

    assert repr(secret) == "<secret>"
    assert str(secret) == "<secret>"
    assert f"{secret}" == "<secret>"
    assert f"{secret!r}" == "<secret>"
    assert "token-123" not in repr(secret)


def test_none_and_empty_are_emptied_and_falsy() -> None:
    for value in (None, ""):
        secret = Secret(value)
        assert repr(secret) == "<empty secret>"
        assert str(secret) == "<empty secret>"
        assert bool(secret) is False
    assert bool(Secret("token")) is True


def test_reveal_returns_original_value() -> None:
    assert Secret("token-123").reveal() == "token-123"
    assert Secret(None).reveal() is None
    assert Secret("").reveal() == ""


def test_equality_only_with_secret() -> None:
    assert Secret("a") == Secret("a")
    assert Secret("a") != Secret("b")
    assert Secret("a") != "a"
    assert (Secret("a") == "a") is False
    assert hash(Secret("a")) == hash(Secret("a"))


def test_immutable() -> None:
    secret = Secret("token")
    with pytest.raises(AttributeError):
        secret._value = "other"  # type: ignore[misc]
    assert secret.reveal() == "token"


def test_pydantic_field_accepts_string_and_none() -> None:
    parsed = _Model.model_validate({"access_token": "token-123"})
    assert parsed.access_token == Secret("token-123")

    empty = _Model.model_validate({"access_token": None})
    assert empty.access_token is None

    missing = _Model.model_validate({})
    assert missing.access_token is None


def test_pydantic_repr_masks_but_dump_reveals() -> None:
    parsed = _Model(access_token=Secret("token-123"))

    assert "token-123" not in repr(parsed)
    assert "token-123" not in str(parsed)
    # Документированное поведение: дампы раскрывают значение и не должны логироваться.
    assert parsed.model_dump()["access_token"] == "token-123"
    assert "token-123" in parsed.model_dump_json()
