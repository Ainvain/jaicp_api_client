"""Тесты публикации тестового виджета через MockTransport."""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from collections.abc import Awaitable, Callable, Sequence
from contextlib import AbstractAsyncContextManager

import httpx
import pytest

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import (
    MAX_BODY_LENGTH,
    ApiError,
    ConfigurationError,
    DeploySyntaxError,
    DeployTestsFailedError,
    ModelDecodeError,
    NotFoundError,
    ResponseDecodeError,
    ServerError,
    TransportError,
)
from jaicp_api_client.errors import TestWidgetTimeoutError as WidgetTimeoutError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.web.account import AccountResolver
from jaicp_api_client.web.models import TestWidget, TestWidgetMessage
from jaicp_api_client.web.test_widget import TestWidgetChat, TestWidgetService

BASE = "https://jaicp.example"
ACCOUNT = 1001
PROJECT = "demo-project"
PUBLISH_PATH = f"/restapi/botconfig/testwidget/{PROJECT}/publish"
SCRIPT_URL = "https://widget.example/chatwidget/acct:tok/justwidget.js"
FAKE_SCRIPT_URL = "https://evil.example/chatwidget/fake:tok/justwidget.js"
SCRIPT_HTML = f'<script src="{SCRIPT_URL}" async></script>'
CHECK_PATH = "/api/accountsadmin/c/authorization/check-authorized"
WIDGET_BASE = "https://widget.example"
WIDGET_TOKEN = SCRIPT_URL.split("/")[-2]
WIDGET_PATH = f"/messaging-api/{ACCOUNT}/chatwidget/{WIDGET_TOKEN}/"


def _service(
    handler: Callable[[httpx.Request], httpx.Response],
) -> TestWidgetService:
    client = httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler))
    config = JaicpConfig(base_url=BASE, max_retries=0)
    transport = HttpTransport(base_url=BASE, config=config, client=client)
    resolver = AccountResolver(transport, account_id=ACCOUNT)
    return TestWidgetService(transport, resolver)


async def test_publish_sends_post_without_body_and_default_flags() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=SCRIPT_HTML)

    widget = await _service(handler).publish(PROJECT)

    assert isinstance(widget, TestWidget)
    assert widget.script_url == SCRIPT_URL
    assert len(seen) == 1
    request = seen[0]
    assert request.method == "POST"
    assert request.url.path == PUBLISH_PATH
    assert list(request.url.params.items()) == [
        ("forceDeploy", "false"),
        ("skipTests", "false"),
    ]
    assert request.content == b""


@pytest.mark.parametrize(
    ("skip_tests", "force_deploy", "expected_params"),
    [
        (True, False, [("forceDeploy", "false"), ("skipTests", "true")]),
        (False, True, [("forceDeploy", "true"), ("skipTests", "false")]),
        (True, True, [("forceDeploy", "true"), ("skipTests", "true")]),
    ],
)
async def test_publish_maps_flags_to_query_strings(
    skip_tests: bool,
    force_deploy: bool,
    expected_params: list[tuple[str, str]],
) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=SCRIPT_HTML)

    await _service(handler).publish(
        PROJECT,
        skip_tests=skip_tests,
        force_deploy=force_deploy,
    )

    assert list(seen[0].url.params.items()) == expected_params


async def test_publish_encodes_project_short_name() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=SCRIPT_HTML)

    await _service(handler).publish("demo project:1")

    path, _, query = seen[0].url.raw_path.partition(b"?")
    assert path == b"/restapi/botconfig/testwidget/demo%20project%3A1/publish"
    assert query == b"forceDeploy=false&skipTests=false"


