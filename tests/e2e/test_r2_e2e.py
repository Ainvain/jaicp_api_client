"""E2E-проверки R2: переменные среды, секреты, экспорт и импорт проекта.

Нужны переменные окружения `JAICP_BASE_URL`, `JAICP_TOKEN`, `JAICP_EMAIL`,
`JAICP_PASSWORD` (и `JAICP_CA_BUNDLE` для on-prem с корпоративным CA).
Используется отдельная тестовая учётная запись: веб-сессия привязана к
последнему использованному аккаунту. Проекты с префиксом `e2e-r2-` удаляются
в `finally`.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import ssl
import uuid
import zipfile
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import pytest

from jaicp_api_client import (
    BearerAuth,
    JaicpConfig,
    JaicpError,
    ProjectCreate,
    PublicClient,
    Secret,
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


async def test_envvars_e2e() -> None:
    _require("JAICP_BASE_URL", "JAICP_TOKEN", "JAICP_EMAIL", "JAICP_PASSWORD")
    config = JaicpConfig.from_env()
    suffix = uuid.uuid4().hex[:8]
    async with _public_client(config) as public, _web_client(config) as web:
        project = await public.projects.create(ProjectCreate(name=f"e2e-r2-{suffix}"))
        try:
            short = project.short_name
            await web.envvars.create(
                short, "R2_VAR", Secret("v1"), is_exported=True, auto_apply=False
            )
            item = next(i for i in await web.envvars.list(short) if i.env_var_name == "R2_VAR")
            assert item.exported is True
            assert item.published is False
            assert isinstance(item.env_var_value, Secret)
            assert "v1" not in repr(item)

            await web.envvars.apply(short)
            item = next(i for i in await web.envvars.list(short) if i.env_var_name == "R2_VAR")
            assert item.published is True

            await web.envvars.update(short, "R2_VAR", "v2")
            await web.envvars.apply(short)
            item = next(i for i in await web.envvars.list(short) if i.env_var_name == "R2_VAR")
            assert item.exported is True
            assert item.env_var_value.reveal() == "v2"

            await web.envvars.update(short, "R2_VAR", "v3", is_exported=False, auto_apply=True)
            item = next(i for i in await web.envvars.list(short) if i.env_var_name == "R2_VAR")
            assert item.exported is False
            assert item.published is True

            await web.envvars.delete(short, "R2_VAR", auto_apply=True)
            remaining = await web.envvars.list(short)
            assert all(i.env_var_name != "R2_VAR" for i in remaining)
        finally:
            await public.projects.delete(project.id)


async def test_secrets_e2e() -> None:
    _require("JAICP_BASE_URL", "JAICP_TOKEN", "JAICP_EMAIL", "JAICP_PASSWORD")
    config = JaicpConfig.from_env()
    suffix = uuid.uuid4().hex[:8]
    async with _public_client(config) as public, _web_client(config) as web:
        project = await public.projects.create(ProjectCreate(name=f"e2e-r2-sec-{suffix}"))
        try:
            short = project.short_name
            await web.secrets.create(short, "R2_SECRET", Secret("secret-value-1"))
            items = await web.secrets.list(short)
            assert [item.secret_name for item in items] == ["R2_SECRET"]

            await web.secrets.update(short, "R2_SECRET", "secret-value-2")
            items = await web.secrets.list(short)
            assert items[0].secret_name == "R2_SECRET"  # pragma: allowlist secret

            await web.secrets.delete(short, "R2_SECRET")
            assert await web.secrets.list(short) == []
        finally:
            await public.projects.delete(project.id)


async def test_backup_export_import_e2e() -> None:
    _require("JAICP_BASE_URL", "JAICP_TOKEN", "JAICP_EMAIL", "JAICP_PASSWORD")
    config = JaicpConfig.from_env()
    suffix = uuid.uuid4().hex[:8]
    async with _public_client(config) as public, _web_client(config) as web:
        source = await public.projects.create(ProjectCreate(name=f"e2e-r2-src-{suffix}"))
        target = None
        try:
            await web.envvars.create(
                source.short_name, "R2_EXPORTED", "exp-value", is_exported=True, auto_apply=True
            )
            archive = await web.backup.export_project(source.short_name)
            with zipfile.ZipFile(io.BytesIO(archive)) as zf:
                names = zf.namelist()
                assert "descriptor.json" in names
                assert "project/nlu.json" in names
                assert any(name.startswith("project/src/") for name in names)
                descriptor = json.loads(zf.read("descriptor.json").decode("utf-8"))
            assert descriptor["environmentVariables"]["R2_EXPORTED"] == "exp-value"

            target = await public.projects.create(ProjectCreate(name=f"e2e-r2-dst-{suffix}"))
            await web.backup.import_project(target.short_name, archive, commit=False)
            imported = await web.envvars.list(target.short_name)
            item = next((i for i in imported if i.env_var_name == "R2_EXPORTED"), None)
            assert item is not None
            assert item.exported is True
            assert item.published is True
            imported_archive = await web.backup.export_project(target.short_name)
            with zipfile.ZipFile(io.BytesIO(imported_archive)) as zf:
                imported_names = zf.namelist()
            assert "project/nlu.json" in imported_names
            assert any(name.startswith("project/src/") for name in imported_names)
        finally:
            for project in (target, source):
                if project is not None:
                    with contextlib.suppress(JaicpError):
                        await public.projects.delete(project.id)
