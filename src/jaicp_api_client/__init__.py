"""Клиент API платформы JAICP."""

import logging

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import (
    ApiError,
    AuthenticationError,
    ConfigurationError,
    JaicpError,
    NotFoundError,
    RateLimitError,
    ResponseDecodeError,
    ServerError,
    TransportError,
    mask_url,
)
from jaicp_api_client.http.auth import Auth, BearerAuth, WebSessionAuth
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.version import __version__

# Библиотека не настраивает корневой логгер: сообщения не выводятся, пока приложение
# не добавит обработчик к логгеру `jaicp_api_client`.
logging.getLogger(__name__).addHandler(logging.NullHandler())

__all__ = [
    "ApiError",
    "Auth",
    "AuthenticationError",
    "BearerAuth",
    "ConfigurationError",
    "HttpTransport",
    "JaicpConfig",
    "JaicpError",
    "NotFoundError",
    "RateLimitError",
    "ResponseDecodeError",
    "ServerError",
    "TransportError",
    "WebSessionAuth",
    "__version__",
    "mask_url",
]
