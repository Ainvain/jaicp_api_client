"""E2E-проверки ядра клиента против реального инстанса JAICP.

Тесты пропускаются, если не заданы переменные окружения:
- Bearer-проверки: `JAICP_BASE_URL`, `JAICP_TOKEN`;
- веб-проверки: `JAICP_BASE_URL`, `JAICP_EMAIL`, `JAICP_PASSWORD`.

Для веб-проверок нужна отдельная тестовая учётная запись: сессия привязана
к последнему использованному аккаунту, и выход в `finally` не должен ломать
человеческую сессию.
"""

from __future__ import annotations

import os
import ssl

import httpx
import pytest

from jaicp_api_client import (
    AuthenticationError,
    BearerAuth,
    HttpTransport,
    JaicpConfig,
    WebSessionAuth,
)

pytestmark = pytest.mark.e2e

CHECK_PATH = "/api/accountsadmin/c/authorization/check-authorized"


def _require(*names: str) -> None:
    missing = [name for name in names if not os.environ.get(name)]
    if missing:
        pytest.skip("Не заданы переменные окружения: " + ", ".join(missing))


@pytest.fixture
def config() -> JaicpConfig:
    _require("JAICP_BASE_URL")
    return JaicpConfig.from_env()


async def test_bearer_reads_public_projects(config: JaicpConfig) -> None:
    _require("JAICP_BASE_URL", "JAICP_TOKEN")
    auth = BearerAuth(os.environ["JAICP_TOKEN"])

    async with HttpTransport.from_config(config, contour="public", auth=auth) as transport:
        data = await transport.request_json("GET", "/api/v1/projects")

    assert isinstance(data, dict)


async def test_bearer_is_rejected_by_web_contour(config: JaicpConfig) -> None:
    _require("JAICP_BASE_URL", "JAICP_TOKEN")
    auth = BearerAuth(os.environ["JAICP_TOKEN"])

    async with HttpTransport.from_config(config, contour="web", auth=auth) as transport:
        with pytest.raises(AuthenticationError):
            await transport.request("GET", CHECK_PATH)


async def test_web_session_login_check_and_logout(config: JaicpConfig) -> None:
    _require("JAICP_BASE_URL", "JAICP_EMAIL", "JAICP_PASSWORD")
    auth = WebSessionAuth(os.environ["JAICP_EMAIL"], os.environ["JAICP_PASSWORD"])
    verify: ssl.SSLContext | bool = True
    if config.ca_bundle is not None:
        verify = ssl.create_default_context(cafile=str(config.ca_bundle))
    base_url = config.web_base_url or config.base_url
    timeout = httpx.Timeout(
        config.read_timeout,
        connect=config.connect_timeout,
        write=config.write_timeout,
        pool=config.pool_timeout,
    )

    async with httpx.AsyncClient(
        base_url=base_url,
        timeout=timeout,
        verify=verify,
        proxy=config.proxy,
        follow_redirects=False,
    ) as client:
        try:
            await auth.ensure_session(client)
            cookie_names = {cookie.name for cookie in client.cookies.jar}
            assert "XSRF-TOKEN" in cookie_names

            transport = HttpTransport.from_config(
                config,
                contour="web",
                auth=auth,
                default_headers={"Product": "botadmin"},
                client=client,
            )
            response = await transport.request("GET", CHECK_PATH)
            assert response.status_code == 200
        finally:
            if auth.is_authenticated:
                await auth.logout(client)
