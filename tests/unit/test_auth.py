"""Проверки объектов авторизации."""

import asyncio
import json

import httpx
import pytest

from jaicp_api_client.errors import (
    ApiError,
    AuthenticationError,
    ConfigurationError,
    NotFoundError,
    RateLimitError,
    ServerError,
    TransportError,
)
from jaicp_api_client.http.auth import Auth, BearerAuth, WebSessionAuth

TOKEN = "bearer-secret-token"
EMAIL = "bot@example.test"
WEB_PASS = "web-session-secret"
BASE = "https://jaicp.example"
LOGIN_PATH = "/api/accountsadmin/public/authorization/login"
LOGOUT_PATH = "/api/accountsadmin/c/authorization/logout"


def _request(method: str = "GET") -> httpx.Request:
    return httpx.Request(method, f"{BASE}/api/v1/projects")


def _client(handler: object, *, base_url: str = BASE) -> httpx.AsyncClient:
    transport = httpx.MockTransport(handler)  # type: ignore[arg-type]
    return httpx.AsyncClient(transport=transport, base_url=base_url)


# --- BearerAuth ---


async def test_bearer_auth_sets_authorization_header() -> None:
    auth = BearerAuth(TOKEN)
    request = _request()

    auth.apply(request)

    assert request.headers["Authorization"] == f"Bearer {TOKEN}"


async def test_bearer_auth_has_no_session() -> None:
    auth = BearerAuth(TOKEN)

    async with _client(lambda request: httpx.Response(200)) as client:
        assert isinstance(auth, Auth)
        assert await auth.ensure_session(client) is None
        assert await auth.refresh(client, generation=None) is False


def test_bearer_auth_rejects_empty_token() -> None:
    with pytest.raises(ConfigurationError):
        BearerAuth("")


def test_bearer_auth_repr_hides_token() -> None:
    assert TOKEN not in repr(BearerAuth(TOKEN))


# --- WebSessionAuth ---


def test_web_auth_rejects_empty_credentials() -> None:
    with pytest.raises(ConfigurationError):
        WebSessionAuth("", WEB_PASS)
    with pytest.raises(ConfigurationError):
        WebSessionAuth(EMAIL, "")


def test_web_auth_repr_hides_credentials() -> None:
    text = repr(WebSessionAuth(EMAIL, WEB_PASS))

    assert EMAIL not in text
    assert WEB_PASS not in text


async def test_web_auth_login_is_lazy_and_sets_cookies() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(
            200,
            headers=[
                ("set-cookie", "XSRF-TOKEN=xsrf-1; Path=/"),
                ("set-cookie", "SESSION=sess-1; Path=/"),
            ],
        )

    auth = WebSessionAuth(EMAIL, WEB_PASS)
    async with _client(handler) as client:
        assert auth.is_authenticated is False
        assert calls == []

        generation = await auth.ensure_session(client)
        again = await auth.ensure_session(client)

        assert auth.is_authenticated is True
        assert generation == 1
        assert again == 1
        assert len(calls) == 1
        assert str(calls[0].url) == f"{BASE}{LOGIN_PATH}"
        assert calls[0].method == "POST"
        assert json.loads(calls[0].content) == {"email": EMAIL, "password": WEB_PASS}
        assert client.cookies.get("XSRF-TOKEN") == "xsrf-1"


async def test_web_auth_concurrent_login_runs_once() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, headers={"set-cookie": "XSRF-TOKEN=x; Path=/"})

    auth = WebSessionAuth(EMAIL, WEB_PASS)
    async with _client(handler) as client:
        results = await asyncio.gather(
            auth.ensure_session(client),
            auth.ensure_session(client),
            auth.ensure_session(client),
        )

    assert results == [1, 1, 1]
    assert len(calls) == 1


async def test_web_auth_apply_sets_xsrf_for_unsafe_methods_only() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"set-cookie": "XSRF-TOKEN=xsrf-1; Path=/"})

    auth = WebSessionAuth(EMAIL, WEB_PASS)
    async with _client(handler) as client:
        await auth.ensure_session(client)

    post = _request("POST")
    get = _request("GET")
    auth.apply(post)
    auth.apply(get)

    assert post.headers["x-xsrf-token"] == "xsrf-1"
    assert "x-xsrf-token" not in get.headers


async def test_web_auth_apply_without_xsrf_cookie_adds_no_header() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"set-cookie": "SESSION=sess-1; Path=/"})

    auth = WebSessionAuth(EMAIL, WEB_PASS)
    async with _client(handler) as client:
        await auth.ensure_session(client)

    post = _request("POST")
    auth.apply(post)

    assert "x-xsrf-token" not in post.headers


