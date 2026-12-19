"""Проверки HttpTransport (базовый режим: запросы, заголовки, JSON, клиент)."""

import logging
import ssl
from pathlib import Path

import httpx
import pytest

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import (
    AuthenticationError,
    ConfigurationError,
    NotFoundError,
    ResponseDecodeError,
    ServerError,
    TransportError,
)
from jaicp_api_client.http.auth import Auth, BearerAuth, WebSessionAuth
from jaicp_api_client.http.transport import HttpTransport

BASE = "https://jaicp.example"
TOKEN = "bearer-secret-token"
EMAIL = "tester@example.test"
WEB_PASS = "web-session-secret"


def _config(**kwargs: object) -> JaicpConfig:
    return JaicpConfig(base_url=BASE, **kwargs)  # type: ignore[arg-type]


def _ext_client(handler: object, *, base_url: str = BASE) -> httpx.AsyncClient:
    transport = httpx.MockTransport(handler)  # type: ignore[arg-type]
    return httpx.AsyncClient(transport=transport, base_url=base_url)


def _transport(handler: object, **kwargs: object) -> tuple[HttpTransport, httpx.AsyncClient]:
    client = _ext_client(handler)
    transport = HttpTransport(
        base_url=BASE,
        config=kwargs.pop("config", _config()),  # type: ignore[arg-type]
        client=client,
        **kwargs,  # type: ignore[arg-type]
    )
    return transport, client


async def test_from_config_resolves_contours() -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(200)

    config = JaicpConfig(
        base_url="https://public.example",
        web_base_url="https://web.example",
        chat_base_url="https://chat.example",
    )
    for contour, expected in [
        ("public", "https://public.example/api/v1/x"),
        ("web", "https://web.example/api/v1/x"),
        ("chat", "https://chat.example/api/v1/x"),
    ]:
        async with _ext_client(handler, base_url=expected) as client:
            transport = HttpTransport.from_config(config, contour=contour, client=client)  # type: ignore[arg-type]
            await transport.request("GET", "/api/v1/x")
    assert seen == [
        "https://public.example/api/v1/x",
        "https://web.example/api/v1/x",
        "https://chat.example/api/v1/x",
    ]


async def test_from_config_web_falls_back_to_base_url() -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(200)

    config = JaicpConfig(base_url="https://public.example")
    async with _ext_client(handler, base_url="https://public.example") as client:
        transport = HttpTransport.from_config(config, contour="web", client=client)
        await transport.request("GET", "/restapi/x")

    assert seen == ["https://public.example/restapi/x"]


def test_from_config_chat_requires_chat_base_url() -> None:
    with pytest.raises(ConfigurationError):
        HttpTransport.from_config(_config(), contour="chat")


async def test_explicit_base_url_wins_over_config() -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(200)

    config = JaicpConfig(base_url="https://config.example")
    async with _ext_client(handler, base_url="https://explicit.example") as client:
        transport = HttpTransport(base_url="https://explicit.example", config=config, client=client)
        await transport.request("GET", "/ping")

    assert seen == ["https://explicit.example/ping"]


async def test_rejects_bad_path_and_timeout() -> None:
    transport, client = _transport(lambda request: httpx.Response(200))
    async with client:
        with pytest.raises(ConfigurationError):
            await transport.request("GET", "no-slash")
        with pytest.raises(ConfigurationError):
            await transport.request("GET", "/x", timeout=0)


async def test_method_is_uppercased_and_headers_merged() -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200)

    transport, client = _transport(
        handler, default_headers={"X-Default": "d", "X-Override": "default"}
    )
    async with client:
        await transport.request(
            "get",
            "/api/v1/projects",
            headers={"X-Override": "request", "X-Req": "r"},
        )

    assert captured[0].method == "GET"
    assert captured[0].headers["X-Default"] == "d"
    assert captured[0].headers["X-Override"] == "request"
    assert captured[0].headers["X-Req"] == "r"
    assert captured[0].headers["Accept"] == "application/json"
    assert captured[0].headers["User-Agent"].startswith("jaicp-api-client/")


async def test_bearer_auth_header_is_applied() -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200)

    transport, client = _transport(handler, auth=BearerAuth(TOKEN))
    async with client:
        await transport.request("GET", "/api/v1/projects")

    assert captured[0].headers["Authorization"] == f"Bearer {TOKEN}"