@pytest.mark.parametrize("project", [123, None, "", "   ", ".", "..", "a/b", "a\\b"])
async def test_publish_rejects_invalid_project_short_name_without_request(
    project: object,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    with pytest.raises(ConfigurationError):
        await _service(handler).publish(project)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("skip_tests", "force_deploy"),
    [
        ("true", False),
        (1, False),
        (None, False),
        (False, "true"),
        (False, 1),
        (False, None),
    ],
)
async def test_publish_rejects_non_bool_flags_without_request(
    skip_tests: object,
    force_deploy: object,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    with pytest.raises(ConfigurationError):
        await _service(handler).publish(
            PROJECT,
            skip_tests=skip_tests,  # type: ignore[arg-type]
            force_deploy=force_deploy,  # type: ignore[arg-type]
        )


@pytest.mark.parametrize(
    "body",
    [
        "<html><body>secret-raw-body</body></html>",
        f"<script src={SCRIPT_URL} async></script>",
        f"<script src='{SCRIPT_URL}' async></script>",
        f'<script data-src="{FAKE_SCRIPT_URL}" async></script>',
        "<script async></script>",
    ],
)
async def test_publish_rejects_response_without_quoted_script_src(body: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=body)

    with pytest.raises(ResponseDecodeError) as exc_info:
        await _service(handler).publish(PROJECT)

    error = exc_info.value
    for text in (str(error), repr(error)):
        assert "secret-raw-body" not in text
        assert SCRIPT_URL not in text
        assert FAKE_SCRIPT_URL not in text
        assert "acct:tok" not in text
    assert error.method == "POST"
    assert error.url.endswith(PUBLISH_PATH)


@pytest.mark.parametrize(
    "body",
    [
        f'<script src="{SCRIPT_URL}" data-src="{FAKE_SCRIPT_URL}"></script>',
        f'<script data-src="{FAKE_SCRIPT_URL}" src="{SCRIPT_URL}"></script>',
    ],
)
async def test_publish_ignores_data_src_and_reads_real_src(body: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=body)

    widget = await _service(handler).publish(PROJECT)

    assert widget.script_url == SCRIPT_URL


async def test_publish_rejects_invalid_script_url_without_leaking_value() -> None:
    invalid_url = "https://evil.example/api/secret-value"
    body = f'<script src="{invalid_url}" async></script>'

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=body)

    with pytest.raises(ModelDecodeError) as exc_info:
        await _service(handler).publish(PROJECT)

    error = exc_info.value
    assert error.model == "TestWidget"
    assert error.field_path == "scriptUrl"
    for text in (str(error), repr(error)):
        assert "secret-value" not in text
        assert "evil.example" not in text
    assert error.__cause__ is None
    assert error.__suppress_context__ is True


async def test_publish_maps_failed_tests_500_to_deploy_tests_failed_error() -> None:
    body = (
        "test.xml -> \n"
        "\tError in test-case 'fail' at line 1: Missed answer: \n"
        "\nFAILED. 1 errors over 1 test cases.\n"
        "\nDEPLOY FAILED."
    )

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, content=body)

    with pytest.raises(DeployTestsFailedError) as exc_info:
        await _service(handler).publish(PROJECT)

    exc = exc_info.value
    assert exc.status == "testFailed"
    assert exc.output == body
    assert [(e.file, e.test_case, e.line, e.message) for e in exc.test_errors] == [
        ("test.xml", "fail", 1, "Missed answer:")
    ]
    for text in (str(exc), repr(exc)):
        assert body not in text
        assert "test.xml" not in text
        assert "Missed answer" not in text


async def test_publish_maps_syntax_error_500_to_deploy_syntax_error() -> None:
    body = "src/main.sc:1:1 Theme must be specified\nDEPLOY FAILED!"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, content=body)

    with pytest.raises(DeploySyntaxError) as exc_info:
        await _service(handler).publish(PROJECT)

    exc = exc_info.value
    assert exc.status == "deployFailed"
    assert exc.output == body
    assert [(i.file, i.line, i.column, i.message) for i in exc.issues] == [
        ("src/main.sc", 1, 1, "Theme must be specified")
    ]
    for text in (str(exc), repr(exc)):
        assert body not in text
        assert "src/main.sc" not in text
        assert "Theme must be specified" not in text


async def test_publish_keeps_unrecognized_500_as_server_error() -> None:
    body = "foo.sc:2:3 not a deploy error"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, content=body)

    with pytest.raises(ServerError) as exc_info:
        await _service(handler).publish(PROJECT)

    exc = exc_info.value
    assert exc.status_code == 500
    assert exc.body == body
    assert "not a deploy error" not in str(exc)


@pytest.mark.parametrize(
    ("status", "expected"),
    [(400, ApiError), (404, NotFoundError)],
)
async def test_publish_propagates_http_errors(
    status: int,
    expected: type[ApiError],
) -> None:
    body = "secret-error-body"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, content=body)

    with pytest.raises(expected) as exc_info:
        await _service(handler).publish(PROJECT)

    assert type(exc_info.value) is expected
    assert "secret-error-body" not in str(exc_info.value)


