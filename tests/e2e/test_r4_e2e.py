"""E2E-проверки R4: публикация в канал, Async API и загрузка кода.

Нужны переменные окружения `JAICP_BASE_URL`, `JAICP_TOKEN`, `JAICP_EMAIL`,
`JAICP_PASSWORD` (и при необходимости `JAICP_CA_BUNDLE`, `JAICP_WEB_BASE_URL`).
Используется отдельная тестовая учётная запись. Проекты с префиксом `e2e-r4-`
удаляются в `finally`; токены и сырые ответы не печатаются.
"""

from __future__ import annotations

import contextlib
import os
import ssl
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import pytest

from jaicp_api_client import (
    BearerAuth,
    ChannelCreate,
    DeployRequest,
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
async def _project_channel(
    public: PublicClient, prefix: str
) -> AsyncIterator[tuple[str, int, int]]:
    suffix = uuid.uuid4().hex[:8]
    project = await public.projects.create(ProjectCreate(name=f"{prefix}-{suffix}"))
    try:
        channel = await public.channels.create(
            project.id, ChannelCreate(channel_type="CHAT_API", channel_name="e2e-r4")
        )
        yield project.short_name, project.id, channel.id
    finally:
        with contextlib.suppress(JaicpError):
            await public.projects.delete(project.id)


async def test_deploy_success_and_content_files_e2e() -> None:
    _require("JAICP_BASE_URL", "JAICP_TOKEN", "JAICP_EMAIL", "JAICP_PASSWORD")
    config = JaicpConfig.from_env()
    async with (
        _public_client(config) as public,
        _web_client(config) as web,
        _project_channel(public, "e2e-r4-success") as (short, _project_id, _channel_id),
    ):
        tree = await web.content.tree(short)
        names = {item.name for item in tree.files}
        assert {"/chatbot.yaml", "/src/main.sc", "/test/test.xml"} <= names
        assert tree.main_file

        probe_path = "/src/e2e_probe.sc"
        probe = "// e2e probe\n"
        written = await web.content.write_file(short, probe_path, probe, force=True)
        assert written.name == probe_path
        assert written.content == probe

        read = await web.content.read_file(short, probe_path)
        assert read.content == probe
        tree_with_probe = await web.content.tree(short)
        assert probe_path in {item.name for item in tree_with_probe.files}

        await web.content.delete_file(short, probe_path)
        tree_after_delete = await web.content.tree(short)
        assert probe_path not in {item.name for item in tree_after_delete.files}

        await web.content.push(short, "e2e r4 content check")
        handle = await public.deploy.deploy(
            DeployRequest(
                project_short_name=short,
                bot_id=await _channel_bot_id(public, _channel_id),
                skip_tests=True,
                force_deploy=True,
                skip_notifications=True,
            )
        )
        result = await public.deploy.wait_for_deploy(
            handle.request_id, timeout=120.0, poll_interval=0.5
        )

        assert result.status == "ok"
        assert result.task_id is not None
        assert result.bot_id is not None


async def _channel_bot_id(public: PublicClient, channel_id: int) -> str:
    channel = await public.channels.get(channel_id)
    return channel.bot_id


async def test_deploy_syntax_error_e2e() -> None:
    _require("JAICP_BASE_URL", "JAICP_TOKEN", "JAICP_EMAIL", "JAICP_PASSWORD")
    config = JaicpConfig.from_env()
    async with (
        _public_client(config) as public,
        _web_client(config) as web,
        _project_channel(public, "e2e-r4-syntax") as (short, _project_id, channel_id),
    ):
        bad = "state: Broken\n    a: @@@ invalid syntax ((("
        await web.content.write_file(short, "/src/main.sc", bad, force=True)
        await web.content.push(short, "e2e r4 syntax error")
        handle = await public.deploy.deploy(
            DeployRequest(
                project_short_name=short,
                bot_id=await _channel_bot_id(public, channel_id),
                skip_tests=True,
                force_deploy=True,
                skip_notifications=True,
            )
        )
        with pytest.raises(DeploySyntaxError) as info:
            await public.deploy.wait_for_deploy(handle.request_id, timeout=120.0, poll_interval=0.5)

        exc = info.value
        assert exc.request_id == handle.request_id
        assert exc.task_id is not None
        assert exc.issues
        assert any(issue.file.endswith("main.sc") for issue in exc.issues)
        assert exc.output and "DEPLOY FAILED" in exc.output


async def test_deploy_test_failed_e2e() -> None:
    _require("JAICP_BASE_URL", "JAICP_TOKEN", "JAICP_EMAIL", "JAICP_PASSWORD")
    config = JaicpConfig.from_env()
    async with (
        _public_client(config) as public,
        _web_client(config) as web,
        _project_channel(public, "e2e-r4-tests") as (short, _project_id, channel_id),
    ):
        config_file = await web.content.read_file(short, "/chatbot.yaml")
        old_block = "tests:\n    exclude:\n        - '*.xml'"
        new_block = "tests:\n    exclude: []"
        if old_block not in config_file.content:
            pytest.fail("Шаблон chatbot.yaml не содержит ожидаемый блок tests.exclude")
        updated = config_file.content.replace(old_block, new_block, 1)
        await web.content.write_file(short, "/chatbot.yaml", updated, force=True)
        assert (await web.content.read_file(short, "/chatbot.yaml")).content == updated

        failing_test = (
            '<test><test-case id="fail"><q>/start</q><a state="/NoSuchState"/></test-case></test>'
        )
        await web.content.write_file(short, "/test/test.xml", failing_test, force=True)
        assert (await web.content.read_file(short, "/test/test.xml")).content == failing_test
        await web.content.push(short, "e2e r4 failing test")
        assert (await web.content.read_file(short, "/test/test.xml")).content == failing_test
        handle = await public.deploy.deploy(
            DeployRequest(
                project_short_name=short,
                bot_id=await _channel_bot_id(public, channel_id),
                skip_tests=False,
                run_tests_in_background=False,
                force_deploy=True,
                skip_notifications=True,
            )
        )
        try:
            result = await public.deploy.wait_for_deploy(
                handle.request_id, timeout=120.0, poll_interval=0.5
            )
        except DeployTestsFailedError as exc:
            assert exc.request_id == handle.request_id
            assert exc.test_errors
            assert any(error.test_case == "fail" for error in exc.test_errors)
            assert any(error.file and error.file.endswith("test.xml") for error in exc.test_errors)
        else:
            pytest.fail(
                "Ожидался DeployTestsFailedError, получен статус "
                f"{result.status!r}, comment={result.revision_comment!r}, "
                f"output={result.output!r}; зафиксируйте отличие в docs/knowledge/deploy.md"
            )


async def test_no_e2e_r4_projects_left_e2e() -> None:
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
                if project.name.startswith("e2e-r4-"):
                    leftovers.append(project.name)
            if not result.projects or found >= result.paging.total_count:
                break
            page += 1

    assert leftovers == []
