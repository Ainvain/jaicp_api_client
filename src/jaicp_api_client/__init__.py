"""Клиент API платформы JAICP."""

import logging

from jaicp_api_client.client import PublicClient
from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import (
    ApiError,
    AuthenticationError,
    ConfigurationError,
    JaicpError,
    ModelDecodeError,
    NotFoundError,
    RateLimitError,
    ResponseDecodeError,
    ServerError,
    TransportError,
    mask_url,
)
from jaicp_api_client.http.auth import Auth, BearerAuth, WebSessionAuth
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models import (
    BOT_CHANNELS_TYPES,
    CALLS_BOT_CHANNEL_TYPES,
    CLASSIFICATION_ALGORITHMS,
    ENVIRONMENTS,
    KNOWN_CHANNEL_TYPES,
    LOCALES,
    PROJECT_CATEGORIES,
    PROJECT_WARNINGS,
    REPOSITORY_AUTH_TYPES,
    Channel,
    ChannelCreate,
    ChannelList,
    ChannelUpdate,
    Pagination,
    Project,
    ProjectCreate,
    ProjectList,
    ProjectSettings,
    ProjectSortField,
    ProjectUpdate,
    RepositoryReference,
)
from jaicp_api_client.secrets import Secret
from jaicp_api_client.services import ChannelService, ProjectService
from jaicp_api_client.version import __version__
from jaicp_api_client.web import (
    AccountResolver,
    EnvVar,
    EnvVarsService,
    ProjectBackupService,
    SecretMetadata,
    SecretsService,
    WebClient,
)

# Библиотека не настраивает корневой логгер: сообщения не выводятся, пока приложение
# не добавит обработчик к логгеру `jaicp_api_client`.
logging.getLogger(__name__).addHandler(logging.NullHandler())

__all__ = [
    "BOT_CHANNELS_TYPES",
    "CALLS_BOT_CHANNEL_TYPES",
    "CLASSIFICATION_ALGORITHMS",
    "ENVIRONMENTS",
    "KNOWN_CHANNEL_TYPES",
    "LOCALES",
    "PROJECT_CATEGORIES",
    "PROJECT_WARNINGS",
    "REPOSITORY_AUTH_TYPES",
    "AccountResolver",
    "ApiError",
    "Auth",
    "AuthenticationError",
    "BearerAuth",
    "Channel",
    "ChannelCreate",
    "ChannelList",
    "ChannelService",
    "ChannelUpdate",
    "ConfigurationError",
    "EnvVar",
    "EnvVarsService",
    "HttpTransport",
    "JaicpConfig",
    "JaicpError",
    "ModelDecodeError",
    "NotFoundError",
    "Pagination",
    "Project",
    "ProjectBackupService",
    "ProjectCreate",
    "ProjectList",
    "ProjectService",
    "ProjectSettings",
    "ProjectSortField",
    "ProjectUpdate",
    "PublicClient",
    "RateLimitError",
    "RepositoryReference",
    "ResponseDecodeError",
    "Secret",
    "SecretMetadata",
    "SecretsService",
    "ServerError",
    "TransportError",
    "WebClient",
    "WebSessionAuth",
    "__version__",
    "mask_url",
]
