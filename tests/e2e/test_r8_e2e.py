"""E2E-проверки R8: список аккаунтов и переключение активного аккаунта.

Нужны переменные окружения `JAICP_BASE_URL`, `JAICP_EMAIL`, `JAICP_PASSWORD`
(и при необходимости `JAICP_WEB_BASE_URL`, `JAICP_CA_BUNDLE`). Используется
отдельная тестовая учётная запись. Токены, идентификаторы, имена аккаунтов и
сырые ответы не печатаются.
"""

from __future__ import annotations

import contextlib
import os
import ssl
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import pytest

from jaicp_api_client import (
    Account,
    AuthenticationError,
    JaicpConfig,
    JaicpError,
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
    web = WebClient.from_transport(transport)
    try:
        yield web
    finally:
        try:
            if auth.is_authenticated:
                await auth.logout(client)
        finally:
            await client.aclose()


def _expect(condition: bool, message: str) -> None:
    """Проверить условие, не раскрывая значения идентификаторов в выводе."""
    if not condition:
        pytest.fail(message)


def _current(accounts: list[Account]) -> Account:
    current = [account for account in accounts if account.is_current]
    assert current
    return current[0]


async def test_accounts_list_and_switch_e2e() -> None:
    _require("JAICP_BASE_URL", "JAICP_EMAIL", "JAICP_PASSWORD")
    config = JaicpConfig.from_env()
    async with _web_client(config) as web:
        accounts = await web.accounts.list()
        assert accounts
        original = _current(accounts)
        _expect(
            await web.account_id() == original.account_id,
            "Активный аккаунт клиента не совпал с текущим аккаунтом сессии",
        )

        # Повторный выбор текущего аккаунта всегда проверяется реальным запросом.
        switched = await web.accounts.switch(original.account_id)
        assert switched.is_current
        _expect(
            switched.account_id == original.account_id,
            "После выбора текущего аккаунта вернулся другой аккаунт",
        )
        _expect(
            await web.account_id() == original.account_id,
            "После выбора текущего аккаунта изменился accountId клиента",
        )

        # Ветка переключения на другой аккаунт условна: у тестовой учётной
        # записи облака может быть только один доступный аккаунт.
        other = next((item for item in accounts if not item.is_current), None)
        attempted_other_switch = False
        try:
            if other is not None:
                # Восстановление планируется до запроса: исход переключения
                # может быть неопределённым (потерян ответ/ошибка refresh).
                attempted_other_switch = True
                switched = await web.accounts.switch(other.account_id)
                assert switched.is_current
                _expect(
                    switched.account_id == other.account_id,
                    "После переключения вернулся не выбранный аккаунт",
                )
                _expect(
                    await web.account_id() == other.account_id,
                    "После переключения accountId клиента не изменился",
                )
                refreshed = await web.accounts.list()
                _expect(
                    any(
                        item.account_id == other.account_id and item.is_current
                        for item in refreshed
                    ),
                    "В списке после переключения активен не выбранный аккаунт",
                )
        except BaseException:
            if attempted_other_switch:
                with contextlib.suppress(JaicpError):
                    await web.accounts.switch(original.account_id)
            raise
        else:
            if attempted_other_switch:
                restored = await web.accounts.switch(original.account_id)
                assert restored.is_current
                _expect(
                    restored.account_id == original.account_id,
                    "После возврата вернулся не исходный аккаунт",
                )
                _expect(
                    await web.account_id() == original.account_id,
                    "После возврата accountId клиента не совпал с исходным",
                )

        unavailable_id = max(account.account_id for account in accounts) + 1
        with pytest.raises(AuthenticationError):
            await web.accounts.switch(unavailable_id)
        _expect(
            await web.account_id() == original.account_id,
            "Недоступный аккаунт изменил активный accountId",
        )
        after_error = await web.accounts.list()
        _expect(
            _current(after_error).account_id == original.account_id,
            "Недоступный аккаунт изменил активный аккаунт сессии",
        )
