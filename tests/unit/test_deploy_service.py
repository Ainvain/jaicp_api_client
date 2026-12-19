"""Тесты DeployService: запуск, ожидание и классификация ошибок публикации."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import (
    ConfigurationError,
    DeployPlatformError,
    DeploySyntaxError,
    DeployTestsFailedError,
    DeployTimeoutError,
    ModelDecodeError,
    ResponseDecodeError,
)
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.deploy import DeployHandle, DeployRequest
from jaicp_api_client.services.deploy import DeployService

DEPLOY_PATH = "/api/v1/async/bot-channels/deploy"


class Api:
    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.response: Any = None

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        spec = self.response
        if callable(spec):
            result = spec(request)
            if isinstance(result, httpx.Response):
                return result
            if isinstance(result, list):
                return httpx.Response(200, json={"response": result})
            return httpx.Response(200, json={"response": result})
        if isinstance(spec, httpx.Response):
            spec.request = request
            return spec
        return httpx.Response(200, json={"response": spec})


async def _make(
    api: Api, **config_overrides: Any
) -> tuple[DeployService, HttpTransport, httpx.AsyncClient]:
    base = "https://jaicp.example"
    config = JaicpConfig(base_url=base, **config_overrides)
    client = httpx.AsyncClient(transport=httpx.MockTransport(api.handler), base_url=base)
    transport = HttpTransport(base_url=base, config=config, client=client)
    return DeployService(transport), transport, client


def _json_body(request: httpx.Request) -> Any:
    return json.loads(request.content)


async def test_deploy_posts_request_and_reads_request_id_header() -> None:
    api = Api()
    api.response = lambda request: httpx.Response(200, headers={"Z-Request-id": "req-1"})
    service, _, client = await _make(api)
    request = DeployRequest(
        project_short_name="demo",
        bot_id="demo-bot",
        force_deploy=True,
        skip_notifications=True,
        skip_tests=True,
        run_tests_in_background=True,
    )
    async with client:
        handle = await service.deploy(request)

    assert isinstance(handle, DeployHandle)
    assert handle.request_id == "req-1"
    sent = api.requests[0]
    assert sent.method == "POST"
    assert sent.url.path == DEPLOY_PATH
    assert _json_body(sent) == {
        "projectShortName": "demo",
        "botId": "demo-bot",
        "forceDeploy": True,
        "skipNotifications": True,
        "skipTests": True,
        "runTestsInBackground": True,
    }


async def test_deploy_accepts_lowercase_request_id_header() -> None:
    api = Api()
    api.response = lambda request: httpx.Response(200, headers={"z-request-id": "req-lower"})
    service, _, client = await _make(api)
    async with client:
        handle = await service.deploy(DeployRequest(project_short_name="demo", bot_id="demo-bot"))

    assert handle.request_id == "req-lower"


@pytest.mark.parametrize("headers", [{}, {"Z-Request-id": ""}, {"Z-Request-id": "   "}])
async def test_deploy_missing_request_id_raises_decode_error(headers: dict[str, str]) -> None:
    api = Api()
    api.response = lambda request: httpx.Response(200, headers=headers)
    service, _, client = await _make(api)
    async with client:
        with pytest.raises(ResponseDecodeError) as info:
            await service.deploy(DeployRequest(project_short_name="demo", bot_id="demo-bot"))

    assert info.value.method == "POST"
    assert info.value.url == DEPLOY_PATH
    assert "req" not in str(info.value)


@pytest.mark.parametrize(
    ("project_short_name", "bot_id"),
    [("", "demo-bot"), ("   ", "demo-bot"), ("demo", ""), ("demo", "   ")],
)
async def test_deploy_validates_inputs_before_requests(
    project_short_name: str, bot_id: str
) -> None:
    api = Api()
    service, _, client = await _make(api)
    async with client:
        with pytest.raises(ConfigurationError):
            await service.deploy(
                DeployRequest(project_short_name=project_short_name, bot_id=bot_id)
            )

    assert api.requests == []


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def _event(request_id: str = "req-1", **payload_overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "botId": "demo-bot",
        "taskId": 42,
        "status": "ok",
        "refType": "branch",
        "refValue": "master",
        "revisionComment": "commit",
        "revisionHash": "1797666798220",
        "startDate": 1797666799012,
        "finishDate": 1797666799866,
        "output": "ok output",
    }
    payload.update(payload_overrides)
    return {
        "isOk": True,
        "requestId": request_id,
        "isAsync": True,
        "requestTime": "2026-12-19 07:52:09.346",
        "responseTime": "2026-12-19 07:52:09.545",
        "payload": payload,
        "error": None,
    }


def _sequence(*responses: list[dict[str, Any]]) -> Any:
    queue = list(responses)

    def handler(request: httpx.Request) -> Any:
        return queue.pop(0) if queue else []

    return handler


async def test_wait_for_deploy_polls_and_returns_ok_result() -> None:
    api = Api()
    api.response = _sequence([], [_event()])
    service, transport, client = await _make(api)
    clock = FakeClock()
    service = DeployService(transport, sleep=clock.sleep, monotonic=clock.monotonic)
    async with client:
        result = await service.wait_for_deploy("req-1", timeout=5, poll_interval=2)

    assert result.status == "ok"
    assert result.bot_id == "demo-bot"
    assert result.task_id == 42
    assert clock.sleeps == [2]
    assert len(api.requests) == 2
    for request in api.requests:
        assert request.method == "GET"
        assert request.url.path == "/api/v1/async/events"
        assert request.url.params["requestId"] == "req-1"
        assert request.url.params["timeout"] == "2"


async def test_wait_for_deploy_raises_syntax_error_with_issues() -> None:
    api = Api()
    output = (
        "src/main.sc:1:1 Theme must be specified before any state: tag\n"
        "src/main.sc:1:1 Theme must be specified before any state: tag\n"
        "noise line\n"
        "DEPLOY FAILED!"
    )
    api.response = _sequence([_event(status="deployFailed", output=output)])
    service, transport, client = await _make(api)
    clock = FakeClock()
    service = DeployService(transport, sleep=clock.sleep, monotonic=clock.monotonic)
    async with client:
        with pytest.raises(DeploySyntaxError) as info:
            await service.wait_for_deploy("req-1")

    exc = info.value
    assert exc.request_id == "req-1"
    assert exc.task_id == 42
    assert exc.status == "deployFailed"
    assert exc.output == output
    assert len(exc.issues) == 1
    issue = exc.issues[0]
    assert (issue.file, issue.line, issue.column) == ("src/main.sc", 1, 1)
    assert issue.message == "Theme must be specified before any state: tag"
    assert "Theme must be specified" not in str(exc)
    assert "Theme must be specified" not in repr(exc)


async def test_wait_for_deploy_syntax_error_with_unknown_output_gives_empty_issues() -> None:
    api = Api()
    api.response = _sequence([_event(status="deployFailed", output="DEPLOY FAILED!")])
    service, transport, client = await _make(api)
    service = DeployService(
        transport,
        sleep=FakeClock().sleep,
        monotonic=FakeClock().monotonic,
    )
    async with client:
        with pytest.raises(DeploySyntaxError) as info:
            await service.wait_for_deploy("req-1")

    assert info.value.issues == []


async def test_wait_for_deploy_raises_test_failed_error_with_parsed_errors() -> None:
    api = Api()
    output = (
        "test.xml -> \n"
        "\tError in test-case 'fail' at line 1: Missed answer: \n"
        "\tError in test-case 'fail' at line 1: Missed answer: \n"
        "other.xml ->\n"
        "\tError in test-case 'second' at line 3: Other failure\n"
        "\nFAILED. 2 errors over 2 test cases.\n\nDEPLOY FAILED."
    )
    api.response = _sequence([_event(status="testFailed", output=output)])
    service, transport, client = await _make(api)
    service = DeployService(
        transport,
        sleep=FakeClock().sleep,
        monotonic=FakeClock().monotonic,
    )
    async with client:
        with pytest.raises(DeployTestsFailedError) as info:
            await service.wait_for_deploy("req-1")

    exc = info.value
    assert exc.status == "testFailed"
    assert exc.task_id == 42
    assert exc.output == output
    assert [(e.file, e.test_case, e.line, e.message) for e in exc.test_errors] == [
        ("test.xml", "fail", 1, "Missed answer:"),
        ("other.xml", "second", 3, "Other failure"),
    ]
    assert "Missed answer" not in str(exc)
    assert "Missed answer" not in repr(exc)


@pytest.mark.parametrize(
    ("event_kwargs", "expected_code", "expected_message"),
    [
        (
            {"isOk": False, "error": {"error": "deploy.bad", "message": "boom"}},
            "deploy.bad",
            "boom",
        ),
        (
            {"isOk": True, "error": {"error": 123, "message": ["bad-type"]}},
            None,
            None,
        ),
        ({"isOk": True, "error": "str-error"}, None, "str-error"),
        ({"isOk": True, "error": {}}, None, None),
        ({"isOk": True, "error": ""}, None, None),
        ({"isOk": True, "payload": None}, None, None),
        ({"isOk": True, "payload": "not-a-dict"}, None, None),
        ({"isOk": True, "payload": {"botId": "b", "taskId": 1, "status": "unknown"}}, None, None),
    ],
)
async def test_wait_for_deploy_platform_errors(
    event_kwargs: dict[str, Any], expected_code: str | None, expected_message: str | None
) -> None:
    api = Api()
    event = _event()
    event.update(event_kwargs)
    if "payload" in event_kwargs and event_kwargs["payload"] is None:
        event.pop("payload", None)
    api.response = _sequence([event])
    service, transport, client = await _make(api)
    service = DeployService(
        transport,
        sleep=FakeClock().sleep,
        monotonic=FakeClock().monotonic,
    )
    async with client:
        with pytest.raises(DeployPlatformError) as info:
            await service.wait_for_deploy("req-1")

    exc = info.value
    assert exc.request_id == "req-1"
    assert exc.error_code == expected_code
    assert exc.error_message == expected_message
    for secret in ("boom", "str-error", "not-a-dict", "bad-type"):
        assert secret not in str(exc)
        assert secret not in repr(exc)


async def test_wait_for_deploy_unknown_status_is_platform_error() -> None:
    api = Api()
    api.response = _sequence(
        [_event(status="cancelled", taskId=7, output="secret-platform-output")]
    )
    service, transport, client = await _make(api)
    service = DeployService(
        transport,
        sleep=FakeClock().sleep,
        monotonic=FakeClock().monotonic,
    )
    async with client:
        with pytest.raises(DeployPlatformError) as info:
            await service.wait_for_deploy("req-1")

    exc = info.value
    assert exc.status == "cancelled"
    assert exc.task_id == 7
    assert exc.output == "secret-platform-output"
    assert "secret-platform-output" not in str(exc)
    assert "secret-platform-output" not in repr(exc)


async def test_wait_for_deploy_missing_status_raises_model_decode_error() -> None:
    api = Api()
    event = _event()
    del event["payload"]["status"]
    api.response = _sequence([event])
    service, transport, client = await _make(api)
    service = DeployService(
        transport,
        sleep=FakeClock().sleep,
        monotonic=FakeClock().monotonic,
    )
    async with client:
        with pytest.raises(ModelDecodeError):
            await service.wait_for_deploy("req-1")


async def test_wait_for_deploy_filters_request_id_and_uses_first_matching() -> None:
    api = Api()
    first = _event(request_id="other", status="deployFailed")
    matching_ok = _event(taskId=1, status="ok")
    matching_failed = _event(taskId=2, status="testFailed", output="secret")
    api.response = _sequence([first], [first, matching_ok, matching_failed])
    service, transport, client = await _make(api)
    clock = FakeClock()
    service = DeployService(transport, sleep=clock.sleep, monotonic=clock.monotonic)
    async with client:
        result = await service.wait_for_deploy("req-1", timeout=10, poll_interval=1)

    assert result.task_id == 1
    assert result.status == "ok"
    assert clock.sleeps == [1]
    assert len(api.requests) == 2


async def test_wait_for_deploy_accepts_event_without_is_async() -> None:
    api = Api()
    event = _event()
    del event["isAsync"]
    api.response = _sequence([event])
    service, transport, client = await _make(api)
    service = DeployService(
        transport,
        sleep=FakeClock().sleep,
        monotonic=FakeClock().monotonic,
    )
    async with client:
        result = await service.wait_for_deploy("req-1")

    assert result.status == "ok"


async def test_wait_for_deploy_timeout_does_not_oversleep() -> None:
    api = Api()
    api.response = []
    service, transport, client = await _make(api)
    clock = FakeClock()
    service = DeployService(transport, sleep=clock.sleep, monotonic=clock.monotonic)
    async with client:
        with pytest.raises(DeployTimeoutError) as info:
            await service.wait_for_deploy("req-1", timeout=3, poll_interval=2)

    assert info.value.request_id == "req-1"
    assert info.value.timeout == 3
    assert clock.sleeps == [2, 1]
    assert len(api.requests) == 3


async def test_wait_for_deploy_validates_before_requests() -> None:
    api = Api()
    service, _, client = await _make(api)
    async with client:
        for kwargs in (
            {"request_id": "", "timeout": 1, "poll_interval": 1},
            {"request_id": "   ", "timeout": 1, "poll_interval": 1},
            {"request_id": "req-1", "timeout": 0, "poll_interval": 1},
            {"request_id": "req-1", "timeout": -1, "poll_interval": 1},
            {"request_id": "req-1", "timeout": True, "poll_interval": 1},
            {"request_id": "req-1", "timeout": 1, "poll_interval": 0},
            {"request_id": "req-1", "timeout": 1, "poll_interval": -0.5},
            {"request_id": 123, "timeout": 1, "poll_interval": 1},
        ):
            with pytest.raises(ConfigurationError):
                await service.wait_for_deploy(**kwargs)  # type: ignore[arg-type]

    assert api.requests == []


def test_deploy_service_exported_from_services_package() -> None:
    import jaicp_api_client.services as services

    assert "DeployService" in services.__all__
    assert services.DeployService is DeployService


async def test_wait_for_deploy_uses_minimum_one_second_long_poll() -> None:
    api = Api()
    api.response = _sequence([], [_event()])
    service, transport, client = await _make(api)
    clock = FakeClock()
    service = DeployService(transport, sleep=clock.sleep, monotonic=clock.monotonic)
    async with client:
        result = await service.wait_for_deploy("req-1", timeout=5, poll_interval=0.5)

    assert result.status == "ok"
    assert [request.url.params["timeout"] for request in api.requests] == ["1", "1"]
    assert clock.sleeps == [0.5]


async def test_wait_for_deploy_ceil_poll_interval_for_long_poll_timeout() -> None:
    api = Api()
    api.response = _sequence([], [_event()])
    service, transport, client = await _make(api)
    clock = FakeClock()
    service = DeployService(transport, sleep=clock.sleep, monotonic=clock.monotonic)
    async with client:
        result = await service.wait_for_deploy("req-1", timeout=10, poll_interval=1.5)

    assert result.status == "ok"
    assert [request.url.params["timeout"] for request in api.requests] == ["2", "2"]


async def test_wait_for_deploy_parses_test_message_ending_with_arrow() -> None:
    api = Api()
    output = "Error in test-case 'x' at line 1: message ->\nDEPLOY FAILED."
    api.response = _sequence([_event(status="testFailed", output=output)])
    service, transport, client = await _make(api)
    clock = FakeClock()
    service = DeployService(transport, sleep=clock.sleep, monotonic=clock.monotonic)
    async with client:
        with pytest.raises(DeployTestsFailedError) as info:
            await service.wait_for_deploy("req-1")

    assert [(e.file, e.test_case, e.line, e.message) for e in info.value.test_errors] == [
        (None, "x", 1, "message ->")
    ]