async def test_publish_propagates_transport_errors() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    with pytest.raises(TransportError) as exc_info:
        await _service(handler).publish(PROJECT)

    exc = exc_info.value
    assert exc.method == "POST"
    assert exc.url.endswith(PUBLISH_PATH)


async def test_publish_classifies_truncated_500_body() -> None:
    early = "test.xml -> \n\tError in test-case 'early' at line 1: Missed answer: \n"
    late = "\ntest.xml ->\n\tError in test-case 'late' at line 2: Missed answer:"
    body = "FAILED. \n" + early + "x" * 5000 + late
    assert len(body) > MAX_BODY_LENGTH

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, content=body)

    with pytest.raises(DeployTestsFailedError) as exc_info:
        await _service(handler).publish(PROJECT)

    exc = exc_info.value
    assert exc.output == body[:MAX_BODY_LENGTH]
    assert len(exc.output or "") == MAX_BODY_LENGTH
    assert [e.test_case for e in exc.test_errors] == ["early"]


# --- Открытие сессии и отправка сообщений ---


class _SpyTransport(HttpTransport):
    """Транспорт с подсчётом вызовов `aclose` для проверки фабрики чата."""

    def __init__(
        self,
        handler: Callable[[httpx.Request], httpx.Response],
        base_url: str,
    ) -> None:
        client = httpx.AsyncClient(base_url=base_url, transport=httpx.MockTransport(handler))
        super().__init__(
            base_url=base_url,
            config=JaicpConfig(base_url=base_url, max_retries=0),
            client=client,
        )
        self.close_calls = 0

    async def aclose(self) -> None:
        self.close_calls += 1
        await super().aclose()


def _service_with(
    handler: Callable[[httpx.Request], httpx.Response],
    *,
    account_id: int | None = ACCOUNT,
    chat_transport_factory: Callable[[str, Sequence[str]], HttpTransport] | None = None,
) -> TestWidgetService:
    client = httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler))
    transport = HttpTransport(
        base_url=BASE,
        config=JaicpConfig(base_url=BASE, max_retries=0),
        client=client,
    )
    resolver = AccountResolver(transport, account_id=account_id)
    return TestWidgetService(
        transport,
        resolver,
        chat_transport_factory=chat_transport_factory,
    )


