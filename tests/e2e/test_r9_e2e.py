"""E2E-проверки R9: Chat API (channel и unified режимы).

Нужны переменные окружения `JAICP_BASE_URL`, `JAICP_TOKEN`, `JAICP_EMAIL`,
`JAICP_PASSWORD`, `JAICP_CHAT_BASE_URL` (и при необходимости
`JAICP_WEB_BASE_URL`, `JAICP_CA_BUNDLE`). Используется отдельная тестовая
учётная запись. Временные проекты `e2e-r9-*` удаляются в `finally`; токены,
идентификаторы, тексты диалогов и сырые ответы не печатаются.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import ssl
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import pytest

from jaicp_api_client import (
    AuthenticationError,
    BearerAuth,
    ChannelCreate,
    ChatClient,
    ChatResponse,
    ChatStateNotFoundError,
    DeployRequest,
    JaicpConfig,
    JaicpError,
    ProjectCreate,
    PublicClient,
    WebClient,
    WebSessionAuth,
)
from jaicp_api_client.http.transport import HttpTransport

pytestmark = pytest.mark.e2e

_MAIN_SC = """theme: /

    state: Start
        q!: $regex</start>
        a: start-ok

    state: Hello
        q!: $regex<hello>
        a: hello-ok
"""


def _require(*names: str) -> None:
    missing = [name for name in names if not os.environ.get(name)]
    if missing:
        pytest.skip("Не заданы переменные окружения: " + ", ".join(missing))


def _external_client(config: JaicpConfig) -> httpx.AsyncClient:
    verify: ssl.SSLContext | bool = True
    if config.ca_bundle is not None:
        verify = ssl.create_default_context(cafile=str(config.ca_bundle))
    timeout = httpx.Timeout(
        config.read_timeout,
        connect=config.connect_timeout,
        write=config.write_timeout,
        pool=config.pool_timeout,
    )
    return httpx.AsyncClient(
        base_url=config.web_base_url or config.base_url,
        timeout=timeout,
        verify=verify,
        proxy=config.proxy,
        follow_redirects=False,
    )


@asynccontextmanager
async def _web_client(config: JaicpConfig) -> AsyncIterator[WebClient]:
    client = _external_client(config)
    auth = WebSessionAuth(os.environ["JAICP_EMAIL"], os.environ["JAICP_PASSWORD"])
    transport = HttpTransport.from_config(
        config,
        contour="web",
        auth=auth,
        default_headers={"Product": "botadmin"},
        client=client,
    )
    web = WebClient.from_transport(transport)
    try:
        yield web
    finally:
        try:
            if auth.is_authenticated:
                await auth.logout(client)
        finally:
            await client.aclose()


def _public_client(config: JaicpConfig) -> PublicClient:
    return PublicClient(config=config, auth=BearerAuth(os.environ["JAICP_TOKEN"]))


@asynccontextmanager
async def _project(public: PublicClient, prefix: str) -> AsyncIterator[tuple[str, int]]:
    suffix = uuid.uuid4().hex[:8]
    project = await public.projects.create(ProjectCreate(name=f"{prefix}-{suffix}"))
    try:
        yield project.short_name, project.id
    finally:
        with contextlib.suppress(JaicpError):
            await public.projects.delete(project.id)


def _expect(condition: bool, message: str) -> None:
    """Проверить условие, не раскрывая значения идентификаторов в выводе."""
    if not condition:
        pytest.fail(message)


_SUSPENDED_ANSWER = "Извините, работа временно приостановлена"


def _skip_if_tariff_suspended(reply: ChatResponse) -> None:
    """Пропустить E2E, если платформа вернула заглушку исчерпания лимита."""
    if reply.data.answer == _SUSPENDED_ANSWER and reply.data.nlp_class is None:
        pytest.skip("Лимит уникальных пользователей тарифа исчерпан")


async def _wait_bot_response(chat: ChatClient, client_id: str, *, timeout: float = 20.0) -> None:
    """Дождаться события botResponse с ответом тестового бота."""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while True:
        page = await chat.get_events(client_id, all=True, ts=0)
        for event in page.events:
            if not isinstance(event.event, ChatResponse):
                continue
            _skip_if_tariff_suspended(event.event)
            if event.event.data.answer == "hello-ok":
                return
        if loop.time() >= deadline:
            pytest.fail("Не дождались события с ответом бота в Chat API")
        await asyncio.sleep(0.5)


async def test_chat_api_channel_and_unified_e2e() -> None:
    _require(
        "JAICP_BASE_URL",
        "JAICP_TOKEN",
        "JAICP_EMAIL",
        "JAICP_PASSWORD",
        "JAICP_CHAT_BASE_URL",
    )
    config = JaicpConfig.from_env()
    async with (
        _public_client(config) as public,
        _web_client(config) as web,
        _project(public, "e2e-r9") as (short, project_id),
    ):
        await web.content.write_file(short, "/src/main.sc", _MAIN_SC, force=True)
        await web.content.push(short, "e2e r9 chat api")

        channel = await public.channels.create(
            project_id,
            ChannelCreate(channel_type="CHAT_API", channel_name="e2e-r9-chat"),
        )
        assert channel.access_token is not None
        token = channel.access_token.reveal()
        assert token

        handle = await public.deploy.deploy(
            DeployRequest(
                project_short_name=short,
                bot_id=channel.bot_id,
                skip_tests=True,
                force_deploy=True,
                skip_notifications=True,
            )
        )
        result = await public.deploy.wait_for_deploy(
            handle.request_id, timeout=120.0, poll_interval=1.0
        )
        assert result.status == "ok"

        # Фиксированные clientId не увеличивают лимит уникальных пользователей
        # тарифа при повторных запусках E2E.
        sync_client = "e2e-r9-sync"
        async_client = "e2e-r9-async"
        unified_client = "e2e-r9-unified"
        state_client = f"e2e-r9-state-{uuid.uuid4().hex[:8]}"

        async with ChatClient(config=config, token=token) as chat:
            reply = await chat.send(sync_client, query="hello")
            _skip_if_tariff_suspended(reply)
            assert reply.data.answer == "hello-ok"
            _expect(reply.client_id == sync_client, "Ответ Chat API пришёл для другого клиента")

            with pytest.raises(ChatStateNotFoundError):
                await chat.get_state(state_client)

            state = {"step": 1, "nested": {"ok": True}}
            await chat.save_state(state_client, state)
            assert (await chat.get_state(state_client)).root == state

            page = await chat.history(sync_client, page_size=10, page_num=0)
            _expect(
                any(
                    isinstance(message.message, ChatResponse)
                    and message.message.data.answer == "hello-ok"
                    for message in page.messages
                ),
                "В истории переписки нет ответа бота",
            )

            question = await chat.send_async(async_client, query="hello")
            _expect(bool(question.question_id.strip()), "Пустой questionId асинхронного запроса")
            await _wait_bot_response(chat, async_client)

        async with ChatClient(
            config=config,
            token=token,
            auth=BearerAuth(os.environ["JAICP_TOKEN"]),
        ) as unified:
            try:
                unified_reply = await unified.send(unified_client, query="hello")
            except AuthenticationError as exc:
                if exc.status_code == 403 and "Forbidden" in (exc.body or ""):
                    pytest.skip("Единый токен не имеет доступа MESSAGING_API")
                raise
            _skip_if_tariff_suspended(unified_reply)
            assert unified_reply.data.answer == "hello-ok"
            unified_history = await unified.history(unified_client, page_size=10, page_num=0)
            _expect(
                any(
                    isinstance(message.message, ChatResponse)
                    and message.message.data.answer == "hello-ok"
                    for message in unified_history.messages
                ),
                "В unified-режиме история не содержит ответа бота",
            )
            unified_state_client = f"e2e-r9-ustate-{uuid.uuid4().hex[:8]}"
            unified_state = {"unified": True, "step": 2}
            await unified.save_state(unified_state_client, unified_state)
            assert (await unified.get_state(unified_state_client)).root == unified_state


async def test_no_e2e_r9_projects_left_e2e() -> None:
    _require("JAICP_BASE_URL", "JAICP_TOKEN")
    config = JaicpConfig.from_env()
    leftovers: list[str] = []
    async with _public_client(config) as public:
        found = 0
        page = 0
        while True:
            result = await public.projects.list(page=page, size=100)
            for project in result.projects:
                found += 1
                if project.name.startswith("e2e-r9-"):
                    leftovers.append(project.name)
            if not result.projects or found >= result.paging.total_count:
                break
            page += 1

    assert leftovers == []
