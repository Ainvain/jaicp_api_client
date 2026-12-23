"""Проверки настроек MCP-сервера."""

from __future__ import annotations

import pytest

pytest.importorskip("mcp")

from mcp_server.config import MCPSettings, parse_chat_unified

from jaicp_api_client import ConfigurationError, Secret

TOKEN = "test-token-value"
EMAIL = "user@example.invalid"
PASSWORD = "test-password-value"  # pragma: allowlist secret
NLP_TOKEN = "test-nlp-token-value"  # pragma: allowlist secret
CHAT_TOKEN = "test-chat-token-value"  # pragma: allowlist secret


def test_settings_from_env_and_repr_hides_secrets() -> None:
    settings = MCPSettings.from_env(
        {
            "JAICP_BASE_URL": "https://<host>",
            "JAICP_TOKEN": TOKEN,
            "JAICP_EMAIL": EMAIL,
            "JAICP_PASSWORD": PASSWORD,
            "JAICP_NLP_TOKEN": NLP_TOKEN,
            "JAICP_NLP_PROJECT": "demo",
            "JAICP_CHAT_TOKEN": CHAT_TOKEN,
            "JAICP_CHAT_UNIFIED": "yes",
        }
    )
    assert settings.config.base_url == "https://<host>"
    assert isinstance(settings.public_token, Secret)
    assert settings.public_token is not None and settings.public_token.reveal() == TOKEN
    assert settings.chat_unified == "yes"
    rendered = repr(settings)
    for secret in (TOKEN, EMAIL, PASSWORD, NLP_TOKEN, CHAT_TOKEN):
        assert secret not in rendered


def test_settings_raw_values_and_optional_none() -> None:
    settings = MCPSettings.from_env(
        {"JAICP_BASE_URL": " https://<host>\r", "JAICP_CHAT_UNIFIED": " maybe "}
    )
    assert settings.config.base_url == "https://<host>"
    assert settings.public_token is None
    assert settings.web_password is None
    assert settings.nlp_token is None
    assert settings.nlp_project is None
    assert settings.chat_unified == "maybe"


def test_missing_base_url_raises_configuration_error() -> None:
    with pytest.raises(ConfigurationError):
        MCPSettings.from_env({})


@pytest.mark.parametrize("raw", ["1", "true", "YES", " true "])
def test_parse_chat_unified_true(raw: str) -> None:
    assert parse_chat_unified(raw) is True


@pytest.mark.parametrize("raw", ["0", "false", "NO", " no "])
def test_parse_chat_unified_false(raw: str) -> None:
    assert parse_chat_unified(raw) is False


def test_parse_chat_unified_none() -> None:
    assert parse_chat_unified(None) is False


def test_parse_chat_unified_invalid() -> None:
    with pytest.raises(ConfigurationError):
        parse_chat_unified("maybe")
