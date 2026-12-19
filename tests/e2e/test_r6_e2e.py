"""E2E-проверки R6: тестовый чат-виджет, автотесты и ошибки публикации.

Нужны переменные окружения `JAICP_BASE_URL`, `JAICP_TOKEN`, `JAICP_EMAIL`,
`JAICP_PASSWORD` (и при необходимости `JAICP_CA_BUNDLE`, `JAICP_WEB_BASE_URL`).
Используется отдельная тестовая учётная запись. Проекты с префиксом `e2e-r6-`
удаляются в `finally`; токены и сырые ответы не печатаются.
"""

from __future__ import annotations

import contextlib
import os
import ssl
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

import httpx
import pytest

from jaicp_api_client import (
    BearerAuth,
    DeploySyntaxError,
    DeployTestsFailedError,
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
    web = WebClient.from_transport(transport, auto_apply_envvars=False)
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


async def _enable_tests(web: WebClient, short: str) -> None:
    config_file = await web.content.read_file(short, "/chatbot.yaml")
    old_block = "tests:\n    exclude:\n        - '*.xml'"
    new_block = "tests:\n    exclude: []"
    if old_block not in config_file.content:
        pytest.fail("Шаблон chatbot.yaml не содержит ожидаемый блок tests.exclude")
    updated = config_file.content.replace(old_block, new_block, 1)
    await web.content.write_file(short, "/chatbot.yaml", updated, force=True)
    assert (await web.content.read_file(short, "/chatbot.yaml")).content == updated


async def test_test_widget_publish_autotests_and_dialog_e2e() -> None:
    _require("JAICP_BASE_URL", "JAICP_TOKEN", "JAICP_EMAIL", "JAICP_PASSWORD")
    config = JaicpConfig.from_env()
    async with (
        _public_client(config) as public,
        _web_client(config) as web,
        _project(public, "e2e-r6-widget") as (short, project_id),
    ):
        await web.content.write_file(short, "/src/main.sc", _MAIN_SC, force=True)
        await _enable_tests(web, short)
        passing_test = (
            '<test><test-case id="ok"><q>hello</q><a text="hello-ok"/></test-case></test>'
        )
        await web.content.write_file(short, "/test/test.xml", passing_test, force=True)
        await web.content.push(short, "e2e r6 test widget")

        widget = await web.test_widget.publish(short, skip_tests=False, force_deploy=True)
        parts = urlsplit(widget.script_url)
        assert parts.scheme in {"http", "https"}
        assert parts.netloc
        assert "/chatwidget/" in parts.path
        assert parts.path.endswith("/justwidget.js")
        assert await public.channels.list(project_id) == []

        async with web.test_widget.open_chat(widget) as chat:
            await chat.start()
            reply = await chat.receive(timeout=10.0)
            assert reply.text == "start-ok"
            answer = await chat.ask("hello", timeout=10.0)
            assert answer.text == "hello-ok"


async def test_test_widget_skip_tests_and_errors_e2e() -> None:
    _require("JAICP_BASE_URL", "JAICP_TOKEN", "JAICP_EMAIL", "JAICP_PASSWORD")
    config = JaicpConfig.from_env()
    async with (
        _public_client(config) as public,
        _web_client(config) as web,
        _project(public, "e2e-r6-errors") as (short, project_id),
    ):
        await web.content.write_file(short, "/src/main.sc", _MAIN_SC, force=True)
        await _enable_tests(web, short)
        failing_test = (
            '<test><test-case id="fail"><q>/start</q><a state="/NoSuchState"/></test-case></test>'
        )
        await web.content.write_file(short, "/test/test.xml", failing_test, force=True)
        await web.content.push(short, "e2e r6 failing test")

        widget = await web.test_widget.publish(short, skip_tests=True, force_deploy=True)
        assert await public.channels.list(project_id) == []
        async with web.test_widget.open_chat(widget) as chat:
            await chat.start()
            reply = await chat.receive(timeout=10.0)
            assert reply.text == "start-ok"
            answer = await chat.ask("hello", timeout=10.0)
            assert answer.text == "hello-ok"

        with pytest.raises(DeployTestsFailedError) as tests_info:
            await web.test_widget.publish(short, skip_tests=False, force_deploy=True)
        test_errors = tests_info.value.test_errors
        assert test_errors
        assert any(
            error.file and error.file.endswith("test.xml") and error.test_case == "fail"
            for error in test_errors
        )

        broken = "state: Broken\n    a: @@@ invalid ((("
        await web.content.write_file(short, "/src/main.sc", broken, force=True)
        await web.content.push(short, "e2e r6 broken syntax")
        with pytest.raises(DeploySyntaxError) as syntax_info:
            await web.test_widget.publish(short, skip_tests=True, force_deploy=True)
        assert syntax_info.value.issues


async def test_no_e2e_r6_projects_left_e2e() -> None:
    _require("JAICP_BASE_URL", "JAICP_TOKEN", "JAICP_EMAIL", "JAICP_PASSWORD")
    config = JaicpConfig.from_env()
    leftovers: list[str] = []
    async with _public_client(config) as public:
        found = 0
        page = 0
        while True:
            result = await public.projects.list(page=page, size=100)
            for project in result.projects:
                found += 1
                if project.name.startswith("e2e-r6-"):
                    leftovers.append(project.name)
            if not result.projects or found >= result.paging.total_count:
                break
            page += 1

    assert leftovers == []
