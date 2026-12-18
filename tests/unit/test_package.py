"""Базовые проверки пакета: импорт и версия."""

from jaicp_api_client import __version__


def test_version_is_exposed() -> None:
    assert __version__


def test_version_module_matches_package() -> None:
    from jaicp_api_client import version

    assert version.__version__ == __version__


def test_core_public_api_is_exported() -> None:
    import jaicp_api_client as pkg

    expected = {
        "JaicpConfig",
        "HttpTransport",
        "Auth",
        "BearerAuth",
        "WebSessionAuth",
        "JaicpError",
        "ConfigurationError",
        "TransportError",
        "ApiError",
        "AuthenticationError",
        "NotFoundError",
        "RateLimitError",
        "ServerError",
        "ResponseDecodeError",
        "mask_url",
    }
    assert expected <= set(pkg.__all__)
    for name in expected:
        assert hasattr(pkg, name), name


def test_package_logger_has_null_handler() -> None:
    import logging

    logger = logging.getLogger("jaicp_api_client")
    assert any(isinstance(handler, logging.NullHandler) for handler in logger.handlers)