async def test_web_session_login_cookie_lands_in_first_request() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if request.url.path.endswith("/authorization/login"):
            return httpx.Response(200, headers={"set-cookie": "SESSION=sess-1; Path=/"})
        return httpx.Response(200)

    auth = WebSessionAuth(EMAIL, WEB_PASS)
    transport, client = _transport(handler, auth=auth)
    async with client:
        await transport.request("GET", "/api/editorbe/x")

    assert len(calls) == 2
    assert calls[0].url.path.endswith("/authorization/login")
    assert "SESSION=sess-1" in calls[1].headers["Cookie"]


async def test_own_client_receives_config_options(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    import certifi

    ca = tmp_path / "ca.pem"
    ca.write_text(Path(certifi.where()).read_text())
    captured: dict[str, object] = {}
    real_client = httpx.AsyncClient

    def fake_client(**kwargs: object) -> httpx.AsyncClient:
        captured.update(kwargs)
        return real_client(transport=httpx.MockTransport(lambda request: httpx.Response(200)))

    monkeypatch.setattr("jaicp_api_client.http.transport.httpx.AsyncClient", fake_client)
    config = JaicpConfig(
        base_url=BASE,
        ca_bundle=ca,
        proxy="http://proxy.example:8080",
        connect_timeout=1.0,
        read_timeout=2.0,
        write_timeout=3.0,
        pool_timeout=4.0,
    )
    transport = HttpTransport(base_url=BASE, config=config)
    try:
        assert captured["base_url"] == BASE
        assert isinstance(captured["verify"], ssl.SSLContext)
        assert captured["proxy"] == "http://proxy.example:8080"
        assert captured["trust_env"] is True
        assert captured["follow_redirects"] is False
        assert captured["timeout"] == httpx.Timeout(2.0, connect=1.0, write=3.0, pool=4.0)
    finally:
        await transport.aclose()


async def test_external_client_is_not_closed() -> None:
    _, client = _transport(lambda request: httpx.Response(200))
    async with client:
        transport = HttpTransport(base_url=BASE, config=_config(), client=client)
        await transport.aclose()
        assert client.is_closed is False


async def test_own_client_closes_on_context_exit(monkeypatch: pytest.MonkeyPatch) -> None:
    created: list[httpx.AsyncClient] = []
    real_client = httpx.AsyncClient

    def fake_client(**kwargs: object) -> httpx.AsyncClient:
        client = real_client(transport=httpx.MockTransport(lambda request: httpx.Response(200)))
        created.append(client)
        return client

    monkeypatch.setattr("jaicp_api_client.http.transport.httpx.AsyncClient", fake_client)
    async with HttpTransport(base_url=BASE, config=_config()):
        pass
    assert created[0].is_closed is True


async def test_request_json_returns_parsed_json() -> None:
    transport, client = _transport(
        lambda request: httpx.Response(200, json={"projects": [{"id": 1}]})
    )
    async with client:
        data = await transport.request_json("GET", "/api/v1/projects")

    assert data == {"projects": [{"id": 1}]}


async def test_request_json_returns_none_for_204_and_empty_body() -> None:
    transport, client = _transport(lambda request: httpx.Response(204))
    async with client:
        assert await transport.request_json("DELETE", "/api/v1/projects/1") is None

    transport2, client2 = _transport(lambda request: httpx.Response(200, content=b""))
    async with client2:
        assert await transport2.request_json("GET", "/api/v1/projects") is None


async def test_request_json_raises_on_invalid_json() -> None:
    transport, client = _transport(lambda request: httpx.Response(200, content=b"not-json"))
    async with client:
        with pytest.raises(ResponseDecodeError):
            await transport.request_json("GET", "/api/v1/projects")


async def test_non_2xx_raises_mapped_error() -> None:
    transport, client = _transport(lambda request: httpx.Response(404, content=b"missing"))
    async with client:
        with pytest.raises(NotFoundError) as info:
            await transport.request("GET", "/api/v1/projects/999")

    assert info.value.status_code == 404
    assert info.value.body == "missing"


async def test_invalid_url_is_configuration_error() -> None:
    transport, client = _transport(lambda request: httpx.Response(200))
    async with client:
        with pytest.raises(ConfigurationError):
            await transport.request("GET", "/bad\x00path")


async def test_debug_log_masks_query_token(caplog: pytest.LogCaptureFixture) -> None:
    transport, client = _transport(lambda request: httpx.Response(200, json={}))
    caplog.set_level(logging.DEBUG, logger="jaicp_api_client.http.transport")
    async with client:
        await transport.request("GET", "/api/v1/projects", params={"token": "secret-value"})

    combined = "\n".join(record.getMessage() for record in caplog.records)
    assert "secret-value" not in combined
    assert "token=***" in combined
    assert "GET" in combined


# --- Ретраи и повтор после 401 ---


class _StubAuth(Auth):
    def __init__(self) -> None:
        self.refresh_calls: list[int | None] = []
        self.refresh_result = True
        self.attempt = 0

    async def ensure_session(self, client: httpx.AsyncClient) -> int | None:
        return 1

    def apply(self, request: httpx.Request) -> None:
        request.headers["X-Attempt"] = str(self.attempt)

    async def refresh(self, client: httpx.AsyncClient, *, generation: int | None) -> bool:
        self.refresh_calls.append(generation)
        self.attempt += 1
        return self.refresh_result


def _recording_transport(
    handler: object, **kwargs: object
) -> tuple[HttpTransport, httpx.AsyncClient, list[float]]:
    delays: list[float] = []

    async def sleep(seconds: float) -> None:
        delays.append(seconds)

    config = kwargs.pop("config", None) or _config(max_retries=2, retry_backoff=0.5)
    transport, client = _transport(handler, config=config, sleep=sleep, **kwargs)
    return transport, client, delays


async def test_idempotent_retry_on_network_error_uses_exponential_backoff() -> None:
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise httpx.ConnectError("boom", request=request)
        return httpx.Response(200, json={"ok": True})

    transport, client, delays = _recording_transport(handler)
    async with client:
        response = await transport.request("GET", "/api/v1/projects")

    assert response.status_code == 200
    assert attempts == 3
    assert delays == [0.5, 1.0]


async def test_idempotent_retry_on_503() -> None:
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(503 if attempts < 2 else 200)

    transport, client, delays = _recording_transport(handler)
    async with client:
        response = await transport.request("GET", "/api/v1/projects")

    assert response.status_code == 200
    assert attempts == 2
    assert delays == [0.5]


@pytest.mark.parametrize("method", ["GET", "HEAD", "OPTIONS", "PUT", "DELETE"])
async def test_idempotent_methods_are_retried(method: str) -> None:
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(502)
        return httpx.Response(200)

    transport, client, _ = _recording_transport(handler)
    async with client:
        await transport.request(method, "/x")

    assert attempts == 2


async def test_network_error_after_retries_raises_transport_error_with_masked_url() -> None:
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        raise httpx.ConnectError("boom", request=request)

    transport, client, delays = _recording_transport(handler)
    async with client:
        with pytest.raises(TransportError) as info:
            await transport.request("GET", "/api/v1/projects", params={"token": "s3cr3t"})

    assert attempts == 3
    assert delays == [0.5, 1.0]
    assert "s3cr3t" not in info.value.url
    assert "s3cr3t" not in str(info.value)


async def test_503_after_retries_raises_server_error() -> None:
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(503, content=b"down")

    transport, client, delays = _recording_transport(handler)
    async with client:
        with pytest.raises(ServerError):
            await transport.request("GET", "/api/v1/projects")

    assert attempts == 3
    assert delays == [0.5, 1.0]


async def test_zero_max_retries_makes_single_attempt_without_sleep() -> None:
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        raise httpx.ConnectError("boom", request=request)

    transport, client, delays = _recording_transport(handler, config=_config(max_retries=0))
    async with client:
        with pytest.raises(TransportError):
            await transport.request("GET", "/x")

    assert attempts == 1
    assert delays == []


async def test_post_is_not_retried_on_network_error() -> None:
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        raise httpx.ConnectError("boom", request=request)

    transport, client, delays = _recording_transport(handler)
    async with client:
        with pytest.raises(TransportError):
            await transport.request("POST", "/x", json={"a": 1})

    assert attempts == 1
    assert delays == []


async def test_post_is_not_retried_on_503() -> None:
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(503)

    transport, client, delays = _recording_transport(handler)
    async with client:
        with pytest.raises(ServerError):
            await transport.request("POST", "/x", json={"a": 1})

    assert attempts == 1
    assert delays == []


async def test_401_triggers_refresh_and_rebuilds_request() -> None:
    auth = _StubAuth()
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(401 if len(captured) == 1 else 200)

    transport, client, _ = _recording_transport(handler, auth=auth)
    async with client:
        response = await transport.request("GET", "/api/v1/projects")

    assert response.status_code == 200
    assert len(captured) == 2
    assert auth.refresh_calls == [1]
    assert captured[0].headers["X-Attempt"] == "0"
    assert captured[1].headers["X-Attempt"] == "1"


async def test_401_refresh_happens_only_once_and_then_raises() -> None:
    auth = _StubAuth()
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(401, content=b"denied")

    transport, client, _ = _recording_transport(handler, auth=auth)
    async with client:
        with pytest.raises(AuthenticationError):
            await transport.request("GET", "/api/v1/projects")

    assert attempts == 2
    assert auth.refresh_calls == [1]


async def test_401_refresh_rebuilds_post_with_new_cookie_and_xsrf() -> None:
    login_count = 0
    action_headers: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal login_count
        if request.url.path.endswith("/authorization/login"):
            login_count += 1
            n = login_count
            return httpx.Response(
                200,
                headers=[
                    ("set-cookie", f"SESSION=sess-{n}; Path=/"),
                    ("set-cookie", f"XSRF-TOKEN=xsrf-{n}; Path=/"),
                ],
            )
        action_headers.append(request)
        if len(action_headers) == 1:
            return httpx.Response(401)
        return httpx.Response(200, json={"ok": True})

    auth = WebSessionAuth(EMAIL, WEB_PASS)
    transport, client, _ = _recording_transport(handler, auth=auth)
    async with client:
        response = await transport.request("POST", "/api/editorbe/action", json={"a": 1})

    assert response.status_code == 200
    assert login_count == 2
    assert len(action_headers) == 2
    assert "SESSION=sess-2" in action_headers[1].headers["Cookie"]
    assert action_headers[1].headers["x-xsrf-token"] == "xsrf-2"


async def test_401_refresh_works_for_post_without_spending_retry_budget() -> None:
    auth = _StubAuth()
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(401 if attempts == 1 else 200)

    transport, client, delays = _recording_transport(
        handler, auth=auth, config=_config(max_retries=0)
    )
    async with client:
        response = await transport.request("POST", "/x", json={})

    assert response.status_code == 200
    assert attempts == 2
    assert delays == []


def test_invalid_ca_bundle_file_raises_configuration_error(tmp_path) -> None:
    ca = tmp_path / "bad-ca.pem"
    ca.write_text("not a pem")

    with pytest.raises(ConfigurationError):
        HttpTransport(base_url=BASE, config=_config(ca_bundle=ca))


async def test_500_is_not_retried() -> None:
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(500)

    transport, client, delays = _recording_transport(handler)
    async with client:
        with pytest.raises(ServerError):
            await transport.request("GET", "/x")

    assert attempts == 1
    assert delays == []


async def test_504_is_retried() -> None:
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(504 if attempts == 1 else 200)

    transport, client, _ = _recording_transport(handler)
    async with client:
        response = await transport.request("GET", "/x")

    assert response.status_code == 200
    assert attempts == 2


async def test_per_request_timeout_is_forwarded() -> None:
    seen: list[dict[str, float]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(dict(request.extensions["timeout"]))
        return httpx.Response(200)

    transport, client, _ = _recording_transport(handler)
    async with client:
        await transport.request("GET", "/x", timeout=1.5)

    assert seen and all(value == 1.5 for value in seen[0].values())


async def test_request_with_files_builds_multipart() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"ok": True})

    transport, client = _transport(handler)
    async with client:
        response = await transport.request(
            "POST", "/upload", files={"file": ("a.zip", b"PK\x03\x04data", "application/zip")}
        )

    assert response.status_code == 200
    content_type = seen[0].headers["content-type"]
    assert content_type.startswith("multipart/form-data; boundary=")
    body = seen[0].content
    assert b'name="file"' in body
    assert b'filename="a.zip"' in body
    assert b"application/zip" in body
    assert b"PK\x03\x04data" in body