def _chat(
    handler: Callable[[httpx.Request], httpx.Response],
    *,
    token: str = WIDGET_TOKEN,
) -> tuple[TestWidgetChat, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def recording(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    client = httpx.AsyncClient(base_url=WIDGET_BASE, transport=httpx.MockTransport(recording))
    transport = HttpTransport(
        base_url=WIDGET_BASE,
        config=JaicpConfig(base_url=WIDGET_BASE, max_retries=0),
        client=client,
    )
    chat = TestWidgetChat(
        transport,
        account_id=ACCOUNT,
        token=token,
        sid="sid-1",
        uid="uid-1",
        cid="cid-1",
    )
    return chat, seen


def _authorized(account_id: int = ACCOUNT) -> httpx.Response:
    return httpx.Response(
        200,
        json={"userData": {"accountId": account_id, "accounts": [{"accountId": account_id}]}},
    )


@pytest.mark.parametrize(
    ("script_url", "expected_base", "expected_token"),
    [
        (SCRIPT_URL, "https://widget.example", "acct:tok"),
        (
            "http://widget.example/prefix/chatwidget/tok-1/justwidget.js",
            "http://widget.example/prefix",
            "tok-1",
        ),
        (
            "https://widget.example:8443/a/b/chatwidget/acct:tok/justwidget.js",
            "https://widget.example:8443/a/b",
            "acct:tok",
        ),
    ],
)
async def test_open_chat_parses_widget_base_and_token_for_factory(
    script_url: str,
    expected_base: str,
    expected_token: str,
) -> None:
    calls: list[tuple[str, tuple[str, ...]]] = []
    spy = _SpyTransport(lambda request: httpx.Response(200), base_url=expected_base)

    def factory(base_url: str, secret_values: Sequence[str]) -> HttpTransport:
        calls.append((base_url, tuple(secret_values)))
        return spy

    def web_handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("веб-запрос не должен отправляться")

    service = _service_with(web_handler, chat_transport_factory=factory)

    async with service.open_chat(script_url) as chat:
        assert isinstance(chat, TestWidgetChat)

    assert calls == [(expected_base, (expected_token,))]
    assert spy.close_calls == 1


@pytest.mark.parametrize("widget_kind", ["str", "model"])
async def test_open_chat_accepts_widget_and_resolves_account(widget_kind: str) -> None:
    check_requests: list[httpx.Request] = []
    widget_requests: list[httpx.Request] = []

    def web_handler(request: httpx.Request) -> httpx.Response:
        check_requests.append(request)
        return _authorized()

    def widget_handler(request: httpx.Request) -> httpx.Response:
        widget_requests.append(request)
        return httpx.Response(200)

    spy = _SpyTransport(widget_handler, base_url=WIDGET_BASE)
    service = _service_with(
        web_handler,
        account_id=None,
        chat_transport_factory=lambda base_url, secret_values: spy,
    )
    widget: TestWidget | str = (
        SCRIPT_URL if widget_kind == "str" else TestWidget(script_url=SCRIPT_URL)
    )

    async with service.open_chat(widget) as chat:
        await chat.start()

    assert len(check_requests) == 1
    assert check_requests[0].url.path == CHECK_PATH
    assert len(widget_requests) == 1
    request = widget_requests[0]
    assert request.url.path == WIDGET_PATH
    assert request.url.params["sid"]
    assert request.url.params["cid"]
    assert request.url.params["uid"]
    assert int(request.url.params["tms"]) > 0


@pytest.mark.parametrize(
    "widget",
    [
        123,
        None,
        object(),
        "",
        "   ",
        "https://widget.example/api/secret-token",
        "https://widget.example/chatwidget/acct:tok/justwidget.js?x=1",
        "https://widget.example/chatwidget/./justwidget.js",
    ],
)
async def test_open_chat_rejects_invalid_widget_on_context_entry(widget: object) -> None:
    def web_handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("веб-запрос не должен отправляться")

    def factory(base_url: str, secret_values: Sequence[str]) -> HttpTransport:
        raise AssertionError("фабрика не должна вызываться")

    service = _service_with(web_handler, account_id=None, chat_transport_factory=factory)

    with pytest.raises(ConfigurationError) as exc_info:
        async with service.open_chat(widget):  # type: ignore[arg-type]
            raise AssertionError("контекст не должен открываться")

    assert "secret-token" not in str(exc_info.value)


async def test_open_chat_default_transport_derives_isolated_client_and_closes_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    created_clients: list[httpx.AsyncClient] = []
    widget_requests: list[httpx.Request] = []

    def widget_handler(request: httpx.Request) -> httpx.Response:
        widget_requests.append(request)
        return httpx.Response(200)

    real_client = httpx.AsyncClient

    def fake_create_client(_transport: HttpTransport) -> httpx.AsyncClient:
        client = real_client(
            transport=httpx.MockTransport(widget_handler),
            base_url=WIDGET_BASE,
        )
        created_clients.append(client)
        return client

    def web_handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос в веб-контур не ожидается")

    web_client = httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(web_handler))
    web_client.cookies.set("session", "secret")
    web_transport = HttpTransport(
        base_url=BASE,
        config=JaicpConfig(base_url=BASE, max_retries=0),
        default_headers={"Product": "botadmin"},
        client=web_client,
    )
    resolver = AccountResolver(web_transport, account_id=ACCOUNT)
    service = TestWidgetService(web_transport, resolver)
    monkeypatch.setattr(HttpTransport, "_create_client", fake_create_client)
    try:
        async with service.open_chat(SCRIPT_URL) as chat:
            await chat.start()
            assert created_clients[0].is_closed is False
        assert created_clients[0].is_closed is True
    finally:
        await web_client.aclose()

    request = widget_requests[0]
    assert str(request.url).startswith(f"{WIDGET_BASE}{WIDGET_PATH}?")
    assert "cookie" not in request.headers
    assert "product" not in request.headers


async def test_open_chat_derived_transport_masks_token_in_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def widget_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, content=b"missing")

    real_client = httpx.AsyncClient

    def fake_create_client(_transport: HttpTransport) -> httpx.AsyncClient:
        return real_client(
            transport=httpx.MockTransport(widget_handler),
            base_url=WIDGET_BASE,
        )

    def web_handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("веб-запрос не должен отправляться")

    service = _service_with(web_handler)
    monkeypatch.setattr(HttpTransport, "_create_client", fake_create_client)

    async with service.open_chat(SCRIPT_URL) as chat:
        with pytest.raises(NotFoundError) as exc_info:
            await chat.send("hello")

    error = exc_info.value
    assert WIDGET_TOKEN not in error.url
    assert "/chatwidget/***/" in error.url
    assert WIDGET_TOKEN not in str(error)


