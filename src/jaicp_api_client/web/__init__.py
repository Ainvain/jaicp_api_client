"""Обёртка над недокументированными веб-эндпоинтами JAICP (editorbe, integrationadapter).

Эндпоинты не входят в публичную документацию и могут меняться между сборками;
сервисы пакета изолируют их от публичного контура.
"""

from jaicp_api_client.web.account import AccountResolver
from jaicp_api_client.web.backup import ProjectBackupService
from jaicp_api_client.web.client import WebClient
from jaicp_api_client.web.content import ProjectContentService
from jaicp_api_client.web.envvars import EnvVarsService
from jaicp_api_client.web.logs import ServerLogIterator, ServerLogsService
from jaicp_api_client.web.models import (
    AccountRef,
    AuthorizedSession,
    ContentFile,
    ContentFileInfo,
    ContentTree,
    EnvVar,
    SecretMetadata,
    ServerLogEntry,
    ServerLogStream,
    UserData,
)
from jaicp_api_client.web.nlp_token import NlpTokenService
from jaicp_api_client.web.secrets import SecretsService

__all__ = [
    "AccountRef",
    "AccountResolver",
    "AuthorizedSession",
    "ContentFile",
    "ContentFileInfo",
    "ContentTree",
    "EnvVar",
    "EnvVarsService",
    "NlpTokenService",
    "ProjectBackupService",
    "ProjectContentService",
    "SecretMetadata",
    "SecretsService",
    "ServerLogEntry",
    "ServerLogIterator",
    "ServerLogStream",
    "ServerLogsService",
    "UserData",
    "WebClient",
]