async def test_request_json_with_files_returns_json() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"status": "ok"})

    transport, client = _transport(handler)
    async with client:
        data = await transport.request_json(
            "POST", "/upload", files={"file": ("a.zip", b"data", "application/zip")}
        )

    assert data == {"status": "ok"}


async def test_request_rejects_json_and_files_together() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    transport, client = _transport(handler)
    async with client:
        with pytest.raises(ConfigurationError):
            await transport.request(
                "POST",
                "/upload",
                json={"a": 1},
                files={"file": ("a.zip", b"data", "application/zip")},
            )


async def test_retry_rebuilds_multipart_with_same_bytes() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if len(seen) == 1:
            return httpx.Response(503)
        return httpx.Response(200, json={"ok": True})

    async def sleep(seconds: float) -> None:
        return None

    transport, client = _transport(handler, sleep=sleep)
    async with client:
        await transport.request(
            "PUT", "/upload", files={"file": ("a.zip", b"bytes-1", "application/zip")}
        )

    assert len(seen) == 2
    for request in seen:
        assert request.headers["content-type"].startswith("multipart/form-data; boundary=")
        assert b"bytes-1" in request.content


async def test_401_refresh_rebuilds_multipart_request() -> None:
    seen: list[httpx.Request] = []

    class _RefreshingAuth(Auth):
        def __init__(self) -> None:
            self.refreshed = False

        async def ensure_session(self, client: httpx.AsyncClient) -> int | None:
            return 0

        def apply(self, request: httpx.Request) -> None:
            request.headers["X-Auth"] = "1"

        async def refresh(self, client: httpx.AsyncClient, *, generation: int | None) -> bool:
            if self.refreshed:
                return False
            self.refreshed = True
            return True

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if len(seen) == 1:
            return httpx.Response(401)
        return httpx.Response(200, json={"ok": True})

    transport, client = _transport(handler, auth=_RefreshingAuth())
    async with client:
        await transport.request(
            "POST", "/upload", files={"file": ("a.zip", b"bytes-2", "application/zip")}
        )

    assert len(seen) == 2
    assert seen[1].headers["content-type"].startswith("multipart/form-data; boundary=")
    assert b"bytes-2" in seen[1].content