@pytest.mark.parametrize(
    ("token", "encoded"),
    [
        ("a{b}", "a%7Bb%7D"),
        ("ток", "%D1%82%D0%BE%D0%BA"),
    ],
)
async def test_open_chat_derived_transport_masks_encoded_token_in_errors(
    monkeypatch: pytest.MonkeyPatch,
    token: str,
    encoded: str,
) -> None:
    def widget_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, content=b"missing")

    real_client = httpx.AsyncClient

    def fake_create_client(_transport: HttpTransport) -> httpx.AsyncClient:
        return real_client(
            transport=httpx.MockTransport(widget_handler),
            base_url=WIDGET_BASE,
        )

    def web_handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("веб-запрос не должен отправляться")

    service = _service_with(web_handler)
    monkeypatch.setattr(HttpTransport, "_create_client", fake_create_client)
    script_url = f"https://widget.example/chatwidget/{token}/justwidget.js"

    async with service.open_chat(script_url) as chat:
        with pytest.raises(NotFoundError) as exc_info:
            await chat.send("hello")

    error = exc_info.value
    assert token not in error.url
    assert encoded not in error.url
    assert "/chatwidget/***/" in error.url
    assert token not in str(error)
    assert encoded not in str(error)


async def test_open_chat_with_external_client_does_not_close_it() -> None:
    widget_requests: list[httpx.Request] = []

    def widget_handler(request: httpx.Request) -> httpx.Response:
        widget_requests.append(request)
        return httpx.Response(200)

    def web_handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("веб-запрос не должен отправляться")

    web_client = httpx.AsyncClient(base_url=BASE)
    web_transport = HttpTransport(
        base_url=BASE,
        config=JaicpConfig(base_url=BASE, max_retries=0),
        client=web_client,
    )
    resolver = AccountResolver(web_transport, account_id=ACCOUNT)
    external_client = httpx.AsyncClient(
        base_url=WIDGET_BASE,
        transport=httpx.MockTransport(widget_handler),
    )

    def factory(base_url: str, secret_values: Sequence[str]) -> HttpTransport:
        return web_transport.derive(
            base_url=base_url,
            auth=None,
            sensitive_url_values=secret_values,
            client=external_client,
        )

    service = TestWidgetService(web_transport, resolver, chat_transport_factory=factory)
    try:
        async with service.open_chat(SCRIPT_URL) as chat:
            await chat.send("hello")
        assert external_client.is_closed is False
    finally:
        await external_client.aclose()
        await web_client.aclose()

    assert len(widget_requests) == 1


async def test_open_chat_closes_transport_on_body_error() -> None:
    spy = _SpyTransport(lambda request: httpx.Response(200), base_url=WIDGET_BASE)

    def web_handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("веб-запрос не должен отправляться")

    service = _service_with(
        web_handler,
        chat_transport_factory=lambda base_url, secret_values: spy,
    )

    with pytest.raises(RuntimeError):
        async with service.open_chat(SCRIPT_URL):
            raise RuntimeError("boom")

    assert spy.close_calls == 1


async def test_open_chat_generates_new_uuid_ids_per_session() -> None:
    widget_requests: list[httpx.Request] = []
    transports: list[_SpyTransport] = []

    def widget_handler(request: httpx.Request) -> httpx.Response:
        widget_requests.append(request)
        return httpx.Response(200)

    def factory(base_url: str, secret_values: Sequence[str]) -> HttpTransport:
        spy = _SpyTransport(widget_handler, base_url=base_url)
        transports.append(spy)
        return spy

    def web_handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("веб-запрос не должен отправляться")

    service = _service_with(web_handler, chat_transport_factory=factory)
    sessions: list[tuple[str, str, str]] = []
    for _ in range(2):
        async with service.open_chat(SCRIPT_URL) as chat:
            await chat.start()
        params = widget_requests[-1].url.params
        values = (params["sid"], params["uid"], params["cid"])
        for value in values:
            assert str(uuid.UUID(value)) == value
        assert len(set(values)) == 3
        sessions.append(values)

    assert set(sessions[0]).isdisjoint(sessions[1])
    assert [spy.close_calls for spy in transports] == [1, 1]


