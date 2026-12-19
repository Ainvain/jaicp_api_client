"""Тесты моделей фильтров, запросов и задач Reporter API."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime

import pytest
from pydantic import TypeAdapter, ValidationError

from jaicp_api_client.models.reporter import (
    ANALYTICS_SECTIONS,
    AUTOMATION_STATUS_OPTIONS,
    INTERVAL_TYPES,
    REPORT_FILE_TYPES,
    REPORT_FILTER_KEYS,
    REPORT_TASK_STATUSES,
    TRANSFER_TO_OPERATOR_METHODS,
    TRANSFER_TO_OPERATOR_OPTIONS,
    AnalyticsFilter,
    CheckboxFilter,
    CompositeFilter,
    CompositeOption,
    CustomFieldsInResponseFilter,
    DailyReportRequest,
    DateTimeRangeFilter,
    NumericRangeFilter,
    RadioFilter,
    ReportHandle,
    ReportRequest,
    ReportSettings,
    ReportTask,
    ReportTaskList,
    TextFilter,
    TreeFilter,
    parse_report_datetime,
)


def test_reporter_constants_match_known_values() -> None:
    assert ANALYTICS_SECTIONS == (
        "CLIENTS",
        "SESSIONS",
        "CLIENTS_DIALOGS",
        "REPORTS_ACTIVITY",
        "REPORTS_EFFICIENCY",
        "REPORTS_SESSION_TOPIC",
        "REPORTS_SESSION_RESULT",
        "REPORTS_SCENARIO_ACTION",
    )
    assert REPORT_FILTER_KEYS == (
        "SESSION_ID",
        "SESSION_START_TIME",
        "SESSION_END_TIME",
        "SESSION_LABELS",
        "SESSION_RESULT",
        "INITIATOR",
        "CALL_TASK_ID",
        "CHANNEL_TYPE",
        "BOT_ID",
        "CLIENT_ID_OR_NAME",
        "CLIENT_JOIN_TIME",
        "CLIENT_LAST_ACTIVITY_TIME",
        "MESSAGE_TYPE",
        "MESSAGE_TIME",
        "MESSAGE_TEXT",
        "ANSWER_TEXT",
        "MESSAGE_OR_ANSWER_TEXT",
        "MESSAGE_COUNT",
        "LOG_LABELS",
        "COMMENT_TEXT",
        "NLP_CLASS",
        "NLP_STATE",
        "INTENT",
        "TRANSFER_TO_OPERATOR",
        "WITHOUT_EMPTY_SESSIONS",
        "WITHOUT_EMPTY_MESSAGES",
        "CUSTOM_FIELDS_IN_RESPONSE",
        "EXCEPTION_EXISTENCE",
        "SESSION_DATA",
        "STATE_ROUTES",
        "TEXT_CAMPAIGN_ID",
        "TEXT_CAMPAIGN_RESULT",
        "SESSION_TOPIC",
        "SCENARIO_ACTION",
        "PERIOD",
        "CHANNEL_NAME",
        "BOT_REPLIES",
        "CLIENT_TYPE",
        "AUTOMATION_STATUS",
        "NPS",
        "WITHOUT_TEST_SESSIONS",
    )
    assert REPORT_FILE_TYPES == ("XLSX", "CSV")
    assert REPORT_TASK_STATUSES == (
        "CREATED",
        "STARTED",
        "STOPPED",
        "COMPLETED",
        "FAILED",
        "DELETED",
    )
    assert INTERVAL_TYPES == ("HOUR", "DAY", "WEEK", "MONTH", "QUARTER", "YEAR")
    assert TRANSFER_TO_OPERATOR_METHODS == ("SWITCH", "TEXT")
    assert TRANSFER_TO_OPERATOR_OPTIONS == ("ANY", "WITH_TRANSFER", "WITHOUT_TRANSFER")
    assert AUTOMATION_STATUS_OPTIONS == ("YES", "NO", "UNDEFINED")


def test_text_filter_dump_uses_type_and_camel_case() -> None:
    filter_ = TextFilter(key="MESSAGE_TEXT", values=["hello", "мир"])

    assert filter_.model_dump(mode="json", by_alias=True, exclude_none=True) == {
        "key": "MESSAGE_TEXT",
        "type": "TEXT",
        "values": ["hello", "мир"],
        "comparisonType": "NOT_IMPORTANT",
        "isCaseSensitive": False,
    }


def test_checkbox_filter_dump_and_empty_options() -> None:
    filter_ = CheckboxFilter(
        key="SESSION_LABELS",
        options=["vip"],
        comparison_type="NOT_IMPORTANT",
    )
    assert filter_.model_dump(mode="json", by_alias=True, exclude_none=True) == {
        "key": "SESSION_LABELS",
        "type": "CHECKBOX",
        "options": ["vip"],
        "comparisonType": "NOT_IMPORTANT",
    }

    empty = CheckboxFilter(
        key="SESSION_LABELS",
        options=[],
        comparison_type="NOT_EXISTS",
    )
    assert empty.model_dump(mode="json", by_alias=True, exclude_none=True) == {
        "key": "SESSION_LABELS",
        "type": "CHECKBOX",
        "options": [],
        "comparisonType": "NOT_EXISTS",
    }


def test_radio_filter_dump() -> None:
    filter_ = RadioFilter(key="AUTOMATION_STATUS", option="YES")

    assert filter_.model_dump(mode="json", by_alias=True, exclude_none=True) == {
        "key": "AUTOMATION_STATUS",
        "type": "RADIO",
        "option": "YES",
    }


def test_tree_filter_dump_and_empty_options() -> None:
    filter_ = TreeFilter(key="NLP_STATE", options=[], comparison_type="NOT_EXISTS")

    assert filter_.model_dump(mode="json", by_alias=True, exclude_none=True) == {
        "key": "NLP_STATE",
        "type": "TREE",
        "options": [],
        "comparisonType": "NOT_EXISTS",
    }


def test_custom_fields_in_response_filter_dump() -> None:
    filter_ = CustomFieldsInResponseFilter(response_data_json_paths=["$.x"])

    assert filter_.model_dump(mode="json", by_alias=True, exclude_none=True) == {
        "key": "CUSTOM_FIELDS_IN_RESPONSE",
        "type": "CUSTOM_FIELDS_IN_RESPONSE",
        "responseDataJsonPaths": ["$.x"],
    }


def test_composite_filter_and_option_dump() -> None:
    option = CompositeOption(
        key="comment",
        comparison_option="EQUALS",
        value="vip",
        case_sensitive=True,
    )
    assert option.model_dump(mode="json", by_alias=True, exclude_none=True) == {
        "key": "comment",
        "comparisonOption": "EQUALS",
        "value": "vip",
        "caseSensitive": True,
    }

    filter_ = CompositeFilter(key="COMMENT_TEXT", options=[option])
    assert filter_.model_dump(mode="json", by_alias=True, exclude_none=True) == {
        "key": "COMMENT_TEXT",
        "type": "COMPOSITE_FILTER",
        "options": [
            {
                "key": "comment",
                "comparisonOption": "EQUALS",
                "value": "vip",
                "caseSensitive": True,
            }
        ],
    }

    minimal = CompositeFilter(
        key="COMMENT_TEXT",
        options=[CompositeOption(key="comment", comparison_option="NOT_IMPORTANT")],
    )
    assert minimal.model_dump(mode="json", by_alias=True, exclude_none=True) == {
        "key": "COMMENT_TEXT",
        "type": "COMPOSITE_FILTER",
        "options": [
            {
                "key": "comment",
                "comparisonOption": "NOT_IMPORTANT",
                "caseSensitive": False,
            }
        ],
    }


def test_datetime_range_filter_dump_formats_milliseconds_and_z() -> None:
    filter_ = DateTimeRangeFilter(
        key="MESSAGE_TIME",
        from_=datetime(2026, 1, 2, 3, 4, 5, 123456, tzinfo=UTC),
        to="2026-01-02T05:00:00Z",
    )

    assert filter_.model_dump(mode="json", by_alias=True, exclude_none=True) == {
        "key": "MESSAGE_TIME",
        "type": "DATE_TIME_RANGE",
        "from": "2026-01-02T03:04:05.123Z",
        "to": "2026-01-02T05:00:00.000Z",
    }


def test_datetime_range_filter_naive_datetime_is_utc() -> None:
    filter_ = DateTimeRangeFilter(
        key="MESSAGE_TIME",
        from_=datetime(2026, 1, 2, 3, 4, 5, 123456),
        to=None,
    )

    assert filter_.from_ == datetime(2026, 1, 2, 3, 4, 5, 123456, tzinfo=UTC)
    assert filter_.to is None
    assert filter_.model_dump(mode="json", by_alias=True, exclude_none=True) == {
        "key": "MESSAGE_TIME",
        "type": "DATE_TIME_RANGE",
        "from": "2026-01-02T03:04:05.123Z",
    }


def test_numeric_range_filter_dump() -> None:
    filter_ = NumericRangeFilter(key="MESSAGE_COUNT", from_=1, to=10)

    assert filter_.model_dump(mode="json", by_alias=True, exclude_none=True) == {
        "key": "MESSAGE_COUNT",
        "type": "NUMERIC_RANGE",
        "from": 1.0,
        "to": 10.0,
    }


@pytest.mark.parametrize("kwargs", [{"from_": True}, {"to": False}])
def test_numeric_range_filter_rejects_bool(kwargs: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        NumericRangeFilter(key="MESSAGE_COUNT", **kwargs)


@pytest.mark.parametrize(
    "value",
    [
        True,
        "",
        "   ",
        "not-a-date",
        10**400,
        float("inf"),
        float("nan"),
        "9999-12-31T23:59:59-01:00",
        datetime.fromisoformat("9999-12-31T23:59:59-01:00"),
    ],
)
def test_parse_report_datetime_raises_value_error(value: object) -> None:
    with pytest.raises(ValueError):
        parse_report_datetime(value)


@pytest.mark.parametrize("value", [10**400, "9999-12-31T23:59:59-01:00"])
def test_datetime_filter_overflow_becomes_validation_error(value: object) -> None:
    with pytest.raises(ValidationError):
        DateTimeRangeFilter(key="MESSAGE_TIME", from_=value)


@pytest.mark.parametrize(
    "factory",
    [
        lambda: TextFilter(key="", values=["x"]),
        lambda: DateTimeRangeFilter(key="", from_=None, to=None),
        lambda: NumericRangeFilter(key="", from_=None, to=None),
        lambda: CheckboxFilter(key="", options=[]),
        lambda: RadioFilter(key="", option="YES"),
        lambda: TreeFilter(key="", options=[]),
        lambda: CustomFieldsInResponseFilter(key=""),
        lambda: CompositeFilter(key="", options=[]),
    ],
)
def test_filter_empty_key_is_rejected(factory: Callable[[], object]) -> None:
    with pytest.raises(ValidationError):
        factory()


def test_analytics_filter_is_discriminated_union() -> None:
    adapter = TypeAdapter(list[AnalyticsFilter])
    parsed = adapter.validate_python(
        [
            {"key": "MESSAGE_TEXT", "type": "TEXT", "values": ["hello"]},
            {
                "key": "MESSAGE_TIME",
                "type": "DATE_TIME_RANGE",
                "from": "2026-01-02T03:04:05.123Z",
                "to": "2026-01-02T05:00:00.000Z",
            },
            {"key": "MESSAGE_COUNT", "type": "NUMERIC_RANGE", "from": 1, "to": 10},
            {"key": "SESSION_LABELS", "type": "CHECKBOX", "options": []},
            {"key": "AUTOMATION_STATUS", "type": "RADIO", "option": "NO"},
            {"key": "NLP_STATE", "type": "TREE", "options": []},
            {
                "key": "CUSTOM_FIELDS_IN_RESPONSE",
                "type": "CUSTOM_FIELDS_IN_RESPONSE",
                "responseDataJsonPaths": ["$.x"],
            },
            {
                "key": "COMMENT_TEXT",
                "type": "COMPOSITE_FILTER",
                "options": [{"key": "comment", "comparisonOption": "NOT_IMPORTANT"}],
            },
        ]
    )

    assert [type(item) for item in parsed] == [
        TextFilter,
        DateTimeRangeFilter,
        NumericRangeFilter,
        CheckboxFilter,
        RadioFilter,
        TreeFilter,
        CustomFieldsInResponseFilter,
        CompositeFilter,
    ]
    assert isinstance(parsed[1], DateTimeRangeFilter)
    assert parsed[1].from_ == datetime(2026, 1, 2, 3, 4, 5, 123000, tzinfo=UTC)

    with pytest.raises(ValidationError):
        TypeAdapter(AnalyticsFilter).validate_python({"key": "MESSAGE_TEXT", "type": "UNKNOWN"})


def test_report_settings_defaults_and_dump() -> None:
    settings = ReportSettings(file_type="XLSX")

    assert settings.with_header is True
    assert settings.delimiter == ","
    assert settings.date_time_format is None
    assert settings.model_dump(mode="json", by_alias=True, exclude_none=True) == {
        "fileType": "XLSX",
        "withHeader": True,
        "delimiter": ",",
    }


def test_report_settings_accepts_null_defaults_from_task_card() -> None:
    settings = ReportSettings.model_validate(
        {
            "fileType": "CSV",
            "withHeader": None,
            "delimiter": None,
            "dateTimeFormat": None,
        }
    )

    assert settings.with_header is True
    assert settings.delimiter == ","
    assert settings.date_time_format is None


def test_report_settings_csv_and_date_time_format() -> None:
    settings = ReportSettings(
        file_type="CSV",
        with_header=False,
        delimiter=";",
        date_time_format="dd.MM.yyyy",
    )

    assert settings.model_dump(mode="json", by_alias=True, exclude_none=True) == {
        "fileType": "CSV",
        "withHeader": False,
        "delimiter": ";",
        "dateTimeFormat": "dd.MM.yyyy",
    }


@pytest.mark.parametrize(
    "kwargs",
    [
        {"file_type": "PDF"},
        {"file_type": "xlsx"},
        {"file_type": "CSV", "delimiter": ""},
        {"file_type": "CSV", "delimiter": ";;"},
        {"file_type": "CSV", "delimiter": "\r"},
        {"file_type": "CSV", "delimiter": "\n"},
        {"file_type": "CSV", "date_time_format": ""},
    ],
)
def test_report_settings_invalid_values_are_rejected(kwargs: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        ReportSettings.model_validate(kwargs)


def test_report_request_dump_with_filters_and_settings() -> None:
    request = ReportRequest(
        filters=[
            TextFilter(key="MESSAGE_TEXT", values=["hello"]),
            DateTimeRangeFilter(key="MESSAGE_TIME", from_="2026-01-02T03:04:05Z"),
        ],
        settings=ReportSettings(file_type="XLSX", with_header=False, delimiter=";"),
    )

    assert request.model_dump(mode="json", by_alias=True, exclude_none=True) == {
        "filters": [
            {
                "key": "MESSAGE_TEXT",
                "type": "TEXT",
                "values": ["hello"],
                "comparisonType": "NOT_IMPORTANT",
                "isCaseSensitive": False,
            },
            {
                "key": "MESSAGE_TIME",
                "type": "DATE_TIME_RANGE",
                "from": "2026-01-02T03:04:05.000Z",
            },
        ],
        "settings": {
            "fileType": "XLSX",
            "withHeader": False,
            "delimiter": ";",
        },
    }


def test_report_request_without_filters_dumps_empty_list() -> None:
    request = ReportRequest(settings=ReportSettings(file_type="CSV"))

    assert request.model_dump(mode="json", by_alias=True, exclude_none=True) == {
        "filters": [],
        "settings": {
            "fileType": "CSV",
            "withHeader": True,
            "delimiter": ",",
        },
    }


def test_daily_report_request_dump() -> None:
    request = DailyReportRequest(
        date=date(2026, 12, 19),
        settings=ReportSettings(file_type="CSV"),
    )

    assert request.model_dump(mode="json", by_alias=True, exclude_none=True) == {
        "date": "2026-12-19",
        "settings": {
            "fileType": "CSV",
            "withHeader": True,
            "delimiter": ",",
        },
    }


def test_report_handle() -> None:
    handle = ReportHandle(request_id="req-1")

    assert handle.request_id == "req-1"
    assert handle.model_dump(mode="json", by_alias=True) == {"requestId": "req-1"}


def _event_task_payload() -> dict[str, object]:
    return {
        "taskId": "task-1",
        "accountId": 1001,
        "creationTime": 1797686588387,
        "status": "COMPLETED",
        "reportType": "SESSIONS",
        "settings": {
            "fileType": "CSV",
            "withHeader": True,
            "delimiter": ",",
        },
        "projectShortName": "demo",
        "writeCount": 12,
        "totalCount": 12,
        "fileName": "sessions_2026",
        "isAdminReport": False,
        "launchCount": 2,
        "extraField": "secret-extra-value",
    }


def _card_task_payload() -> dict[str, object]:
    payload = _event_task_payload()
    payload["creationTime"] = "2026-12-19T13:22:47.944Z"
    payload["fileUrl"] = "/api/reporter/accounts/1001/reports/tasks/task-1/download"
    return payload


def test_report_task_from_event_payload() -> None:
    task = ReportTask.model_validate(_event_task_payload())

    assert task.task_id == "task-1"
    assert task.account_id == 1001
    assert task.creation_time == datetime.fromtimestamp(1797686588387 / 1000, tz=UTC)
    assert task.creation_time.tzinfo is UTC
    assert task.status == "COMPLETED"
    assert task.report_type == "SESSIONS"
    assert task.settings is not None
    assert task.settings.file_type == "CSV"
    assert task.project_short_name == "demo"
    assert task.write_count == 12
    assert task.total_count == 12
    assert task.file_name == "sessions_2026"
    assert task.is_admin_report is False
    assert task.launch_count == 2
    assert task.model_extra == {"extraField": "secret-extra-value"}


def test_report_task_from_card_with_iso_time_and_file_url() -> None:
    task = ReportTask.model_validate(_card_task_payload())

    assert task.creation_time == datetime(2026, 12, 19, 13, 22, 47, 944000, tzinfo=UTC)
    assert task.creation_time.tzinfo is UTC
    assert task.file_url == "/api/reporter/accounts/1001/reports/tasks/task-1/download"


def test_report_task_defaults() -> None:
    task = ReportTask.model_validate(
        {
            "taskId": "task-1",
            "accountId": 1001,
            "creationTime": 1797686588387,
            "status": "CREATED",
            "reportType": "SESSIONS",
        }
    )

    assert task.write_count == 0
    assert task.total_count == 0
    assert task.is_admin_report is False
    assert task.launch_count == 1
    assert task.file_url is None
    assert task.file_name is None
    assert task.project_short_name is None
    assert task.settings is None


@pytest.mark.parametrize(
    "field",
    ["creationTime", "accountId", "writeCount", "totalCount", "launchCount"],
)
def test_report_task_rejects_bool_for_numeric_fields(field: str) -> None:
    payload = _event_task_payload()
    payload[field] = True

    with pytest.raises(ValidationError):
        ReportTask.model_validate(payload)


def test_report_task_list_from_response() -> None:
    tasks = ReportTaskList.model_validate({"tasks": [_event_task_payload()]})

    assert len(tasks.tasks) == 1
    assert tasks.tasks[0].task_id == "task-1"


@pytest.mark.parametrize("text_fn", [repr, str])
def test_report_task_text_hides_sensitive_fields(
    text_fn: Callable[[object], str],
) -> None:
    task = ReportTask.model_validate(_card_task_payload())
    text = text_fn(task)

    for expected in (
        "task_id",
        "task-1",
        "status",
        "COMPLETED",
        "report_type",
        "SESSIONS",
        "project_short_name",
        "demo",
        "write_count",
        "12",
        "total_count",
    ):
        assert expected in text
    for hidden in (
        "file_url",
        "file_name",
        "sessions_2026",
        "extraField",
        "secret-extra-value",
        "/api/reporter/",
    ):
        assert hidden not in text


def test_models_package_reexports_reporter_models() -> None:
    import jaicp_api_client.models as models

    expected = (
        "ANALYTICS_SECTIONS",
        "REPORT_FILTER_KEYS",
        "REPORT_FILE_TYPES",
        "REPORT_TASK_STATUSES",
        "INTERVAL_TYPES",
        "TRANSFER_TO_OPERATOR_METHODS",
        "TRANSFER_TO_OPERATOR_OPTIONS",
        "AUTOMATION_STATUS_OPTIONS",
        "TextFilter",
        "DateTimeRangeFilter",
        "NumericRangeFilter",
        "CheckboxFilter",
        "RadioFilter",
        "TreeFilter",
        "CustomFieldsInResponseFilter",
        "CompositeOption",
        "CompositeFilter",
        "AnalyticsFilter",
        "ReportSettings",
        "ReportRequest",
        "DailyReportRequest",
        "ReportHandle",
        "ReportTask",
        "ReportTaskList",
    )
    for name in expected:
        assert hasattr(models, name), name
        assert name in models.__all__, name
