"""Проверки фабрики клиентов и сессионного Runtime."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

pytest.importorskip("mcp")

from mcp_server.clients import DefaultClientFactory
from mcp_server.config import MCPSettings
from mcp_server.runtime import Runtime

from jaicp_api_client import (
    ChatClient,
    ConfigurationError,
    JaicpConfig,
    PublicClient,
    Secret,
    ServerLogStream,
    WebClient,
)


class FakeClient:
    def __init__(self, name: str) -> None:
        self.name = name
        self.closed = False

    async def aclose(self) -> None:
        self.closed = True


class FakeFactory:
    def __init__(self) -> None:
        self.public_calls = 0
        self.web_calls = 0
        self.chat_calls = 0
        self.nlp_calls: list[tuple[str, str]] = []
        self.nlp_token_calls: list[str] = []
        self.tokens: dict[str, str] = {"a": "token-a", "b": "token-b"}
        self.created: list[FakeClient] = []
        self.fail_public = False

    def public(self) -> Any:
        if self.fail_public:
            raise ConfigurationError("нет токена")
        self.public_calls += 1
        client = FakeClient("public")
        self.created.append(client)
        return client

    def web(self) -> Any:
        self.web_calls += 1
        client = FakeClient("web")
        self.created.append(client)
        return client

    async def nlp_token(self, project_short_name: str) -> str:
        self.nlp_token_calls.append(project_short_name)
        await asyncio.sleep(0.01)
        return self.tokens.get(project_short_name, f"token-{project_short_name}")

    def nlp_client(self, token: str) -> Any:
        self.nlp_calls.append(("?", token))
        client = FakeClient(f"nlp-{token}")
        self.created.append(client)
        return client

    def chat(self) -> Any:
        self.chat_calls += 1
        client = FakeClient("chat")
        self.created.append(client)
        return client


def make_settings(**kwargs: Any) -> MCPSettings:
    kwargs.setdefault("public_token", None)
    return MCPSettings(
        config=JaicpConfig(base_url="https://<host>", chat_base_url="https://<chat-host>"),
        **kwargs,
    )


async def test_runtime_caches_clients_under_concurrency() -> None:
    factory = FakeFactory()
    runtime = Runtime(make_settings(), factory)
    first, second = await asyncio.gather(runtime.public(), runtime.public())
    assert first is second
    assert factory.public_calls == 1
    assert await runtime.public() is first
    assert await runtime.web() is await runtime.web()
    assert factory.web_calls == 1
    await runtime.aclose()
    assert all(client.closed for client in factory.created)


async def test_runtime_does_not_cache_failed_creation() -> None:
    factory = FakeFactory()
    factory.fail_public = True
    runtime = Runtime(make_settings(), factory)
    with pytest.raises(ConfigurationError):
        await runtime.public()
    factory.fail_public = False
    client = await runtime.public()
    assert client.name == "public"
    await runtime.aclose()


async def test_runtime_nlp_caches_by_project_and_token_and_masks() -> None:
    factory = FakeFactory()
    runtime = Runtime(make_settings(public_token=Secret("env-token")), factory)
    first = await runtime.nlp("a")
    assert await runtime.nlp("a") is first
    assert (await runtime.nlp("b")).name == "nlp-token-b"
    assert factory.nlp_token_calls == ["a", "b"]
    assert "token-a" not in runtime.mask_text("log value token-a")
    assert "env-token" not in runtime.mask_text("env-token in log")
    await runtime.aclose()


async def test_runtime_nlp_concurrent_calls_resolve_token_once() -> None:
    factory = FakeFactory()
    runtime = Runtime(make_settings(), factory)
    clients = await asyncio.gather(*(runtime.nlp("demo") for _ in range(5)))
    assert all(client is clients[0] for client in clients)
    assert factory.nlp_token_calls == ["demo"]
    await runtime.aclose()


async def test_runtime_log_stream_registry() -> None:
    factory = FakeFactory()
    runtime = Runtime(make_settings(), factory)
    stream = ServerLogStream(
        log_stream_url="/restapi/serverLogs/v2/1:2",
        bot_id="bot",
        client_id="client",
    )
    stream_id = runtime.register_stream(stream)
    assert runtime.get_stream(stream_id) is stream
    assert stream_id != stream.log_stream_url
    with pytest.raises(ConfigurationError):
        runtime.get_stream("unknown")
    await runtime.aclose()
    with pytest.raises(ConfigurationError):
        runtime.get_stream(stream_id)


async def test_runtime_close_is_idempotent() -> None:
    factory = FakeFactory()
    runtime = Runtime(make_settings(), factory)
    await runtime.public()
    await runtime.aclose()
    await runtime.aclose()


def test_default_factory_requires_tokens() -> None:
    settings = make_settings()
    factory = DefaultClientFactory(settings.config, settings)
    with pytest.raises(ConfigurationError, match="JAICP_TOKEN"):
        factory.public()
    with pytest.raises(ConfigurationError, match="JAICP_EMAIL"):
        factory.web()
    with pytest.raises(ConfigurationError, match="JAICP_CHAT_TOKEN"):
        factory.chat()
    with pytest.raises(ConfigurationError, match="JAICP_EMAIL"):
        asyncio.run(factory.nlp_token("demo"))


async def test_default_factory_creates_real_clients() -> None:
    settings = make_settings(public_token=Secret("public-token"), chat_token=Secret("chat-token"))
    factory = DefaultClientFactory(settings.config, settings)
    public = factory.public()
    assert isinstance(public, PublicClient)
    await public.aclose()
    chat = factory.chat()
    assert isinstance(chat, ChatClient)
    await chat.aclose()
    settings_web = make_settings(web_email="<email>", web_password=Secret("web-password"))
    web_factory = DefaultClientFactory(settings_web.config, settings_web)
    web = web_factory.web()
    assert isinstance(web, WebClient)
    await web.aclose()


def test_default_factory_chat_unified_validation() -> None:
    config = make_settings().config
    invalid = make_settings(chat_token=Secret("chat"), chat_unified="maybe")
    with pytest.raises(ConfigurationError, match="JAICP_CHAT_UNIFIED"):
        DefaultClientFactory(config, invalid).chat()
    missing_public = make_settings(chat_token=Secret("chat"), chat_unified="yes")
    with pytest.raises(ConfigurationError, match="JAICP_TOKEN"):
        DefaultClientFactory(config, missing_public).chat()
    valid = make_settings(
        public_token=Secret("public"), chat_token=Secret("chat"), chat_unified="yes"
    )
    client = DefaultClientFactory(config, valid).chat()
    assert isinstance(client, ChatClient)
    asyncio.run(client.aclose())


async def test_default_factory_nlp_pair_validation() -> None:
    config = make_settings().config
    mismatched = make_settings(nlp_token=Secret("nlp-token"), nlp_project="a")
    factory = DefaultClientFactory(config, mismatched)
    assert await factory.nlp_token("a") == "nlp-token"
    with pytest.raises(ConfigurationError, match="другого проекта"):
        await factory.nlp_token("b")
    incomplete = make_settings(nlp_token=Secret("nlp-token"))
    with pytest.raises(ConfigurationError, match="JAICP_NLP_PROJECT"):
        await DefaultClientFactory(config, incomplete).nlp_token("a")


async def test_default_factory_nlp_token_from_web(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    class FakeTokenService:
        async def get(self, project_short_name: str) -> Secret:
            calls.append(project_short_name)
            return Secret(f"web-token-{project_short_name}")

    class FakeWebClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            self.nlp_token = FakeTokenService()
            self.closed = False

        async def __aenter__(self) -> FakeWebClient:
            return self

        async def __aexit__(self, *args: object) -> None:
            self.closed = True

        async def aclose(self) -> None:
            self.closed = True

    monkeypatch.setattr("mcp_server.clients.WebClient", FakeWebClient)
    settings = make_settings(web_email="<email>", web_password=Secret("web-password"))
    factory = DefaultClientFactory(settings.config, settings)
    assert await factory.nlp_token("demo") == "web-token-demo"
    assert await factory.nlp_token("demo") == "web-token-demo"
    assert calls == ["demo"]