async def test_web_auth_login_maps_http_errors() -> None:
    async def run(status: int, expected: type[Exception]) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(status, content=b"error")

        auth = WebSessionAuth(EMAIL, WEB_PASS)
        async with _client(handler) as client:
            with pytest.raises(expected) as info:
                await auth.ensure_session(client)
        assert isinstance(info.value, ApiError)
        assert info.value.status_code == status

    await run(401, AuthenticationError)
    await run(403, AuthenticationError)
    await run(404, NotFoundError)
    await run(429, RateLimitError)
    await run(500, ServerError)
    await run(400, ApiError)


async def test_web_auth_login_maps_network_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom", request=request)

    auth = WebSessionAuth(EMAIL, WEB_PASS)
    async with _client(handler) as client:
        with pytest.raises(TransportError):
            await auth.ensure_session(client)
    assert auth.is_authenticated is False


async def test_web_auth_requires_client_base_url() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200)

    auth = WebSessionAuth(EMAIL, WEB_PASS)
    async with _client(handler, base_url="") as client:
        with pytest.raises(ConfigurationError):
            await auth.ensure_session(client)


async def test_web_auth_refresh_relogins_and_bumps_generation() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, headers={"set-cookie": "XSRF-TOKEN=x; Path=/"})

    auth = WebSessionAuth(EMAIL, WEB_PASS)
    async with _client(handler) as client:
        generation = await auth.ensure_session(client)
        refreshed = await auth.refresh(client, generation=generation)

    assert refreshed is True
    assert generation == 1
    assert len(calls) == 2


async def test_web_auth_refresh_with_stale_generation_skips_login() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, headers={"set-cookie": "XSRF-TOKEN=x; Path=/"})

    auth = WebSessionAuth(EMAIL, WEB_PASS)
    async with _client(handler) as client:
        generation = await auth.ensure_session(client)
        assert await auth.refresh(client, generation=generation) is True
        # Второй запрос с тем же (устаревшим) поколением не должен логиниться снова.
        assert await auth.refresh(client, generation=generation) is True

    assert len(calls) == 2


async def test_web_auth_concurrent_refresh_logs_in_once() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, headers={"set-cookie": "XSRF-TOKEN=x; Path=/"})

    auth = WebSessionAuth(EMAIL, WEB_PASS)
    async with _client(handler) as client:
        generation = await auth.ensure_session(client)
        results = await asyncio.gather(
            auth.refresh(client, generation=generation),
            auth.refresh(client, generation=generation),
            auth.refresh(client, generation=generation),
        )

    assert results == [True, True, True]
    # Один первичный логин и ровно один перелогин.
    assert len(calls) == 2


async def test_web_auth_logout_posts_xsrf_and_clears_state_and_host_cookies() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == LOGIN_PATH:
            return httpx.Response(200, headers={"set-cookie": "XSRF-TOKEN=xsrf-1; Path=/"})
        calls.append(request)
        return httpx.Response(204)

    auth = WebSessionAuth(EMAIL, WEB_PASS)
    async with _client(handler) as client:
        await auth.ensure_session(client)
        client.cookies.set("SESSION", "sess-1", domain="jaicp.example")
        client.cookies.set("FOREIGN", "foreign-1", domain="other.example")

        await auth.logout(client)

        assert auth.is_authenticated is False
        assert len(calls) == 1
        assert str(calls[0].url) == f"{BASE}{LOGOUT_PATH}"
        assert calls[0].method == "POST"
        assert calls[0].headers["x-xsrf-token"] == "xsrf-1"
        assert client.cookies.get("XSRF-TOKEN") is None
        assert client.cookies.get("SESSION", domain="jaicp.example") is None
        assert client.cookies.get("FOREIGN", domain="other.example") == "foreign-1"


async def test_web_auth_invalid_login_path_maps_to_configuration_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200)

    auth = WebSessionAuth(EMAIL, WEB_PASS, login_path="/bad\x00path")
    async with _client(handler) as client:
        with pytest.raises(ConfigurationError):
            await auth.ensure_session(client)


async def test_web_auth_ignores_foreign_xsrf_cookie() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"set-cookie": "XSRF-TOKEN=own; Path=/"})

    auth = WebSessionAuth(EMAIL, WEB_PASS)
    async with _client(handler) as client:
        client.cookies.set("XSRF-TOKEN", "foreign", domain="other.example")
        await auth.ensure_session(client)
        post = _request("POST")
        auth.apply(post)

    assert post.headers["x-xsrf-token"] == "own"


