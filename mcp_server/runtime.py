"""Сессионный Runtime MCP-сервера: кэш клиентов, секреты и потоки логов."""

from __future__ import annotations

import asyncio
import contextlib
import uuid
from typing import Any

from jaicp_api_client import (
    ChatClient,
    ConfigurationError,
    NlpDirectClient,
    PublicClient,
    ServerLogStream,
    WebClient,
)
from mcp_server.clients import ClientFactory
from mcp_server.config import MCPSettings
from mcp_server.masking import mask_sensitive_text


class Runtime:
    """Состояние одной MCP-сессии: созданные клиенты, секреты и потоки логов."""

    def __init__(self, settings: MCPSettings, factory: ClientFactory) -> None:
        self.settings = settings
        self._factory = factory
        self._lock = asyncio.Lock()
        self._public: PublicClient | None = None
        self._web: WebClient | None = None
        self._chat: ChatClient | None = None
        self._nlp: dict[tuple[str, str], NlpDirectClient] = {}
        self._nlp_tokens: dict[str, str] = {}
        self._clients: list[Any] = []
        self._sensitive: set[str] = set(settings.sensitive_values())
        self._streams: dict[str, ServerLogStream] = {}

    async def public(self) -> PublicClient:
        if self._public is None:
            async with self._lock:
                if self._public is None:
                    client = self._factory.public()
                    self._public = client
                    self._clients.append(client)
        return self._public

    async def web(self) -> WebClient:
        if self._web is None:
            async with self._lock:
                if self._web is None:
                    client = self._factory.web()
                    self._web = client
                    self._clients.append(client)
        return self._web

    async def chat(self) -> ChatClient:
        if self._chat is None:
            async with self._lock:
                if self._chat is None:
                    client = self._factory.chat()
                    self._chat = client
                    self._clients.append(client)
        return self._chat

    async def nlp(self, project_short_name: str) -> NlpDirectClient:
        async with self._lock:
            token = self._nlp_tokens.get(project_short_name)
            if token is None:
                token = await self._factory.nlp_token(project_short_name)
                self._nlp_tokens[project_short_name] = token
                self.add_sensitive(token)
            key = (project_short_name, token)
            client = self._nlp.get(key)
            if client is None:
                client = self._factory.nlp_client(token)
                self._nlp[key] = client
                self._clients.append(client)
            return client

    def add_sensitive(self, value: str | None) -> None:
        """Запомнить секрет для маскирования в сообщениях логов и ошибок."""
        if value:
            self._sensitive.add(value)

    @property
    def sensitive_values(self) -> tuple[str, ...]:
        return tuple(self._sensitive)

    def mask_text(self, text: str) -> str:
        return mask_sensitive_text(text, self._sensitive)

    def register_stream(self, stream: ServerLogStream) -> str:
        stream_id = uuid.uuid4().hex
        self._streams[stream_id] = stream
        return stream_id

    def get_stream(self, stream_id: str) -> ServerLogStream:
        stream = self._streams.get(stream_id)
        if stream is None:
            raise ConfigurationError("Неизвестный stream_id; вызовите logs_watch заново")
        return stream

    async def aclose(self) -> None:
        """Закрыть созданные клиенты и очистить состояние (идемпотентно)."""
        async with self._lock:
            clients = self._clients
            self._clients = []
            self._public = None
            self._web = None
            self._chat = None
            self._nlp.clear()
            self._nlp_tokens.clear()
            self._streams.clear()
        for client in clients:
            with contextlib.suppress(Exception):
                await client.aclose()