async def test_repeated_query_params_are_sent_in_order() -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json={})

    transport, client = _transport(handler)
    async with client:
        await transport.request_json(
            "GET",
            "/intents/get-by-paths",
            params={"paths": ["/a", "/b"], "size": 1},
        )
        await transport.request_json(
            "GET",
            "/intents/get-by-paths",
            params=[("paths", "/c"), ("paths", "/d")],
        )

    assert captured[0].url.params.get_list("paths") == ["/a", "/b"]
    assert captured[0].url.params["size"] == "1"
    assert captured[1].url.params.get_list("paths") == ["/c", "/d"]


async def test_sensitive_url_values_mask_token_in_logs_and_errors(
    caplog: pytest.LogCaptureFixture,
) -> None:
    token = "tok%2Fen-123"
    base = f"https://jaicp.example/cailapub/api/caila/p/{token}"
    url = f"{base}/nlu"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={})

    client = _ext_client(handler, base_url=base)
    transport = HttpTransport(
        base_url=base,
        config=_config(),
        client=client,
        sensitive_url_values=(token, ""),
    )
    caplog.set_level(logging.DEBUG, logger="jaicp_api_client.http.transport")
    async with client:
        await transport.request("GET", "/nlu")

    combined = "\n".join(record.getMessage() for record in caplog.records)
    assert token not in combined
    assert "***" in combined
    assert url not in combined
    assert token not in repr(transport)


