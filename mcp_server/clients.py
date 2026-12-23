"""Фабрика клиентов ядра для MCP-сервера."""

from __future__ import annotations

import asyncio
from typing import Protocol

from jaicp_api_client import (
    BearerAuth,
    ChatClient,
    ConfigurationError,
    JaicpConfig,
    NlpDirectClient,
    PublicClient,
    Secret,
    WebClient,
    WebSessionAuth,
)
from mcp_server.config import MCPSettings, parse_chat_unified


class ClientFactory(Protocol):
    """Создаёт клиенты ядра; Runtime отвечает за кэш и закрытие."""

    def public(self) -> PublicClient: ...

    def web(self) -> WebClient: ...

    async def nlp_token(self, project_short_name: str) -> str: ...

    def nlp_client(self, token: str) -> NlpDirectClient: ...

    def chat(self) -> ChatClient: ...


def _reveal_secret(secret: Secret | None, env_name: str) -> str:
    if secret is None:
        raise ConfigurationError(f"Не задана переменная окружения {env_name}")
    raw = secret.reveal()
    if not raw:
        raise ConfigurationError(f"Переменная окружения {env_name} пуста")
    return raw


class DefaultClientFactory:
    """Боевая фабрика: строит клиенты из JaicpConfig и переменных окружения."""

    def __init__(self, config: JaicpConfig, settings: MCPSettings) -> None:
        self._config = config
        self._settings = settings
        self._nlp_tokens: dict[str, str] = {}
        self._token_lock = asyncio.Lock()

    def public(self) -> PublicClient:
        token = _reveal_secret(self._settings.public_token, "JAICP_TOKEN")
        return PublicClient(config=self._config, auth=BearerAuth(token))

    def web(self) -> WebClient:
        email = self._settings.web_email
        password_secret = self._settings.web_password
        if not email or password_secret is None:
            raise ConfigurationError(
                "Для веб-контура нужны переменные окружения JAICP_EMAIL и JAICP_PASSWORD"
            )
        password = _reveal_secret(password_secret, "JAICP_PASSWORD")
        return WebClient(config=self._config, auth=WebSessionAuth(email, password))

    async def nlp_token(self, project_short_name: str) -> str:
        has_token = self._settings.nlp_token is not None
        has_project = bool(self._settings.nlp_project)
        if has_token or has_project:
            if not has_token:
                raise ConfigurationError(
                    "Для токена NLP Direct не задана переменная JAICP_NLP_TOKEN"
                )
            if not has_project:
                raise ConfigurationError(
                    "Для токена NLP Direct не задана переменная JAICP_NLP_PROJECT"
                )
            if self._settings.nlp_project != project_short_name:
                raise ConfigurationError(
                    "Токен NLP Direct выдан для другого проекта; "
                    "проверьте JAICP_NLP_PROJECT и project_short_name"
                )
            return _reveal_secret(self._settings.nlp_token, "JAICP_NLP_TOKEN")
        cached = self._nlp_tokens.get(project_short_name)
        if cached is not None:
            return cached
        async with self._token_lock:
            cached = self._nlp_tokens.get(project_short_name)
            if cached is not None:
                return cached
            email = self._settings.web_email
            password_secret = self._settings.web_password
            if not email or password_secret is None:
                raise ConfigurationError(
                    "Для получения токена NLP Direct нужны JAICP_EMAIL и JAICP_PASSWORD "
                    "или пара JAICP_NLP_TOKEN и JAICP_NLP_PROJECT"
                )
            password = _reveal_secret(password_secret, "JAICP_PASSWORD")
            auth = WebSessionAuth(email, password)
            async with WebClient(config=self._config, auth=auth) as web:
                token = await web.nlp_token.get(project_short_name)
            raw = _reveal_secret(token, "JAICP_NLP_TOKEN")
            self._nlp_tokens[project_short_name] = raw
            return raw

    def nlp_client(self, token: str) -> NlpDirectClient:
        return NlpDirectClient(config=self._config, token=Secret(token))

    def chat(self) -> ChatClient:
        unified = parse_chat_unified(self._settings.chat_unified)
        token = _reveal_secret(self._settings.chat_token, "JAICP_CHAT_TOKEN")
        if unified:
            public_token = _reveal_secret(self._settings.public_token, "JAICP_TOKEN")
            return ChatClient(
                config=self._config,
                token=token,
                auth=BearerAuth(public_token),
            )
        return ChatClient(config=self._config, token=token)
