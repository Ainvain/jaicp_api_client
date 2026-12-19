"""Тесты резолвера accountId веб-контура."""

from __future__ import annotations

import asyncio
from collections.abc import Callable

import httpx
import pytest

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import ConfigurationError, ModelDecodeError, ServerError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.web.account import AccountResolver

BASE = "https://jaicp.example"
CHECK_PATH = "/api/accountsadmin/c/authorization/check-authorized"


def _resolver(
    handler: Callable[[httpx.Request], object],
    *,
    account_id: int | None = None,
) -> AccountResolver:
    client = httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler))  # type: ignore[arg-type]
    config = JaicpConfig(base_url=BASE, max_retries=0)
    transport = HttpTransport(base_url=BASE, config=config, client=client)
    return AccountResolver(transport, account_id=account_id)


def _authorized(account_id: int = 1001) -> httpx.Response:
    return httpx.Response(
        200,
        json={"userData": {"accountId": account_id, "accounts": [{"accountId": account_id}]}},
    )


async def test_resolve_fetches_once_and_caches() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        assert request.url.path == CHECK_PATH
        return _authorized()

    resolver = _resolver(handler)
    assert await resolver.resolve() == 1001
    assert await resolver.resolve() == 1001
    assert calls == 1


async def test_explicit_account_id_skips_request() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    resolver = _resolver(handler, account_id=777)

    assert await resolver.resolve() == 777


@pytest.mark.parametrize("account_id", [0, -1])
def test_rejects_non_positive_explicit_account_id(account_id: int) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    with pytest.raises(ConfigurationError):
        _resolver(handler, account_id=account_id)


async def test_concurrent_resolves_issue_single_request() -> None:
    calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.01)
        return _authorized(1001)

    resolver = _resolver(handler)  # type: ignore[arg-type]
    results = await asyncio.gather(resolver.resolve(), resolver.resolve(), resolver.resolve())

    assert results == [1001, 1001, 1001]
    assert calls == 1


async def test_error_is_not_cached_and_can_be_retried() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(500, json={"error": "x"})
        return _authorized()

    resolver = _resolver(handler)

    with pytest.raises(ServerError):
        await resolver.resolve()
    assert await resolver.resolve() == 1001
    assert calls == 2


async def test_missing_account_id_reports_model_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"userData": {}})

    resolver = _resolver(handler)

    with pytest.raises(ModelDecodeError) as exc_info:
        await resolver.resolve()

    assert exc_info.value.model == "AuthorizedSession"
    assert exc_info.value.field_path == "userData.accountId"


async def test_session_returns_parsed_accounts_and_force_refreshes() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        assert request.url.path == CHECK_PATH
        return _authorized(1001 + calls)

    resolver = _resolver(handler)

    session = await resolver._session()
    assert session.user_data.account_id == 1002
    assert [account.account_id for account in session.user_data.accounts] == [1002]
    assert await resolver._session() is session
    assert calls == 1

    refreshed = await resolver._session(force=True)
    assert refreshed.user_data.account_id == 1003
    assert calls == 2
    assert await resolver.resolve() == 1003


async def test_invalidate_forces_next_resolve_to_refetch() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return _authorized(1000 + calls)

    resolver = _resolver(handler)
    assert await resolver.resolve() == 1001
    resolver._invalidate()
    assert await resolver.resolve() == 1002
    assert calls == 2


async def test_invalidated_error_is_not_cached() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return _authorized(1001)
        if calls == 2:
            return httpx.Response(500, json={"error": "x"})
        return _authorized(2002)

    resolver = _resolver(handler)
    assert await resolver.resolve() == 1001
    resolver._invalidate()
    with pytest.raises(ServerError):
        await resolver.resolve()
    assert await resolver.resolve() == 2002
    assert calls == 3


async def test_invalidate_during_inflight_resolve_does_not_cache_stale_session() -> None:
    started = asyncio.Event()
    proceed = asyncio.Event()
    calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            started.set()
            await proceed.wait()
            return _authorized(1001)
        return _authorized(2002)

    resolver = _resolver(handler)  # type: ignore[arg-type]
    task = asyncio.create_task(resolver.resolve())
    await started.wait()
    resolver._invalidate()
    proceed.set()

    assert await task == 1001
    assert await resolver.resolve() == 2002
    assert calls == 2


async def test_explicit_resolver_reports_explicit_and_can_fetch_session() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return _authorized(1001)

    resolver = _resolver(handler, account_id=777)

    assert resolver._is_explicit is True
    assert await resolver.resolve() == 777
    assert calls == 0
    session = await resolver._session()
    assert session.user_data.account_id == 1001
    assert calls == 1
    assert await resolver.resolve() == 777


@pytest.mark.parametrize("account_id", [True, False])
def test_rejects_bool_explicit_account_id(account_id: bool) -> None:
    with pytest.raises(ConfigurationError):
        _resolver(lambda request: _authorized(), account_id=account_id)