async def test_web_auth_login_without_xsrf_ignores_foreign_cookie() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"set-cookie": "SESSION=sess-1; Path=/"})

    auth = WebSessionAuth(EMAIL, WEB_PASS)
    async with _client(handler) as client:
        client.cookies.set("XSRF-TOKEN", "foreign", domain="other.example")
        await auth.ensure_session(client)
        post = _request("POST")
        auth.apply(post)

    assert "x-xsrf-token" not in post.headers


async def test_web_auth_picks_up_rotated_xsrf_cookie() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"set-cookie": "XSRF-TOKEN=xsrf-1; Path=/"})

    auth = WebSessionAuth(EMAIL, WEB_PASS)
    async with _client(handler) as client:
        await auth.ensure_session(client)
        client.cookies.set("XSRF-TOKEN", "xsrf-2", domain="jaicp.example")
        await auth.ensure_session(client)
        post = _request("POST")
        auth.apply(post)

    assert post.headers["x-xsrf-token"] == "xsrf-2"


async def test_web_auth_refresh_returns_incremented_generation() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, headers={"set-cookie": "XSRF-TOKEN=x; Path=/"})

    auth = WebSessionAuth(EMAIL, WEB_PASS)
    async with _client(handler) as client:
        first = await auth.ensure_session(client)
        await auth.refresh(client, generation=first)
        second = await auth.ensure_session(client)

    assert first == 1
    assert second == 2


async def test_web_auth_logout_maps_http_error_and_clears_state() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == LOGIN_PATH:
            return httpx.Response(200, headers={"set-cookie": "XSRF-TOKEN=x; Path=/"})
        return httpx.Response(500)

    auth = WebSessionAuth(EMAIL, WEB_PASS)
    async with _client(handler) as client:
        await auth.ensure_session(client)
        with pytest.raises(ServerError):
            await auth.logout(client)

    assert auth.is_authenticated is False


async def test_web_auth_logout_maps_network_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == LOGIN_PATH:
            return httpx.Response(200, headers={"set-cookie": "XSRF-TOKEN=x; Path=/"})
        raise httpx.ConnectError("boom", request=request)

    auth = WebSessionAuth(EMAIL, WEB_PASS)
    async with _client(handler) as client:
        await auth.ensure_session(client)
        with pytest.raises(TransportError):
            await auth.logout(client)

    assert auth.is_authenticated is False


async def test_web_auth_apply_reads_xsrf_from_request_cookie_header_for_path_scoped_cookie() -> (
    None
):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == LOGIN_PATH:
            return httpx.Response(200, headers={"set-cookie": "SESSION=sess-1; Path=/"})
        return httpx.Response(200)

    auth = WebSessionAuth(EMAIL, WEB_PASS)
    async with _client(handler) as client:
        # Cookie приходит с конкретным Path, отличным от base_url.path = "/".
        await auth.ensure_session(client)
        client.cookies.set("XSRF-TOKEN", "path-scoped", path="/api")
        request = client.build_request("POST", f"{BASE}/api/accountsadmin/action")
        auth.apply(request)

    assert request.headers["x-xsrf-token"] == "path-scoped"


async def test_web_auth_apply_reads_xsrf_from_request_cookie_header_without_stored_token() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"set-cookie": "SESSION=sess-1; Path=/"})

    auth = WebSessionAuth(EMAIL, WEB_PASS)
    async with _client(handler) as client:
        await auth.ensure_session(client)
        client.cookies.set("XSRF-TOKEN", "late", path="/api/accountsadmin")
        request = client.build_request("POST", f"{BASE}/api/accountsadmin/action")
        auth.apply(request)

    assert request.headers["x-xsrf-token"] == "late"


def test_bearer_auth_strips_token() -> None:
    auth = BearerAuth(" token-value\r\n ")
    request = _request()

    auth.apply(request)

    assert request.headers["Authorization"] == "Bearer token-value"


@pytest.mark.parametrize("token", ["  ", "\r\n", "\t"])
def test_bearer_auth_rejects_blank_token(token: str) -> None:
    with pytest.raises(ConfigurationError):
        BearerAuth(token)


async def test_web_auth_strips_credentials() -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, headers={"set-cookie": "XSRF-TOKEN=x; Path=/"})

    auth = WebSessionAuth(f" {EMAIL}\r\n", f" {WEB_PASS} ")
    async with _client(handler) as client:
        await auth.ensure_session(client)

    assert json.loads(captured[0].content) == {"email": EMAIL, "password": WEB_PASS}


@pytest.mark.parametrize(("email", "password"), [("  ", WEB_PASS), (EMAIL, "\r\n"), ("\t", "\t")])
def test_web_auth_rejects_blank_credentials(email: str, password: str) -> None:
    with pytest.raises(ConfigurationError):
        WebSessionAuth(email, password)
