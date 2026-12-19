"""Тесты сервиса выбора аккаунта веб-контура."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable

import httpx
import pytest

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import (
    AccountSwitchError,
    AuthenticationError,
    ConfigurationError,
    ModelDecodeError,
    ServerError,
    TransportError,
)
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.web.account import AccountResolver
from jaicp_api_client.web.accounts import AccountService

BASE = "https://jaicp.example"
CHECK_PATH = "/api/accountsadmin/c/authorization/check-authorized"
SELECT_PATH = "/api/accountsadmin/c/authorization/select-account"


def _transport(handler: Callable[[httpx.Request], object]) -> HttpTransport:
    client = httpx.AsyncClient(
        base_url=BASE,
        transport=httpx.MockTransport(handler),  # type: ignore[arg-type]
    )
    config = JaicpConfig(base_url=BASE, max_retries=0)
    return HttpTransport(
        base_url=BASE,
        config=config,
        client=client,
        default_headers={"Product": "botadmin"},
    )


def _session_payload(active_id: int, account_ids: list[int] | None) -> dict[str, object]:
    if account_ids is None:
        accounts: object = None
    else:
        accounts = [
            {"accountId": account_id, "accountShortName": f"account-{account_id}"}
            for account_id in account_ids
        ]
    return {"userData": {"accountId": active_id, "accounts": accounts}}


def _service(
    handler: Callable[[httpx.Request], object],
    *,
    account_id: int | None = None,
    product: str = "jaicp",
) -> tuple[AccountService, AccountResolver]:
    transport = _transport(handler)
    resolver = AccountResolver(transport, account_id=account_id)
    return AccountService(transport, resolver, product=product), resolver


async def test_list_marks_current_and_preserves_order() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_session_payload(1002, [1001, 1002, 1003]))

    service, _ = _service(handler)
    accounts = await service.list()

    assert [account.account_id for account in accounts] == [1001, 1002, 1003]
    assert [account.is_current for account in accounts] == [False, True, False]
    assert seen[0].method == "GET"
    assert seen[0].url.path == CHECK_PATH
    assert seen[0].headers["Product"] == "botadmin"


async def test_list_marks_all_duplicate_current_accounts() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_session_payload(1002, [1002, 1001, 1002]))

    service, _ = _service(handler)
    accounts = await service.list()

    assert [(account.account_id, account.is_current) for account in accounts] == [
        (1002, True),
        (1001, False),
        (1002, True),
    ]


@pytest.mark.parametrize("account_ids", [None, []])
async def test_list_synthesizes_current_when_accounts_missing(
    account_ids: list[int] | None,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_session_payload(1001, account_ids))

    service, _ = _service(handler)
    accounts = await service.list()

    assert len(accounts) == 1
    assert accounts[0].account_id == 1001
    assert accounts[0].is_current is True


async def test_list_appends_current_when_absent_from_accounts() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_session_payload(1003, [1001, 1002]))

    service, _ = _service(handler)
    accounts = await service.list()

    assert [account.account_id for account in accounts] == [1001, 1002, 1003]
    assert [account.is_current for account in accounts] == [False, False, True]


@pytest.mark.parametrize("product", [123, None, "", "   ", " jaicp", "jaicp ", "jai cp", "jaicp\n"])
def test_init_rejects_invalid_product(product: object) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    with pytest.raises(ConfigurationError):
        _service(handler, product=product)  # type: ignore[arg-type]


async def test_list_refreshes_resolver_cache() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        active = 1001 if calls == 1 else 1002
        return httpx.Response(200, json=_session_payload(active, [1001, 1002]))

    service, resolver = _service(handler)
    assert await resolver.resolve() == 1001

    accounts = await service.list()
    assert [account.account_id for account in accounts if account.is_current] == [1002]
    assert await resolver.resolve() == 1002
    assert calls == 2


async def test_list_with_explicit_account_marks_session_current_and_keeps_override() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_session_payload(1001, [1001, 1002]))

    service, resolver = _service(handler, account_id=777)
    accounts = await service.list()

    assert [account.account_id for account in accounts if account.is_current] == [1001]
    assert await resolver.resolve() == 777


async def test_list_error_does_not_populate_resolver_cache() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(500, json={"error": "x"})
        return httpx.Response(200, json=_session_payload(1001, [1001]))

    service, resolver = _service(handler)

    with pytest.raises(ServerError):
        await service.list()

    assert await resolver.resolve() == 1001
    assert calls == 2


@pytest.mark.parametrize("active_id", [True, 0])
async def test_list_rejects_invalid_session_account_id(active_id: object) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"userData": {"accountId": active_id, "accounts": []}},
        )

    service, _ = _service(handler)

    with pytest.raises(ModelDecodeError) as exc_info:
        await service.list()

    assert exc_info.value.field_path == "userData.accountId"


async def test_switch_validation_rejects_bad_args_before_request() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_session_payload(1001, [1001]))

    service, _ = _service(handler)

    for bad_id in (True, False, 0, -1, "2002"):
        with pytest.raises(ConfigurationError):
            await service.switch(bad_id)  # type: ignore[arg-type]
    with pytest.raises(ConfigurationError):
        await service.switch(2002, product=" jaicp")
    with pytest.raises(ConfigurationError):
        await service.switch(2002, product="")
    assert seen == []


async def test_switch_posts_account_and_returns_new_active() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path == SELECT_PATH:
            return httpx.Response(200)
        return httpx.Response(200, json=_session_payload(2002, [1001, 2002]))

    service, resolver = _service(handler)
    switched = await service.switch(2002)

    assert switched.account_id == 2002
    assert switched.is_current is True
    assert repr(switched) == "Account(is_current=True)"
    assert [request.method for request in seen] == ["POST", "GET"]
    assert seen[0].url.path == SELECT_PATH
    assert json.loads(seen[0].content) == {"accountId": 2002, "product": "jaicp"}
    assert seen[0].headers["Product"] == "botadmin"
    assert seen[1].url.path == CHECK_PATH
    assert await resolver.resolve() == 2002


async def test_switch_overrides_product_per_call() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path == SELECT_PATH:
            return httpx.Response(200)
        return httpx.Response(200, json=_session_payload(2002, [2002]))

    service, _ = _service(handler)
    await service.switch(2002, product="other-product")

    assert json.loads(seen[0].content) == {"accountId": 2002, "product": "other-product"}


async def test_switch_rejected_when_explicit_account_id_is_set() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_session_payload(1001, [1001]))

    service, _ = _service(handler, account_id=777)

    with pytest.raises(ConfigurationError):
        await service.switch(1001)
    assert seen == []


async def test_switch_forbidden_keeps_cache_and_skips_refresh() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path == SELECT_PATH:
            return httpx.Response(403, json={"error": "accountsadmin.user.access.forbidden"})
        return httpx.Response(200, json=_session_payload(1001, [1001, 2002]))

    service, resolver = _service(handler)
    assert await resolver.resolve() == 1001
    seen.clear()

    with pytest.raises(AuthenticationError):
        await service.switch(2002)

    assert [request.method for request in seen] == ["POST"]
    assert await resolver.resolve() == 1001
    assert len(seen) == 1


async def test_switch_server_error_invalidates_cache() -> None:
    seen: list[httpx.Request] = []
    get_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal get_calls
        seen.append(request)
        if request.url.path == SELECT_PATH:
            return httpx.Response(500, json={"error": "x"})
        get_calls += 1
        active = 1001 if get_calls == 1 else 2002
        return httpx.Response(200, json=_session_payload(active, [1001, 2002]))

    service, resolver = _service(handler)
    assert await resolver.resolve() == 1001

    with pytest.raises(ServerError):
        await service.switch(2002)

    assert await resolver.resolve() == 2002
    assert get_calls == 2


async def test_switch_transport_error_invalidates_cache() -> None:
    get_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal get_calls
        if request.url.path == SELECT_PATH:
            raise httpx.ConnectError("network down", request=request)
        get_calls += 1
        active = 1001 if get_calls == 1 else 2002
        return httpx.Response(200, json=_session_payload(active, [1001, 2002]))

    service, resolver = _service(handler)
    assert await resolver.resolve() == 1001

    with pytest.raises(TransportError):
        await service.switch(2002)

    assert await resolver.resolve() == 2002
    assert get_calls == 2


async def test_switch_refresh_error_leaves_cache_empty() -> None:
    get_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal get_calls
        if request.url.path == SELECT_PATH:
            return httpx.Response(200)
        get_calls += 1
        if get_calls == 1:
            return httpx.Response(200, json=_session_payload(1001, [1001, 2002]))
        if get_calls == 2:
            return httpx.Response(500, json={"error": "x"})
        return httpx.Response(200, json=_session_payload(2002, [1001, 2002]))

    service, resolver = _service(handler)
    assert await resolver.resolve() == 1001

    with pytest.raises(ServerError):
        await service.switch(2002)

    assert await resolver.resolve() == 2002
    assert get_calls == 3


async def test_switch_mismatch_raises_error_and_caches_actual_account() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == SELECT_PATH:
            return httpx.Response(200)
        return httpx.Response(200, json=_session_payload(1001, [1001, 2002]))

    service, resolver = _service(handler)

    with pytest.raises(AccountSwitchError) as exc_info:
        await service.switch(2002)

    error = exc_info.value
    assert error.requested_account_id == 2002
    assert error.actual_account_id == 1001
    assert "2002" not in str(error)
    assert "1001" not in str(error)
    assert "2002" not in repr(error)
    assert "1001" not in repr(error)
    assert await resolver.resolve() == 1001


async def test_switch_synthesizes_active_when_absent_from_accounts() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == SELECT_PATH:
            return httpx.Response(200)
        return httpx.Response(200, json=_session_payload(2002, [1001]))

    service, _ = _service(handler)
    switched = await service.switch(2002)

    assert switched.account_id == 2002
    assert switched.is_current is True


async def test_account_operations_are_serialized() -> None:
    active_requests = 0
    max_active_requests = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal active_requests, max_active_requests
        active_requests += 1
        max_active_requests = max(max_active_requests, active_requests)
        await asyncio.sleep(0.01)
        active_requests -= 1
        if request.url.path == SELECT_PATH:
            return httpx.Response(200)
        return httpx.Response(200, json=_session_payload(1001, [1001]))

    service, _ = _service(handler)  # type: ignore[arg-type]
    results = await asyncio.gather(service.list(), service.switch(1001), service.list())

    assert [account.account_id for account in results[0]] == [1001]
    assert results[1].account_id == 1001
    assert results[1].is_current is True
    assert [account.account_id for account in results[2]] == [1001]
    assert max_active_requests == 1


async def test_account_operation_error_releases_lock() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == SELECT_PATH:
            return httpx.Response(500, json={"error": "x"})
        return httpx.Response(200, json=_session_payload(1001, [1001]))

    service, _ = _service(handler)

    with pytest.raises(ServerError):
        await service.switch(1001)

    accounts = await asyncio.wait_for(service.list(), timeout=1.0)
    assert [account.account_id for account in accounts] == [1001]


async def test_switch_cancelled_invalidates_cache_and_propagates() -> None:
    post_started = asyncio.Event()
    get_calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal get_calls
        if request.url.path == SELECT_PATH:
            post_started.set()
            await asyncio.sleep(10)
            return httpx.Response(200)
        get_calls += 1
        active = 1001 if get_calls == 1 else 2002
        return httpx.Response(200, json=_session_payload(active, [1001, 2002]))

    service, resolver = _service(handler)  # type: ignore[arg-type]
    assert await resolver.resolve() == 1001

    task = asyncio.create_task(service.switch(2002))
    await asyncio.wait_for(post_started.wait(), timeout=1.0)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert await resolver.resolve() == 2002
    assert get_calls == 2
