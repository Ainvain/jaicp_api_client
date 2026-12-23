"""Проверки безопасной сериализации и ошибок MCP-сервера."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

import pytest

pytest.importorskip("mcp")

from mcp.server.fastmcp.exceptions import ToolError
from mcp_server.serialization import (
    mask_sensitive_text,
    to_jsonable,
    tool_error,
    validate_model,
    validate_type,
)

from jaicp_api_client import (
    AnalyticsFilter,
    ApiError,
    AsyncEvent,
    Channel,
    ChatState,
    ConfigurationError,
    DeploymentResult,
    DeploySyntaxError,
    DeploySyntaxIssue,
    DeployTestError,
    DeployTestsFailedError,
    EntityRecordInput,
    NlpTrainingError,
    ProjectCreate,
    ProjectSortField,
    ReportTask,
    Secret,
    TrainingStatus,
)
from jaicp_api_client.models.base import ApiModel

SECRET_TOKEN = "secret-token-value"  # pragma: allowlist secret
SECRET_CHANNEL = "channel-secret-value"  # pragma: allowlist secret


def test_to_jsonable_masks_secret_and_recurses() -> None:
    state = ChatState(root={"nested": [Secret(SECRET_TOKEN), {"ok": True}]})
    result = to_jsonable(state)
    assert result == {"root": {"nested": ["<secret>", {"ok": True}]}}


def test_to_jsonable_skips_model_extra() -> None:
    class Model(ApiModel):
        name: str

    value = Model.model_validate({"name": "demo", "extraSecret": SECRET_TOKEN})
    assert to_jsonable(value) == {"name": "demo"}


def test_to_jsonable_masks_raw_channel_custom_data() -> None:
    channel = Channel(
        id=1,
        bot_id="bot",
        channel_name="demo",
        channel_type="CHAT_API",
        is_auto_deploy=False,
        is_removed=False,
        is_auto_created=False,
        is_blocked=False,
        creation_time=datetime(2026, 1, 1, tzinfo=UTC),
        modification_time=datetime(2026, 1, 1, tzinfo=UTC),
        created_by=1,
        custom_data=f"token={SECRET_TOKEN}",
        access_token=Secret(SECRET_CHANNEL),
    )
    result = to_jsonable(channel)
    assert result["custom_data"] == "<скрыто>"
    assert result["access_token"] == "<secret>"
    assert SECRET_CHANNEL not in str(result)


def test_to_jsonable_omits_sensitive_fields() -> None:
    deploy = DeploymentResult(status="ok", output="userLogin=secret")
    assert "output" not in to_jsonable(deploy)

    event = AsyncEvent(is_ok=True, request_id="req-1", payload={"secret": "x"}, error="err")
    serialized_event = to_jsonable(event)
    assert "payload" not in serialized_event and "error" not in serialized_event

    status = TrainingStatus(training_status="FAILED", last_error="raw error")
    assert "last_error" not in to_jsonable(status)

    task = ReportTask(
        task_id="t1",
        account_id=1,
        creation_time=datetime(2026, 1, 1, tzinfo=UTC),
        status="COMPLETED",
        report_type="SESSIONS",
        file_url="https://<host>/file",
    )
    assert "file_url" not in to_jsonable(task)


def test_to_jsonable_datetime_and_enum() -> None:
    moment = datetime(2026, 1, 2, 3, 4, tzinfo=UTC)
    assert to_jsonable({"date": moment, "sort": ProjectSortField.NAME}) == {
        "date": "2026-01-02T03:04:00+00:00",
        "sort": "name",
    }


def test_tool_error_hides_api_url_and_body() -> None:
    exc = ApiError(
        "HTTP 403 для GET https://<host>/restapi/serverLogs/v2/1:2",
        status_code=403,
        method="GET",
        url="https://<host>/restapi/serverLogs/v2/1:2",
        body="body-secret-value",
    )
    error = tool_error(exc)
    assert isinstance(error, ToolError)
    text = str(error)
    assert "403" in text
    assert "serverLogs" not in text
    assert "body-secret-value" not in text


def test_tool_error_deploy_errors_include_structured_details() -> None:
    syntax = DeploySyntaxError(
        "ошибка",
        issues=[DeploySyntaxIssue(file="main.sc", line=1, column=2, message="bad syntax")],
    )
    assert "bad syntax" in str(tool_error(syntax))
    failed = DeployTestsFailedError(
        "провал", test_errors=[DeployTestError(test_case="test hello", message="failed")]
    )
    assert "test hello" in str(tool_error(failed))


def test_tool_error_training_does_not_leak_last_error() -> None:
    exc = NlpTrainingError(
        "обучение не удалось",
        status=TrainingStatus(training_status="FAILED", last_error="raw-secret-error"),
        last_error="raw-secret-error",
    )
    text = str(tool_error(exc))
    assert "raw-secret-error" not in text
    assert "FAILED" in text


def test_tool_error_masks_known_secrets_in_configuration_error() -> None:
    error = tool_error(ConfigurationError(f"неверно: token {SECRET_TOKEN}"), secrets=[SECRET_TOKEN])
    assert SECRET_TOKEN not in str(error)


def test_tool_error_validation_error_has_no_input_value() -> None:
    with pytest.raises(ToolError) as info:
        validate_model(ProjectCreate, {"name": 123, "secret_field": SECRET_TOKEN})
    assert SECRET_TOKEN not in str(info.value)
    with pytest.raises(ToolError) as info:
        validate_model(ProjectCreate, {"bad": {"token": SECRET_TOKEN}})
    assert SECRET_TOKEN not in str(info.value)


def test_validate_model_and_type_success() -> None:
    project = validate_model(ProjectCreate, {"name": "demo"})
    assert project.name == "demo"
    records = validate_type(
        list[EntityRecordInput], [{"type": "synonyms", "rule": ["a"], "value": "b"}]
    )
    assert records[0].value == "b"
    filters = validate_type(
        list[AnalyticsFilter], [{"type": "TEXT", "key": "MESSAGE_TEXT", "values": ["hi"]}]
    )
    assert filters[0].key == "MESSAGE_TEXT"


def test_validate_type_error_has_no_input_value() -> None:
    with pytest.raises(ToolError) as info:
        validate_type(list[EntityRecordInput], [{"type": "synonyms", "value": SECRET_TOKEN}])
    assert SECRET_TOKEN not in str(info.value)


def test_mask_sensitive_text_replaces_longest_first() -> None:
    text = "a=abc b=abcdef"
    assert mask_sensitive_text(text, ["abc", "abcdef"]) == "a=*** b=***"


def test_tool_error_logs_only_exception_type(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.ERROR, logger="mcp_server"):
        error = tool_error(RuntimeError("secret-message-value"))
    assert "RuntimeError" in str(error)
    assert "secret-message-value" not in str(error)
    assert "RuntimeError" in caplog.text
    assert "secret-message-value" not in caplog.text
