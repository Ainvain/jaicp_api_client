"""E2E-проверки R5: поток серверных логов с серверным курсором.

Нужны переменные окружения `JAICP_BASE_URL`, `JAICP_TOKEN`, `JAICP_EMAIL`,
`JAICP_PASSWORD` (и при необходимости `JAICP_CA_BUNDLE`, `JAICP_WEB_BASE_URL`).
Используется отдельная тестовая учётная запись. Проект с префиксом `e2e-r5-`
удаляется в `finally`; токены и сырые сообщения логов не печатаются.
"""

from __future__ import annotations

import contextlib
import os
import ssl
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta

import httpx
import pytest

from jaicp_api_client import (
    BearerAuth,
    ChannelCreate,
    DeployRequest,
    JaicpConfig,
    JaicpError,
    NotFoundError,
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
) -> AsyncIterator[tuple[str, int, str]]:
    suffix = uuid.uuid4().hex[:8]
    project = await public.projects.create(ProjectCreate(name=f"{prefix}-{suffix}"))
    try:
        channel = await public.channels.create(
            project.id, ChannelCreate(channel_type="CHAT_API", channel_name="e2e-r5")
        )
        yield project.short_name, project.id, channel.bot_id
    finally:
        with contextlib.suppress(JaicpError):
            await public.projects.delete(project.id)


async def _deploy(
    public: PublicClient, web: WebClient, short: str, bot_id: str, marker: str
) -> None:
    # push фиксирует только изменённые файлы, поэтому меняем пробный файл.
    await web.content.write_file(short, "/src/e2e_probe.sc", f"// {marker}\n", force=True)
    await web.content.push(short, marker)
    handle = await public.deploy.deploy(
        DeployRequest(
            project_short_name=short,
            bot_id=bot_id,
            skip_tests=True,
            force_deploy=True,
            skip_notifications=True,
        )
    )
    result = await public.deploy.wait_for_deploy(
        handle.request_id, timeout=120.0, poll_interval=0.5
    )
    assert result.status == "ok"


async def test_server_logs_stream_cursor_and_idle_e2e() -> None:
    _require("JAICP_BASE_URL", "JAICP_TOKEN", "JAICP_EMAIL", "JAICP_PASSWORD")
    config = JaicpConfig.from_env()
    marker1 = f"e2e-r5-marker1-{uuid.uuid4().hex}"
    marker2 = f"e2e-r5-marker2-{uuid.uuid4().hex}"

    async with _public_client(config) as public, _web_client(config) as web:
        async with _project_channel(public, "e2e-r5") as (short, project_id, bot_id):
            await _deploy(public, web, short, bot_id, marker1)

            stream = await web.logs.watch(short)
            saved_url = stream.log_stream_url
            has_expected_prefix = saved_url.startswith("/restapi/serverLogs/v2/")
            assert has_expected_prefix, "log_stream_url не начинается с /restapi/serverLogs/v2/"

            entries1 = []
            async with web.logs.iter_logs(stream, idle_timeout=6.0) as logs1:
                async for entry in logs1:
                    entries1.append(entry)
                    if marker1 in entry.message:
                        # Закрываем поток между пачками без активного long-poll:
                        # отменённый по idle_timeout запрос может остаться на
                        # сервере и забрать следующую пачку, сдвинув курсор.
                        break

            has_entries1 = bool(entries1)
            assert has_entries1, "Первый поток логов не вернул записей"
            all_utc = all(
                entry.timestamp.tzinfo is not None and entry.timestamp.utcoffset() == timedelta(0)
                for entry in entries1
            )
            assert all_utc, "Не все timestamp первого потока в UTC"
            has_marker1 = any(marker1 in entry.message for entry in entries1)
            assert has_marker1, (
                "В первой пачке нет маркера первого деплоя; "
                "зафиксируйте отличие в docs/knowledge/logs.md"
            )

            keys1 = {(entry.timestamp, entry.message) for entry in entries1}

            await _deploy(public, web, short, bot_id, marker2)

            # Непрочитанные записи первого деплоя могут прийти в продолженной
            # пачке — это корректное продолжение курсора; проверяем только,
            # что уже прочитанные записи не повторяются.
            entries2 = []
            async with web.logs.iter_logs(saved_url, idle_timeout=10.0) as logs2:
                async for entry in logs2:
                    entries2.append(entry)

            has_entries2 = bool(entries2)
            assert has_entries2, (
                "Повторный поток логов не вернул записей; "
                "зафиксируйте отличие в docs/knowledge/logs.md"
            )
            keys2 = {(entry.timestamp, entry.message) for entry in entries2}
            has_overlap = bool(keys1 & keys2)
            assert not has_overlap, (
                "Повторный поток вернул записи из первой пачки; "
                "зафиксируйте отличие в docs/knowledge/logs.md"
            )
            has_marker2 = any(marker2 in entry.message for entry in entries2)
            assert has_marker2, (
                "Во второй пачке нет маркера второго деплоя; "
                "зафиксируйте отличие в docs/knowledge/logs.md"
            )
            started = time.monotonic()
            async with web.logs.iter_logs(saved_url, idle_timeout=2.0) as idle_logs:
                async for _entry in idle_logs:
                    pass
            elapsed = time.monotonic() - started
            assert elapsed < 15.0, (
                f"Таймаут простоя занял {elapsed:.1f} с (ожидалось меньше 15 с); "
                "зафиксируйте отличие в docs/knowledge/logs.md"
            )

            stream2 = await web.logs.watch(short)
            has_new_stream_url = stream2.log_stream_url != saved_url
            assert has_new_stream_url, (
                "Новый watch вернул тот же log_stream_url; "
                "зафиксируйте отличие в docs/knowledge/logs.md"
            )

        # Свой временный проект удалён в finally хелпера; чужие e2e-r5- не сканируем.
        try:
            await public.projects.get(project_id)
        except NotFoundError:
            pass
        except JaicpError as exc:
            pytest.fail(
                "projects.get после удаления проекта вернул "
                f"{type(exc).__name__} (status={getattr(exc, 'status_code', None)}), "
                "ожидался NotFoundError; зафиксируйте отличие в docs/knowledge/logs.md"
            )
        else:
            pytest.fail(
                "projects.get после удаления проекта не поднял NotFoundError; "
                "зафиксируйте отличие в docs/knowledge/logs.md"
            )
