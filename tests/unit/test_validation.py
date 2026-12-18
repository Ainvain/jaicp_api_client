"""Тесты общих проверок аргументов."""

from __future__ import annotations

import pytest

from jaicp_api_client.errors import ConfigurationError
from jaicp_api_client.validation import validate_path_segment, validate_positive_id


def test_validate_positive_id_accepts_positive() -> None:
    validate_positive_id(1, "project_id")
    validate_positive_id(1001, "channel_id")


@pytest.mark.parametrize("value", [0, -1, -100])
def test_validate_positive_id_rejects_non_positive(value: int) -> None:
    with pytest.raises(ConfigurationError):
        validate_positive_id(value, "project_id")


def test_validate_path_segment_quotes_space() -> None:
    assert validate_path_segment("my project", "name") == "my%20project"
    assert validate_path_segment("демо", "name") == "%D0%B4%D0%B5%D0%BC%D0%BE"


@pytest.mark.parametrize("value", ["", "   ", ".", "..", "a/b", "a\\b"])
def test_validate_path_segment_rejects_bad_values(value: str) -> None:
    with pytest.raises(ConfigurationError):
        validate_path_segment(value, "short_name")