async def test_sensitive_url_values_mask_transport_error_and_decode_error() -> None:
    token = "tok-secret-1"
    base = f"https://jaicp.example/cailapub/api/caila/p/{token}"

    def network_error(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom", request=request)

    client = _ext_client(network_error, base_url=base)
    transport = HttpTransport(
        base_url=base,
        config=_config(max_retries=0),
        client=client,
        sensitive_url_values=(token,),
    )
    async with client:
        with pytest.raises(TransportError) as info:
            await transport.request("GET", "/nlu/status")

    assert info.value.url == "https://jaicp.example/cailapub/api/caila/p/***/nlu/status"
    assert token not in str(info.value)

    client2 = _ext_client(lambda request: httpx.Response(200, content=b"not-json"), base_url=base)
    transport2 = HttpTransport(
        base_url=base,
        config=_config(),
        client=client2,
        sensitive_url_values=(token,),
    )
    async with client2:
        with pytest.raises(ResponseDecodeError) as decode_info:
            await transport2.request_json("GET", "/nlu/status")

    assert decode_info.value.url == "https://jaicp.example/cailapub/api/caila/p/***/nlu/status"
    assert token not in str(decode_info.value)


async def test_sensitive_url_values_mask_api_error_and_added_values() -> None:
    token = "tok-secret-2"
    added = "tok-secret-3"
    base = f"https://jaicp.example/cailapub/api/caila/p/{token}"
    client = _ext_client(lambda request: httpx.Response(404, content=b"missing"), base_url=base)
    transport = HttpTransport(
        base_url=base,
        config=_config(),
        client=client,
        sensitive_url_values=(token,),
    )
    transport.add_sensitive_url_values((added, ""))
    transport.add_sensitive_url_values((token,))
    async with client:
        with pytest.raises(NotFoundError) as info:
            await transport.request("GET", "/nlu/status")

    assert info.value.url == "https://jaicp.example/cailapub/api/caila/p/***/nlu/status"
    assert token not in info.value.url


def test_sensitive_url_values_reject_plain_string_in_constructor() -> None:
    with pytest.raises(ConfigurationError):
        HttpTransport(
            base_url=BASE,
            config=_config(),
            sensitive_url_values="tok-secret",  # type: ignore[arg-type]
        )


async def test_add_sensitive_url_values_rejects_plain_string() -> None:
    transport, client = _transport(lambda request: httpx.Response(200))
    async with client:
        with pytest.raises(ConfigurationError):
            transport.add_sensitive_url_values("tok-secret")  # type: ignore[arg-type]


async def test_request_accepts_httpx_timeout_object() -> None:
    seen: list[dict[str, float]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(dict(request.extensions["timeout"]))
        return httpx.Response(200)

    transport, client = _transport(handler)
    timeout = httpx.Timeout(2.0, connect=1.0, write=3.0, pool=4.0)
    async with client:
        await transport.request("GET", "/x", timeout=timeout)

    assert seen[0] == {"connect": 1.0, "read": 2.0, "write": 3.0, "pool": 4.0}


async def test_timeout_with_read_changes_only_read_phase() -> None:
    config = _config(connect_timeout=1.0, read_timeout=2.0, write_timeout=3.0, pool_timeout=4.0)
    transport, client = _transport(lambda request: httpx.Response(200), config=config)
    async with client:
        timeout = transport.timeout_with_read(10.5)

    assert timeout == httpx.Timeout(10.5, connect=1.0, write=3.0, pool=4.0)


async def test_rejects_non_positive_httpx_timeout_phases() -> None:
    transport, client = _transport(lambda request: httpx.Response(200))
    async with client:
        for timeout in (
            httpx.Timeout(1.0, read=0.0, connect=1.0, write=1.0, pool=1.0),
            httpx.Timeout(1.0, connect=-1.0, read=1.0, write=1.0, pool=1.0),
        ):
            with pytest.raises(ConfigurationError):
                await transport.request("GET", "/x", timeout=timeout)


@pytest.mark.parametrize("bad", [True, 0, -1, "1.5"])
async def test_timeout_with_read_rejects_bad_values(bad: object) -> None:
    transport, client = _transport(lambda request: httpx.Response(200))
    async with client:
        with pytest.raises(ConfigurationError):
            transport.timeout_with_read(bad)  # type: ignore[arg-type]


# --- Производный транспорт для виджета ---


async def test_derive_uses_new_host_and_drops_parent_auth_headers_and_cookies() -> None:
    parent_seen: list[httpx.Request] = []
    derived_seen: list[httpx.Request] = []

    def parent_handler(request: httpx.Request) -> httpx.Response:
        parent_seen.append(request)
        return httpx.Response(200)

    def derived_handler(request: httpx.Request) -> httpx.Response:
        derived_seen.append(request)
        return httpx.Response(200)

    parent_client = _ext_client(parent_handler, base_url=BASE)
    parent_client.cookies.set("session", "secret")
    parent = HttpTransport(
        base_url=BASE,
        config=_config(),
        auth=BearerAuth(TOKEN),
        default_headers={"Product": "botadmin"},
        client=parent_client,
    )
    widget_client = _ext_client(derived_handler, base_url="https://widget.example")
    try:
        derived = parent.derive(base_url="https://widget.example", client=widget_client)
        await derived.request("GET", "/api/v1/widget")
    finally:
        await parent_client.aclose()
        await widget_client.aclose()

    assert str(derived_seen[0].url) == "https://widget.example/api/v1/widget"
    assert "authorization" not in derived_seen[0].headers
    assert "cookie" not in derived_seen[0].headers
    assert "product" not in derived_seen[0].headers
    assert derived_seen[0].headers["accept"] == "application/json"
    assert derived_seen[0].headers["user-agent"].startswith("jaicp-api-client/")
    assert parent_seen == []


async def test_derive_creates_isolated_client_when_none_given(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parent_seen: list[httpx.Request] = []
    derived_seen: list[httpx.Request] = []
    created_clients: list[httpx.AsyncClient] = []
    real_client = httpx.AsyncClient

    def parent_handler(request: httpx.Request) -> httpx.Response:
        parent_seen.append(request)
        return httpx.Response(200)

    def derived_handler(request: httpx.Request) -> httpx.Response:
        derived_seen.append(request)
        return httpx.Response(200, headers={"set-cookie": "widget=1; Path=/"})

    def fake_create_client(_transport: HttpTransport) -> httpx.AsyncClient:
        client = real_client(
            transport=httpx.MockTransport(derived_handler),
            base_url=BASE,
        )
        created_clients.append(client)
        return client

    monkeypatch.setattr(HttpTransport, "_create_client", fake_create_client)
    parent_client = _ext_client(parent_handler, base_url=BASE)
    parent_client.cookies.set("session", "secret")
    parent = HttpTransport(
        base_url=BASE,
        config=_config(),
        default_headers={"Product": "botadmin"},
        client=parent_client,
    )
    try:
        derived = parent.derive(base_url=BASE)
        await derived.request("GET", "/widget")

        assert str(derived_seen[0].url) == f"{BASE}/widget"
        assert "cookie" not in derived_seen[0].headers
        assert "product" not in derived_seen[0].headers
        assert created_clients[0].cookies.get("widget") == "1"
        assert parent_client.cookies.get("widget") is None

        await derived.aclose()
        assert created_clients[0].is_closed is True

        await parent.request("GET", "/parent")
        assert "session=secret" in parent_seen[0].headers["cookie"]
    finally:
        await parent_client.aclose()


async def test_derive_with_external_client_does_not_own_or_close_it() -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200)

    parent, parent_client = _transport(handler)
    widget_client = _ext_client(handler, base_url="https://widget.example")
    try:
        derived = parent.derive(
            base_url="https://widget.example",
            client=widget_client,
        )
        await derived.request("GET", "/widget")
        await derived.aclose()
        assert widget_client.is_closed is False
    finally:
        await parent_client.aclose()
        await widget_client.aclose()

    assert str(captured[0].url) == "https://widget.example/widget"


async def test_derive_merges_sensitive_url_values_into_api_errors() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, content=b"missing")

    parent, parent_client = _transport(handler, sensitive_url_values=("parent-tok",))
    widget_client = _ext_client(handler, base_url="https://widget.example")
    derived = parent.derive(
        base_url="https://widget.example",
        sensitive_url_values=("tok-1",),
        client=widget_client,
    )
    try:
        with pytest.raises(NotFoundError) as info:
            await derived.request("GET", "/messaging-api/projects/parent-tok/chatwidget/tok-1/")
    finally:
        await parent_client.aclose()
        await widget_client.aclose()

    assert "tok-1" not in info.value.url
    assert "parent-tok" not in info.value.url
    assert "tok-1" not in str(info.value)
    assert "parent-tok" not in str(info.value)
    assert "***" in info.value.url


async def test_derive_rejects_invalid_base_url() -> None:
    parent, client = _transport(lambda request: httpx.Response(200))
    async with client:
        with pytest.raises(ConfigurationError):
            parent.derive(base_url="ftp://widget.example")


async def test_derive_applies_explicit_auth_and_default_headers() -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200)

    parent, parent_client = _transport(
        handler,
        auth=BearerAuth(TOKEN),
        default_headers={"Product": "botadmin"},
    )
    widget_client = _ext_client(handler, base_url="https://widget.example")
    try:
        derived = parent.derive(
            base_url="https://widget.example",
            auth=BearerAuth("widget-token"),
            default_headers={"X-Widget": "1"},
            client=widget_client,
        )
        await derived.request("GET", "/widget")
    finally:
        await parent_client.aclose()
        await widget_client.aclose()

    assert captured[0].headers["Authorization"] == "Bearer widget-token"
    assert captured[0].headers["X-Widget"] == "1"
    assert "Product" not in captured[0].headers