async def test_chat_start_posts_hidden_start_request(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(time, "time", lambda: 100.0)
    chat, seen = _chat(lambda request: httpx.Response(200, content=b""))

    await chat.start()

    assert len(seen) == 1
    request = seen[0]
    assert request.method == "POST"
    assert request.url.path == WIDGET_PATH
    assert list(request.url.params.items()) == [
        ("sid", "sid-1"),
        ("cid", "cid-1"),
        ("uid", "uid-1"),
        ("tms", "100000"),
    ]
    assert request.headers["content-type"] == "application/json;charset=UTF-8"
    assert json.loads(request.content) == {
        "message": {"textRequest": {"text": "/start", "hiddenMessage": "true"}},
        "JustWidgetRawParams": {"resetSession": False},
    }


async def test_chat_send_posts_text_request(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(time, "time", lambda: 100.0)
    chat, seen = _chat(lambda request: httpx.Response(200, content=b""))

    await chat.send("hello")

    assert len(seen) == 1
    request = seen[0]
    assert request.method == "POST"
    assert request.url.path == WIDGET_PATH
    assert request.headers["content-type"] == "application/json;charset=UTF-8"
    assert json.loads(request.content) == {
        "message": {"textRequest": {"text": "hello"}},
        "JustWidgetRawParams": {"resetSession": False},
    }


async def test_chat_send_ignores_response_body(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(time, "time", lambda: 100.0)
    chat, seen = _chat(lambda request: httpx.Response(200, content=b"not-json-secret"))

    await chat.send("hello")
    await chat.start()

    assert len(seen) == 2


async def test_chat_reuses_ids_and_updates_tms(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = [100.0]
    monkeypatch.setattr(time, "time", lambda: clock[0])
    chat, seen = _chat(lambda request: httpx.Response(200, content=b""))

    await chat.send("first")
    clock[0] = 101.5
    await chat.send("second")

    assert [list(request.url.params.items()) for request in seen] == [
        [
            ("sid", "sid-1"),
            ("cid", "cid-1"),
            ("uid", "uid-1"),
            ("tms", "100000"),
        ],
        [
            ("sid", "sid-1"),
            ("cid", "cid-1"),
            ("uid", "uid-1"),
            ("tms", "101500"),
        ],
    ]


@pytest.mark.parametrize("text", ["", "   ", "\t\n", 123, None, b"hello"])
async def test_chat_send_rejects_invalid_text_without_request(text: object) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    chat, seen = _chat(handler)

    with pytest.raises(ConfigurationError):
        await chat.send(text)  # type: ignore[arg-type]

    assert seen == []


async def test_chat_context_manager_and_aclose_are_idempotent() -> None:
    spy = _SpyTransport(lambda request: httpx.Response(200), base_url=WIDGET_BASE)
    chat = TestWidgetChat(
        spy,
        account_id=ACCOUNT,
        token=WIDGET_TOKEN,
        sid="sid-1",
        uid="uid-1",
        cid="cid-1",
    )

    async with chat as entered:
        assert entered is chat
        assert spy.close_calls == 0

    assert spy.close_calls == 1
    await chat.aclose()
    await chat.aclose()
    assert spy.close_calls == 1


# --- Приём ответов и вопрос-ответ ---


class _TimeoutStub:
    async def __aenter__(self) -> None:
        return None

    async def __aexit__(self, *exc: object) -> None:
        return None


class _TimeoutRecorder:
    """Фабрика таймаутов, запоминающая длительности ожидания."""

    def __init__(self) -> None:
        self.durations: list[float] = []

    def __call__(self, seconds: float) -> AbstractAsyncContextManager[object]:
        self.durations.append(seconds)
        return _TimeoutStub()


class _TimeoutOnEnter:
    async def __aenter__(self) -> None:
        raise TimeoutError

    async def __aexit__(self, *exc: object) -> None:
        return None


class _TimeoutOnExit:
    async def __aenter__(self) -> None:
        return None

    async def __aexit__(self, *exc: object) -> None:
        raise TimeoutError


def _timeout_on_enter(seconds: float) -> AbstractAsyncContextManager[object]:
    return _TimeoutOnEnter()


def _timeout_on_exit(seconds: float) -> AbstractAsyncContextManager[object]:
    return _TimeoutOnExit()


class _FakeClock:
    """Фейковые монотонные часы, сдвигаемые паузой и тестом."""

    def __init__(self, start: float = 0.0) -> None:
        self.now = start
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def _chat_with(
    handler: Callable[[httpx.Request], httpx.Response],
    *,
    monotonic: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    timeout: Callable[[float], AbstractAsyncContextManager[object]] = asyncio.timeout,
    config: JaicpConfig | None = None,
) -> tuple[TestWidgetChat, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def recording(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    client = httpx.AsyncClient(base_url=WIDGET_BASE, transport=httpx.MockTransport(recording))
    effective_config = (
        config if config is not None else JaicpConfig(base_url=WIDGET_BASE, max_retries=0)
    )
    transport = HttpTransport(base_url=WIDGET_BASE, config=effective_config, client=client)
    chat = TestWidgetChat(
        transport,
        account_id=ACCOUNT,
        token=WIDGET_TOKEN,
        sid="sid-1",
        uid="uid-1",
        cid="cid-1",
        monotonic=monotonic,
        sleep=sleep,
        timeout=timeout,
    )
    return chat, seen


@pytest.mark.parametrize(
    "timeout",
    [
        0,
        -1,
        -0.5,
        True,
        False,
        "10",
        None,
        float("nan"),
        float("inf"),
        float("-inf"),
        10**1000,
    ],
)
async def test_receive_rejects_invalid_timeout_without_request(timeout: object) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    chat, seen = _chat(handler)

    with pytest.raises(ConfigurationError):
        await chat.receive(timeout=timeout)  # type: ignore[arg-type]

    assert seen == []


async def test_receive_gets_message_with_query_and_content_type(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(time, "time", lambda: 100.0)
    clock = _FakeClock()
    timeouts = _TimeoutRecorder()

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"text": {"text": "hello", "timestamp": 1000}})

    chat, seen = _chat_with(
        handler,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=timeouts,
    )

    message = await chat.receive(timeout=10)

    assert isinstance(message, TestWidgetMessage)
    assert message.text == "hello"
    assert len(seen) == 1
    request = seen[0]
    assert request.method == "GET"
    assert request.url.path == WIDGET_PATH
    assert list(request.url.params.items()) == [
        ("sid", "sid-1"),
        ("cid", "cid-1"),
        ("uid", "uid-1"),
        ("tms", "100000"),
    ]
    assert request.headers["content-type"] == "application/json;charset=UTF-8"
    assert request.content == b""
    assert timeouts.durations == [10.0]
    assert clock.sleeps == []


async def test_receive_skips_all_non_message_envelopes_and_returns_text() -> None:
    envelopes = [
        {"state": {"value": "state-secret"}},
        {"empty": {}},
        {"heartbeat": {"ts": 1}},
        {"history": {"items": []}},
        {"uploadError": {"message": "upload-secret"}},
        {"text": {"text": "answer"}},
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=envelopes.pop(0))

    clock = _FakeClock()
    timeouts = _TimeoutRecorder()
    chat, seen = _chat_with(
        handler,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=timeouts,
    )

    message = await chat.receive(timeout=10.0)

    assert message.text == "answer"
    assert len(seen) == 6
    assert [(request.method, request.url.path) for request in seen] == [("GET", WIDGET_PATH)] * 6
    assert clock.sleeps == [0.25, 0.25, 0.25, 0.25, 0.25]
    assert timeouts.durations == [10.0, 9.75, 9.5, 9.25, 9.0, 8.75]


async def test_receive_passes_read_timeout_without_losing_other_phases() -> None:
    request_timeouts: list[dict[str, float]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        request_timeouts.append(dict(request.extensions["timeout"]))
        return httpx.Response(200, json={"text": {"text": "hello"}})

    clock = _FakeClock()
    timeouts = _TimeoutRecorder()
    config = JaicpConfig(
        base_url=WIDGET_BASE,
        max_retries=0,
        connect_timeout=1.0,
        read_timeout=2.0,
        write_timeout=3.0,
        pool_timeout=4.0,
    )
    chat, _ = _chat_with(
        handler,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=timeouts,
        config=config,
    )

    await chat.receive(timeout=10.0)

    assert request_timeouts == [
        {"connect": 1.0, "read": 15.0, "write": 3.0, "pool": 4.0},
    ]
    assert timeouts.durations == [10.0]


async def test_receive_deadline_with_only_service_envelopes_raises_timeout() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"empty": {}})

    clock = _FakeClock()
    timeouts = _TimeoutRecorder()
    chat, seen = _chat_with(
        handler,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=timeouts,
    )

    with pytest.raises(WidgetTimeoutError) as exc_info:
        await chat.receive(timeout=0.5)

    assert exc_info.value.timeout == 0.5
    assert len(seen) == 2
    assert clock.sleeps == [0.25, 0.25]
    assert timeouts.durations == [0.5, 0.25]


@pytest.mark.parametrize(
    ("timeout", "expect_request"),
    [(_timeout_on_enter, False), (_timeout_on_exit, True)],
)
async def test_receive_maps_injected_timeout_error_to_test_widget_timeout(
    timeout: Callable[[float], AbstractAsyncContextManager[object]],
    expect_request: bool,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"text": {"text": "hello"}})

    clock = _FakeClock()
    chat, seen = _chat_with(
        handler,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=timeout,
    )

    with pytest.raises(WidgetTimeoutError) as exc_info:
        await chat.receive(timeout=10.0)

    assert exc_info.value.timeout == 10.0
    assert len(seen) == (1 if expect_request else 0)
    assert clock.sleeps == []


@pytest.mark.parametrize(
    ("payload", "secret"),
    [
        (["secret-list-value"], "secret-list-value"),
        ("secret-string-value", "secret-string-value"),
        (42, "42"),
        ({"unknown": {"value": "secret-unknown-value"}}, "secret-unknown-value"),
        ({"text": None}, ""),
        ({"text": {"text": None}}, ""),
        ({"text": "secret-text-shape"}, "secret-text-shape"),
        ({"text": {"text": "secret-null-text", "hiddenMessage": "yes"}}, "secret-null-text"),
    ],
)
async def test_receive_rejects_invalid_response_shape_without_leaking_values(
    payload: object,
    secret: str,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    clock = _FakeClock()
    chat, _ = _chat_with(
        handler,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=_TimeoutRecorder(),
    )

    with pytest.raises(ModelDecodeError) as exc_info:
        await chat.receive(timeout=10.0)

    error = exc_info.value
    assert error.model == "TestWidgetMessage"
    if secret:
        for text in (str(error), repr(error)):
            assert secret not in text


@pytest.mark.parametrize(
    ("status", "expected"),
    [(404, NotFoundError), (500, ServerError)],
)
async def test_receive_propagates_http_errors(
    status: int,
    expected: type[ApiError],
) -> None:
    body = "secret-error-body"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, content=body)

    clock = _FakeClock()
    chat, seen = _chat_with(
        handler,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=_TimeoutRecorder(),
    )

    with pytest.raises(expected) as exc_info:
        await chat.receive(timeout=10.0)

    assert type(exc_info.value) is expected
    assert "secret-error-body" not in str(exc_info.value)
    assert len(seen) == 1


async def test_ask_sends_message_and_returns_received_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(time, "time", lambda: 100.0)
    replies = [
        httpx.Response(200, content=b""),
        httpx.Response(200, json={"text": {"text": "bot reply"}}),
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        return replies.pop(0)

    clock = _FakeClock()
    timeouts = _TimeoutRecorder()
    chat, seen = _chat_with(
        handler,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=timeouts,
    )

    message = await chat.ask("hello", timeout=10.0)

    assert isinstance(message, TestWidgetMessage)
    assert message.text == "bot reply"
    assert [(request.method, request.url.path) for request in seen] == [
        ("POST", WIDGET_PATH),
        ("GET", WIDGET_PATH),
    ]
    assert json.loads(seen[0].content) == {
        "message": {"textRequest": {"text": "hello"}},
        "JustWidgetRawParams": {"resetSession": False},
    }
    assert request_params(seen[0]) == request_params(seen[1])
    assert timeouts.durations == [10.0]
    assert clock.sleeps == []


def request_params(request: httpx.Request) -> list[tuple[str, str]]:
    return list(request.url.params.items())


@pytest.mark.parametrize(
    ("text", "timeout"),
    [
        ("", 10.0),
        ("   ", 10.0),
        (123, 10.0),
        (None, 10.0),
        ("hello", 0),
        ("hello", -1),
        ("hello", True),
        ("hello", "10"),
        ("hello", None),
        ("hello", float("nan")),
        ("hello", float("inf")),
        ("hello", 10**1000),
    ],
)
async def test_ask_rejects_invalid_args_without_request(
    text: object,
    timeout: object,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    chat, seen = _chat(handler)

    with pytest.raises(ConfigurationError):
        await chat.ask(
            text,  # type: ignore[arg-type]
            timeout=timeout,  # type: ignore[arg-type]
        )

    assert seen == []
