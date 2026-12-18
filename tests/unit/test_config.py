"""Проверки JaicpConfig."""

from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import ConfigurationError


def test_defaults() -> None:
    cfg = JaicpConfig(base_url="https://jaicp.example")

    assert cfg.web_base_url is None
    assert cfg.chat_base_url is None
    assert cfg.ca_bundle is None
    assert cfg.proxy is None
    assert cfg.connect_timeout == 10.0
    assert cfg.read_timeout == 30.0
    assert cfg.write_timeout == 10.0
    assert cfg.pool_timeout == 10.0
    assert cfg.max_retries == 2
    assert cfg.retry_backoff == 0.5


def test_from_env_reads_all_variables(tmp_path: Path) -> None:
    ca = tmp_path / "ca.pem"
    ca.write_text("dummy")
    env = {
        "JAICP_BASE_URL": "https://jaicp.example",
        "JAICP_WEB_BASE_URL": "https://web.jaicp.example",
        "JAICP_CHAT_BASE_URL": "https://chat.jaicp.example",
        "JAICP_CA_BUNDLE": str(ca),
    }

    cfg = JaicpConfig.from_env(env)

    assert cfg.base_url == "https://jaicp.example"
    assert cfg.web_base_url == "https://web.jaicp.example"
    assert cfg.chat_base_url == "https://chat.jaicp.example"
    assert cfg.ca_bundle == ca


def test_from_env_requires_base_url() -> None:
    with pytest.raises(ConfigurationError):
        JaicpConfig.from_env({})


@pytest.mark.parametrize(
    "bad_url",
    [
        "/relative",
        "jaicp.example",
        "ftp://jaicp.example",
        "https://jaicp.example/api?x=1",
        "https://jaicp.example/api#frag",
        "https://user:s3cr3t@jaicp.example",  # pragma: allowlist secret
    ],
)
@pytest.mark.parametrize("field_name", ["base_url", "web_base_url", "chat_base_url"])
def test_rejects_invalid_urls(field_name: str, bad_url: str) -> None:
    values: dict[str, object] = {"base_url": "https://jaicp.example"}
    values[field_name] = bad_url

    with pytest.raises(ConfigurationError):
        JaicpConfig(**values)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"connect_timeout": 0},
        {"read_timeout": -1},
        {"write_timeout": 0},
        {"pool_timeout": 0},
        {"retry_backoff": 0},
        {"max_retries": -1},
    ],
)
def test_rejects_invalid_numbers(kwargs: dict[str, object]) -> None:
    with pytest.raises(ConfigurationError):
        JaicpConfig(base_url="https://jaicp.example", **kwargs)  # type: ignore[arg-type]


def test_rejects_missing_ca_bundle(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError):
        JaicpConfig(base_url="https://jaicp.example", ca_bundle=tmp_path / "missing.pem")


def test_repr_hides_proxy() -> None:
    proxy = "http://user:s3cr3t-proxy@proxy.example:8080"  # pragma: allowlist secret
    cfg = JaicpConfig(base_url="https://jaicp.example", proxy=proxy)

    assert "s3cr3t-proxy" not in repr(cfg)
    assert cfg.proxy == proxy


def test_config_is_frozen() -> None:
    cfg = JaicpConfig(base_url="https://jaicp.example")

    with pytest.raises(FrozenInstanceError):
        cfg.base_url = "https://other.example"  # type: ignore[misc]


def test_from_env_strips_whitespace_and_cr(tmp_path: Path) -> None:
    ca = tmp_path / "ca.pem"
    ca.write_text("dummy")
    env = {
        "JAICP_BASE_URL": " https://jaicp.example\r ",
        "JAICP_WEB_BASE_URL": "https://web.jaicp.example\r",
        "JAICP_CHAT_BASE_URL": "\n",
        "JAICP_CA_BUNDLE": f" {ca}\r",
    }

    cfg = JaicpConfig.from_env(env)

    assert cfg.base_url == "https://jaicp.example"
    assert cfg.web_base_url == "https://web.jaicp.example"
    assert cfg.chat_base_url is None
    assert cfg.ca_bundle == ca


@pytest.mark.parametrize("value", ["  \r\n", "\t", " "])
def test_from_env_rejects_blank_base_url(value: str) -> None:
    with pytest.raises(ConfigurationError, match="Не задана"):
        JaicpConfig.from_env({"JAICP_BASE_URL": value})


def test_from_env_blank_optional_values_become_none() -> None:
    cfg = JaicpConfig.from_env(
        {
            "JAICP_BASE_URL": "https://jaicp.example",
            "JAICP_WEB_BASE_URL": " \r\n",
            "JAICP_CHAT_BASE_URL": "\t",
            "JAICP_CA_BUNDLE": "   ",
        }
    )

    assert cfg.web_base_url is None
    assert cfg.chat_base_url is None
    assert cfg.ca_bundle is None
