"""Тесты моделей деплоя и Async API."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from jaicp_api_client.errors import ModelDecodeError
from jaicp_api_client.models.base import parse_into
from jaicp_api_client.models.deploy import (
    AsyncEvent,
    DeployHandle,
    DeploymentResult,
    DeployRequest,
    DeploySyntaxIssue,
    DeployTestError,
)


def _deploy_payload(**overrides: Any) -> dict[str, Any]:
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
        "output": "secret-output-value",
        "userId": 1001,
        "userLogin": "user@example.invalid",
    }
    payload.update(overrides)
    return payload


def _event_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "isOk": True,
        "requestId": "req-1",
        "isAsync": True,
        "requestTime": "2026-12-19 07:52:09.346",
        "responseTime": "2026-12-19 07:52:09.545",
        "payload": _deploy_payload(),
        "error": None,
    }
    payload.update(overrides)
    return payload


def test_deploy_request_dump_uses_all_camel_case_fields() -> None:
    request = DeployRequest(project_short_name="demo", bot_id="demo-bot")

    assert request.model_dump(by_alias=True) == {
        "projectShortName": "demo",
        "botId": "demo-bot",
        "forceDeploy": False,
        "skipNotifications": False,
        "skipTests": False,
        "runTestsInBackground": False,
    }


def test_deployment_result_parses_dates_and_hides_output_in_text() -> None:
    result = parse_into(DeploymentResult, _deploy_payload())

    assert result.bot_id == "demo-bot"
    assert result.task_id == 42
    assert result.status == "ok"
    assert result.ref_type == "branch"
    assert result.start_date == datetime.fromtimestamp(1797666799012 / 1000, tz=UTC)
    assert result.finish_date == datetime.fromtimestamp(1797666799866 / 1000, tz=UTC)
    assert result.output == "secret-output-value"
    assert result.model_extra == {"userId": 1001, "userLogin": "user@example.invalid"}
    for text in (repr(result), str(result)):
        assert "secret-output-value" not in text
        assert "user@example.invalid" not in text
        assert "demo-bot" in text
        assert "status='ok'" in text


def test_deployment_result_treats_zero_dates_as_none() -> None:
    result = parse_into(DeploymentResult, _deploy_payload(startDate=0, finishDate=0))

    assert result.start_date is None
    assert result.finish_date is None


@pytest.mark.parametrize("bad_date", [True, "2026-12-19"])
def test_deployment_result_rejects_bad_dates_without_values(bad_date: object) -> None:
    with pytest.raises(ModelDecodeError) as info:
        parse_into(DeploymentResult, _deploy_payload(startDate=bad_date))

    assert "2026-12-19" not in str(info.value)
    assert info.value.model == "DeploymentResult"


def test_deployment_result_requires_status() -> None:
    payload = _deploy_payload()
    del payload["status"]

    with pytest.raises(ModelDecodeError):
        parse_into(DeploymentResult, payload)


def test_async_event_parses_dates_and_accepts_various_payloads() -> None:
    event = parse_into(AsyncEvent, _event_payload())

    assert event.is_ok is True
    assert event.request_id == "req-1"
    assert event.is_async is True
    assert event.request_time == datetime(2026, 12, 19, 7, 52, 9, 346000, tzinfo=UTC)
    assert event.request_time is not None and event.request_time.tzinfo is UTC
    assert event.payload == _deploy_payload()
    assert event.error is None

    for payload in (None, ["a"], "text", 42):
        parsed = parse_into(AsyncEvent, _event_payload(payload=payload))
        assert parsed.payload == payload


def test_async_event_date_validator_converts_offset_to_utc() -> None:
    event = parse_into(
        AsyncEvent,
        _event_payload(
            requestTime="2026-12-19T10:52:09.346+03:00",
            responseTime="2026-12-19T07:52:09+00:00",
        ),
    )

    assert event.request_time == datetime(2026, 12, 19, 7, 52, 9, 346000, tzinfo=UTC)
    assert event.request_time is not None and event.request_time.tzinfo is UTC
    assert event.response_time == datetime(2026, 12, 19, 7, 52, 9, tzinfo=UTC)
    assert event.response_time is not None and event.response_time.tzinfo is UTC


def test_deployment_result_rejects_out_of_range_date_without_raw_value() -> None:
    with pytest.raises(ModelDecodeError) as info:
        parse_into(DeploymentResult, _deploy_payload(startDate=10**100))

    assert "1000000" not in str(info.value)
    assert info.value.model == "DeploymentResult"


def test_async_event_date_validator_handles_empty_and_invalid() -> None:
    event = parse_into(AsyncEvent, _event_payload(requestTime="", responseTime="   "))
    assert event.request_time is None
    assert event.response_time is None

    with pytest.raises(ModelDecodeError) as info:
        parse_into(AsyncEvent, _event_payload(requestTime="not-a-date"))
    assert "not-a-date" not in str(info.value)


@pytest.mark.parametrize("error", [{"error": "code", "message": "msg"}, "boom", None])
def test_async_event_accepts_dict_string_or_none_error(error: object) -> None:
    event = parse_into(AsyncEvent, _event_payload(error=error))
    assert event.error == error


@pytest.mark.parametrize("bad_error", [42, ["x"], True])
def test_async_event_rejects_invalid_error_type(bad_error: object) -> None:
    with pytest.raises(ModelDecodeError):
        parse_into(AsyncEvent, _event_payload(error=bad_error))


def test_async_event_repr_and_str_hide_payload_and_error() -> None:
    event = parse_into(
        AsyncEvent,
        _event_payload(
            payload={"output": "secret-output-value", "userLogin": "user@example.invalid"},
            error={"error": "code", "message": "secret-error-message"},
        ),
    )

    for text in (repr(event), str(event)):
        assert "secret-output-value" not in text
        assert "user@example.invalid" not in text
        assert "secret-error-message" not in text
        assert "req-1" in text


def test_deploy_handle_issue_and_test_error_models() -> None:
    handle = parse_into(DeployHandle, {"requestId": "req-1"})
    issue = parse_into(
        DeploySyntaxIssue,
        {"file": "src/main.sc", "line": 1, "column": 2, "message": "bad syntax"},
    )
    test_error = parse_into(
        DeployTestError,
        {"file": "test.xml", "testCase": "fail", "line": 3, "message": "missed answer"},
    )

    assert handle.request_id == "req-1"
    assert issue.file == "src/main.sc" and issue.column == 2
    assert test_error.test_case == "fail" and test_error.line == 3


def test_deploy_models_are_exported_from_models_package() -> None:
    import jaicp_api_client.models as models

    expected = {
        "AsyncEvent",
        "DeployHandle",
        "DeployRequest",
        "DeploySyntaxIssue",
        "DeployTestError",
        "DeploymentResult",
    }
    assert expected <= set(models.__all__)
    for name in expected:
        assert getattr(models, name) is not None
