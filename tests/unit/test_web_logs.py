"""Тесты ServerLogsService и итератора серверных логов веб-контура."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager

import httpx
import pytest

import jaicp_api_client.web.logs as logs_module
from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import (
    AuthenticationError,
    ConfigurationError,
    ModelDecodeError,
    ResponseDecodeError,
    ServerError,
    TransportError,
)
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.web.logs import ServerLogsService
from jaicp_api_client.web.models import ServerLogStream

BASE = "https://jaicp.example"
WATCH_PATH = "/restapi/serverLogs/watch"
STREAM_URL = "/restapi/serverLogs/v2/1001:stream-1"


class _TimeoutStub:
    async def __aenter__(self) -> None:
        return None

    async def __aexit__(self, *exc: object) -> None:
        return None


def _timeout_stub(seconds: float) -> AbstractAsyncContextManager[object]:
    return _TimeoutStub()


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


async def _noop_sleep(seconds: float) -> None:
    return None


def _service(
    handler: Callable[[httpx.Request], httpx.Response],
    *,
    monotonic: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    timeout: Callable[[float], AbstractAsyncContextManager[object]] = asyncio.timeout,
    config: JaicpConfig | None = None,
) -> ServerLogsService:
    client = httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler))
    effective_config = config if config is not None else JaicpConfig(base_url=BASE, max_retries=0)
    transport = HttpTransport(base_url=BASE, config=effective_config, client=client)
    return ServerLogsService(
        transport,
        monotonic=monotonic,
        sleep=sleep,
        timeout=timeout,
    )


def _entry(message: str, second: int) -> dict[str, str]:
    return {"timestamp": f"2026-12-19T09:33:{second:02d}.000Z", "message": message}


def _batch(
    common: list[dict[str, str]] | None = None,
    runtime: list[dict[str, str]] | None = None,
) -> dict[str, object]:
    return {"commonLogs": common or [], "newRuntimeLogs": runtime or []}


def _stream_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "logStreamUrl": STREAM_URL,
        "botId": "bot-1",
        "clientId": "client-1",
        "emptyClient": False,
    }
    payload.update(overrides)
    return payload


async def test_watch_requests_watch_endpoint_and_returns_stream() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_stream_payload())

    stream = await _service(handler).watch("demo")

    assert len(seen) == 1
    assert seen[0].method == "GET"
    assert seen[0].url.path == WATCH_PATH
    assert dict(seen[0].url.params) == {"projectId": "demo"}
    assert stream.log_stream_url == STREAM_URL
    assert stream.bot_id == "bot-1"
    assert stream.client_id == "client-1"
    assert stream.empty_client is False


async def test_watch_encodes_project_short_name_in_query() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_stream_payload())

    await _service(handler).watch("my project&x=1")

    assert seen[0].url.query == b"projectId=my+project%26x%3D1"


async def test_watch_keeps_extra_fields() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_stream_payload(extraField="kept"))

    stream = await _service(handler).watch("demo")

    assert stream.model_extra == {"extraField": "kept"}


async def test_service_accepts_injected_dependencies() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_stream_payload())

    service = _service(
        handler,
        monotonic=lambda: 0.0,
        sleep=_noop_sleep,
        timeout=_timeout_stub,
    )

    stream = await service.watch("demo")

    assert stream.log_stream_url == STREAM_URL


@pytest.mark.parametrize(
    "project",
    ["", " ", "\t\n", None, 123, ["demo"], b"demo"],
)
async def test_watch_validates_project_short_name_before_request(project: object) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    with pytest.raises(ConfigurationError):
        await _service(handler).watch(project)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (403, AuthenticationError),
        (500, ServerError),
    ],
)
async def test_watch_propagates_http_errors(status: int, expected: type[Exception]) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json={"error": None})

    with pytest.raises(expected):
        await _service(handler).watch("demo")


async def test_watch_maps_broken_json_to_response_decode_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"not-json")

    with pytest.raises(ResponseDecodeError):
        await _service(handler).watch("demo")


@pytest.mark.parametrize(
    "payload",
    [
        [],
        {},
        {"logStreamUrl": 123},
        {"logStreamUrl": "https://evil.example/restapi/serverLogs/v2/1001:stream-1"},
    ],
)
async def test_watch_maps_invalid_response_shape_to_model_decode_error(
    payload: object,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    with pytest.raises(ModelDecodeError) as exc_info:
        await _service(handler).watch("demo")

    assert exc_info.value.model == "ServerLogStream"
    assert "evil.example" not in str(exc_info.value)


def test_iter_logs_returns_iterator_for_stream_and_url_without_requests() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    service = _service(handler)
    stream = ServerLogStream(log_stream_url=STREAM_URL)
    for source in (stream, STREAM_URL):
        for idle_timeout in (5, 0.5):
            iterator = service.iter_logs(source, idle_timeout=idle_timeout)
            assert isinstance(iterator, logs_module.ServerLogIterator)
            assert iterator.__aiter__() is iterator


@pytest.mark.parametrize(
    "idle_timeout",
    [
        0,
        -1,
        -0.5,
        float("nan"),
        float("inf"),
        float("-inf"),
        10**400,
        "5",
        True,
        False,
        None,
        [],
    ],
)
def test_iter_logs_validates_idle_timeout_before_request(idle_timeout: object) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    service = _service(handler)
    with pytest.raises(ConfigurationError):
        service.iter_logs(STREAM_URL, idle_timeout=idle_timeout)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "stream",
    [
        None,
        123,
        b"/restapi/serverLogs/v2/1001:stream-1",
        ["/restapi/serverLogs/v2/1001:stream-1"],
        {"log_stream_url": STREAM_URL},
        "https://evil.example/restapi/serverLogs/v2/1001:stream-1",
        "/restapi/serverLogs/v2/1001:stream-1?secret=1",
        "/api/other/1001:stream-1",
        "",
        "/restapi/serverLogs/v2/1001:stream-1/extra",
    ],
)
def test_iter_logs_validates_stream_before_request(stream: object) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    service = _service(handler)
    with pytest.raises(ConfigurationError):
        service.iter_logs(stream, idle_timeout=10.0)  # type: ignore[arg-type]


def test_iter_logs_revalidates_stream_url_from_model_before_request() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    invalid_stream = ServerLogStream.model_construct(log_stream_url="/api/other/1001:stream-1")
    with pytest.raises(ConfigurationError):
        _service(handler).iter_logs(invalid_stream, idle_timeout=10.0)


async def test_iterator_requests_stream_without_query_and_read_timeout() -> None:
    seen: list[httpx.Request] = []
    request_timeouts: list[dict[str, float]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        request_timeouts.append(dict(request.extensions["timeout"]))
        return httpx.Response(200, json=_batch([_entry("common-1", 1)]))

    clock = _FakeClock()
    timeouts = _TimeoutRecorder()
    config = JaicpConfig(
        base_url=BASE,
        max_retries=0,
        connect_timeout=1.0,
        read_timeout=2.0,
        write_timeout=3.0,
        pool_timeout=4.0,
    )
    service = _service(
        handler,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=timeouts,
        config=config,
    )
    iterator = service.iter_logs(STREAM_URL, idle_timeout=10.0)

    entry = await anext(iterator)

    assert entry.message == "common-1"
    assert len(seen) == 1
    assert seen[0].method == "GET"
    assert seen[0].url.path == STREAM_URL
    assert seen[0].url.query == b""
    assert request_timeouts == [
        {"connect": 1.0, "read": 15.0, "write": 3.0, "pool": 4.0},
    ]
    assert timeouts.durations == [10.0]


async def test_iterator_keeps_config_read_timeout_when_it_is_larger() -> None:
    request_timeouts: list[dict[str, float]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        request_timeouts.append(dict(request.extensions["timeout"]))
        return httpx.Response(200, json=_batch([_entry("common-1", 1)]))

    clock = _FakeClock()
    timeouts = _TimeoutRecorder()
    config = JaicpConfig(
        base_url=BASE,
        max_retries=0,
        connect_timeout=1.0,
        read_timeout=20.0,
        write_timeout=3.0,
        pool_timeout=4.0,
    )
    service = _service(
        handler,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=timeouts,
        config=config,
    )
    iterator = service.iter_logs(STREAM_URL, idle_timeout=10.0)

    await anext(iterator)

    assert request_timeouts == [
        {"connect": 1.0, "read": 20.0, "write": 3.0, "pool": 4.0},
    ]
    assert timeouts.durations == [10.0]


async def test_iterator_returns_batches_in_server_order_and_drains_buffer() -> None:
    batches = [
        _batch([_entry("common-1", 1), _entry("common-2", 2)], [_entry("runtime-1", 3)]),
        _batch([_entry("common-3", 4)], [_entry("runtime-2", 5)]),
    ]
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=batches[len(seen) - 1])

    clock = _FakeClock()
    service = _service(
        handler,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=_timeout_stub,
    )
    iterator = service.iter_logs(ServerLogStream(log_stream_url=STREAM_URL), idle_timeout=10.0)

    first = [await anext(iterator) for _ in range(3)]
    assert [entry.message for entry in first] == ["common-1", "common-2", "runtime-1"]
    assert len(seen) == 1

    remaining = [await anext(iterator) for _ in range(2)]
    assert [entry.message for entry in remaining] == ["common-3", "runtime-2"]
    assert len(seen) == 2
    assert len({entry.message for entry in [*first, *remaining]}) == 5


async def test_iterator_counts_idle_timeout_only_while_waiting_for_new_batch() -> None:
    seen: list[httpx.Request] = []
    batches = [
        _batch([_entry("entry-1", 1), _entry("entry-2", 2)]),
        _batch([_entry("entry-3", 3)]),
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=batches[len(seen) - 1])

    clock = _FakeClock()
    timeouts = _TimeoutRecorder()
    service = _service(
        handler,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=timeouts,
    )
    iterator = service.iter_logs(STREAM_URL, idle_timeout=10.0)

    clock.advance(100.0)
    first = await anext(iterator)
    assert first.message == "entry-1"
    assert timeouts.durations == [10.0]

    clock.advance(20.0)
    second = await anext(iterator)
    assert second.message == "entry-2"
    assert len(seen) == 1
    assert timeouts.durations == [10.0]

    clock.advance(5.0)
    third = await anext(iterator)
    assert third.message == "entry-3"
    assert len(seen) == 2
    assert timeouts.durations == [10.0, 10.0]


async def test_empty_batches_pause_and_stop_at_deadline_without_extra_request() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"commonLogs": [], "newRuntimeLogs": []})

    clock = _FakeClock()
    timeouts = _TimeoutRecorder()
    service = _service(
        handler,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=timeouts,
    )
    iterator = service.iter_logs(STREAM_URL, idle_timeout=2.5)

    with pytest.raises(StopAsyncIteration):
        await anext(iterator)

    assert len(seen) == 3
    assert clock.sleeps == [1.0, 1.0, 0.5]
    assert timeouts.durations == [2.5, 1.5, 0.5]
    assert clock.now == 2.5

    with pytest.raises(StopAsyncIteration):
        await anext(iterator)
    assert len(seen) == 3
    assert timeouts.durations == [2.5, 1.5, 0.5]


async def test_empty_batch_pauses_then_continues_polling_until_records() -> None:
    seen: list[httpx.Request] = []
    batches = [
        _batch(),
        _batch([_entry("entry-1", 1)]),
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=batches[len(seen) - 1])

    clock = _FakeClock()
    timeouts = _TimeoutRecorder()
    service = _service(
        handler,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=timeouts,
    )
    iterator = service.iter_logs(STREAM_URL, idle_timeout=10.0)

    entry = await anext(iterator)

    assert entry.message == "entry-1"
    assert len(seen) == 2
    assert clock.sleeps == [1.0]
    assert timeouts.durations == [10.0, 9.0]


@pytest.mark.parametrize(
    ("timeout", "expect_request"),
    [(_timeout_on_enter, False), (_timeout_on_exit, True)],
)
async def test_timeout_error_stops_iteration_without_error(
    timeout: Callable[[float], AbstractAsyncContextManager[object]],
    expect_request: bool,
) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_batch([_entry("entry-1", 1)]))

    clock = _FakeClock()
    service = _service(
        handler,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=timeout,
    )
    iterator = service.iter_logs(STREAM_URL, idle_timeout=10.0)

    with pytest.raises(StopAsyncIteration):
        await anext(iterator)
    assert len(seen) == (1 if expect_request else 0)

    with pytest.raises(StopAsyncIteration):
        await anext(iterator)
    assert len(seen) == (1 if expect_request else 0)


@pytest.mark.parametrize(
    ("payload", "expected_path"),
    [
        ({"commonLogs": "secret-list"}, "commonLogs"),
        (
            {"commonLogs": [{"timestamp": "bad-secret", "message": "secret-message"}]},
            "commonLogs.0.timestamp",
        ),
        (
            {"newRuntimeLogs": [{"message": "secret-message"}]},
            "newRuntimeLogs.0.timestamp",
        ),
    ],
)
async def test_iterator_propagates_model_decode_error(
    payload: dict[str, object],
    expected_path: str,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    clock = _FakeClock()
    service = _service(
        handler,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=_timeout_stub,
    )
    iterator = service.iter_logs(STREAM_URL, idle_timeout=10.0)

    with pytest.raises(ModelDecodeError) as exc_info:
        await anext(iterator)

    error = exc_info.value
    assert error.model == "ServerLogBatch"
    assert error.field_path == expected_path
    assert "secret" not in str(error)


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (403, AuthenticationError),
        (500, ServerError),
    ],
)
async def test_iterator_propagates_http_errors(
    status: int,
    expected: type[Exception],
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json={"error": None})

    clock = _FakeClock()
    service = _service(
        handler,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=_timeout_stub,
    )
    iterator = service.iter_logs(STREAM_URL, idle_timeout=10.0)

    with pytest.raises(expected):
        await anext(iterator)


async def test_iterator_propagates_network_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom", request=request)

    clock = _FakeClock()
    service = _service(
        handler,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=_timeout_stub,
    )
    iterator = service.iter_logs(STREAM_URL, idle_timeout=10.0)

    with pytest.raises(TransportError):
        await anext(iterator)


async def test_aclose_is_idempotent_clears_buffer_and_stops_iteration() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json=_batch([_entry("entry-1", 1), _entry("entry-2", 2)]),
        )

    clock = _FakeClock()
    iterator = _service(
        handler,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=_timeout_stub,
    ).iter_logs(STREAM_URL, idle_timeout=10.0)

    first = await anext(iterator)
    assert first.message == "entry-1"
    assert len(iterator._buffer) == 1

    await iterator.aclose()
    await iterator.aclose()

    assert len(iterator._buffer) == 0
    with pytest.raises(StopAsyncIteration):
        await anext(iterator)
    assert len(seen) == 1


async def test_aclose_without_active_request_makes_no_requests() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    clock = _FakeClock()
    iterator = _service(
        handler,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=_timeout_stub,
    ).iter_logs(STREAM_URL, idle_timeout=10.0)

    await iterator.aclose()
    await iterator.aclose()

    with pytest.raises(StopAsyncIteration):
        await anext(iterator)


async def test_async_with_closes_iterator_on_normal_exit() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json=_batch([_entry("entry-1", 1), _entry("entry-2", 2)]),
        )

    clock = _FakeClock()
    iterator = _service(
        handler,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=_timeout_stub,
    ).iter_logs(STREAM_URL, idle_timeout=10.0)

    async with iterator as entered:
        assert entered is iterator
        entry = await anext(entered)
        assert entry.message == "entry-1"

    with pytest.raises(StopAsyncIteration):
        await anext(iterator)
    assert len(seen) == 1


async def test_async_with_closes_iterator_on_exception() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json=_batch([_entry("entry-1", 1), _entry("entry-2", 2)]),
        )

    clock = _FakeClock()
    iterator = _service(
        handler,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=_timeout_stub,
    ).iter_logs(STREAM_URL, idle_timeout=10.0)

    with pytest.raises(RuntimeError, match="boom"):
        async with iterator as entered:
            entry = await anext(entered)
            assert entry.message == "entry-1"
            raise RuntimeError("boom")

    with pytest.raises(StopAsyncIteration):
        await anext(iterator)
    assert len(seen) == 1


async def test_aclose_from_other_task_cancels_pending_request_and_awaits_it() -> None:
    started = asyncio.Event()
    request_cancelled = asyncio.Event()
    request_finished = asyncio.Event()
    request_task: asyncio.Task[object] | None = None

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal request_task
        request_task = asyncio.current_task()
        started.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            request_cancelled.set()
            raise
        finally:
            request_finished.set()
        raise AssertionError("запрос должен быть отменён")

    clock = _FakeClock()
    iterator = _service(
        handler,  # type: ignore[arg-type]
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=asyncio.timeout,
    ).iter_logs(STREAM_URL, idle_timeout=60.0)

    anext_task = asyncio.create_task(iterator.__anext__())
    await started.wait()

    assert request_task is not None
    assert request_task is not anext_task

    await iterator.aclose()

    assert request_cancelled.is_set()
    assert request_finished.is_set()
    with pytest.raises(StopAsyncIteration):
        await anext_task
    assert not anext_task.cancelled()


async def test_aclose_after_completed_request_before_anext_resume_stops_iteration() -> None:
    close_task: asyncio.Task[None] | None = None

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal close_task
        close_task = asyncio.create_task(iterator.aclose())
        return httpx.Response(200, json=_batch([_entry("entry-1", 1)]))

    clock = _FakeClock()
    iterator = _service(
        handler,  # type: ignore[arg-type]
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=asyncio.timeout,
    ).iter_logs(STREAM_URL, idle_timeout=60.0)

    with pytest.raises(StopAsyncIteration):
        await anext(iterator)

    assert close_task is not None
    await close_task

    with pytest.raises(StopAsyncIteration):
        await anext(iterator)


@pytest.mark.parametrize("outcome", ["transport", "http", "decode"])
async def test_aclose_before_anext_resume_converts_request_failure_to_stop(
    outcome: str,
) -> None:
    close_task: asyncio.Task[None] | None = None

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal close_task
        close_task = asyncio.create_task(iterator.aclose())
        if outcome == "transport":
            raise httpx.ConnectError("boom", request=request)
        if outcome == "http":
            return httpx.Response(500, json={"error": None})
        return httpx.Response(200, content=b"not-json")

    clock = _FakeClock()
    iterator = _service(
        handler,  # type: ignore[arg-type]
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=asyncio.timeout,
    ).iter_logs(STREAM_URL, idle_timeout=60.0)

    with pytest.raises(StopAsyncIteration):
        await anext(iterator)

    assert close_task is not None
    await close_task

    with pytest.raises(StopAsyncIteration):
        await anext(iterator)


async def test_external_cancellation_propagates_and_awaits_request_task() -> None:
    started = asyncio.Event()
    request_cancelled = asyncio.Event()
    request_finished = asyncio.Event()
    request_tasks: list[asyncio.Task[object] | None] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        request_tasks.append(asyncio.current_task())
        started.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            request_cancelled.set()
            raise
        finally:
            request_finished.set()
        raise AssertionError("запрос должен быть отменён")

    clock = _FakeClock()
    iterator = _service(
        handler,  # type: ignore[arg-type]
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        timeout=asyncio.timeout,
    ).iter_logs(STREAM_URL, idle_timeout=60.0)

    anext_task = asyncio.create_task(iterator.__anext__())
    await started.wait()

    assert len(request_tasks) == 1
    assert request_tasks[0] is not None
    assert request_tasks[0] is not anext_task

    anext_task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await anext_task
    assert anext_task.cancelled()
    assert request_cancelled.is_set()
    assert request_finished.is_set()
