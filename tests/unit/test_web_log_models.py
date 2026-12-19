"""Тесты моделей серверных логов веб-контура."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

import pytest

from jaicp_api_client.errors import ModelDecodeError
from jaicp_api_client.models.base import parse_into
from jaicp_api_client.web.models import ServerLogBatch, ServerLogEntry, ServerLogStream


def test_server_log_entry_parses_iso_timestamps_to_utc() -> None:
    zulu = parse_into(
        ServerLogEntry,
        {"timestamp": "2026-12-19T09:33:43.164Z", "message": "hello"},
    )
    offset = parse_into(
        ServerLogEntry,
        {"timestamp": "2026-12-19T12:33:43.164+03:00", "message": "hello"},
    )
    naive = parse_into(
        ServerLogEntry,
        {"timestamp": "2026-12-19T09:33:43.164", "message": "hello"},
    )

    expected = datetime(2026, 12, 19, 9, 33, 43, 164000, tzinfo=UTC)
    assert zulu.timestamp == expected
    assert offset.timestamp == expected
    assert naive.timestamp == expected
    for entry in (zulu, offset, naive):
        assert entry.timestamp.tzinfo is UTC


def test_server_log_entry_accepts_datetime_and_normalizes_to_utc() -> None:
    aware = datetime(2026, 12, 19, 12, 33, tzinfo=timezone(timedelta(hours=3)))
    naive = datetime(2026, 12, 19, 9, 33)

    aware_entry = parse_into(ServerLogEntry, {"timestamp": aware, "message": "a"})
    naive_entry = parse_into(ServerLogEntry, {"timestamp": naive, "message": "b"})

    assert aware_entry.timestamp == datetime(2026, 12, 19, 9, 33, tzinfo=UTC)
    assert aware_entry.timestamp.tzinfo is UTC
    assert naive_entry.timestamp == datetime(2026, 12, 19, 9, 33, tzinfo=UTC)
    assert naive_entry.timestamp.tzinfo is UTC


@pytest.mark.parametrize(
    "bad_timestamp",
    [1700000000, 1.5, True, False, None, "not-a-timestamp", "2026-13-45T99:99:99Z", ""],
)
def test_server_log_entry_rejects_bad_timestamps_without_values(
    bad_timestamp: object,
) -> None:
    with pytest.raises(ModelDecodeError) as exc_info:
        parse_into(
            ServerLogEntry,
            {"timestamp": bad_timestamp, "message": "secret-message"},
        )

    error = exc_info.value
    assert error.model == "ServerLogEntry"
    assert error.field_path == "timestamp"
    assert "secret-message" not in str(error)
    assert "not-a-timestamp" not in str(error)
    assert "1700000000" not in str(error)


@pytest.mark.parametrize(
    "timestamp",
    [
        "0001-01-01T00:00:00+05:00",
        "9999-12-31T23:59:59-05:00",
    ],
)
def test_server_log_entry_rejects_offset_timestamps_overflowing_utc(
    timestamp: str,
) -> None:
    with pytest.raises(ModelDecodeError) as exc_info:
        parse_into(
            ServerLogEntry,
            {"timestamp": timestamp, "message": "secret-message"},
        )

    error = exc_info.value
    assert error.model == "ServerLogEntry"
    assert error.field_path == "timestamp"
    assert timestamp not in str(error)


def test_server_log_entry_requires_message_but_allows_empty() -> None:
    entry = parse_into(
        ServerLogEntry,
        {"timestamp": "2026-12-19T09:33:43.164Z", "message": ""},
    )
    assert entry.message == ""

    with pytest.raises(ModelDecodeError) as exc_info:
        parse_into(ServerLogEntry, {"timestamp": "2026-12-19T09:33:43.164Z"})
    assert exc_info.value.model == "ServerLogEntry"
    assert exc_info.value.field_path == "message"


def test_server_log_entry_keeps_extra_fields_and_hides_message_in_repr() -> None:
    entry = parse_into(
        ServerLogEntry,
        {
            "timestamp": "2026-12-19T09:33:43.164Z",
            "message": "secret-message-value",
            "level": "ERROR",
            "source": "botserver",
        },
    )

    assert entry.message == "secret-message-value"
    assert entry.model_extra == {"level": "ERROR", "source": "botserver"}
    for text in (repr(entry), str(entry)):
        assert "2026-12-19" in text
        assert "secret-message-value" not in text
        assert "ERROR" not in text
        assert "botserver" not in text


def test_server_log_stream_parses_fields_and_defaults() -> None:
    stream = parse_into(
        ServerLogStream,
        {
            "logStreamUrl": "/restapi/serverLogs/v2/1001:stream-1",
            "botId": "bot-1",
            "clientId": "client-1",
            "emptyClient": True,
            "extraField": "kept",
        },
    )
    assert stream.log_stream_url == "/restapi/serverLogs/v2/1001:stream-1"
    assert stream.bot_id == "bot-1"
    assert stream.client_id == "client-1"
    assert stream.empty_client is True
    assert stream.model_extra == {"extraField": "kept"}

    with_nulls = parse_into(
        ServerLogStream,
        {
            "logStreamUrl": "/restapi/serverLogs/v2/1001:stream-2",
            "botId": None,
            "clientId": None,
        },
    )
    assert with_nulls.bot_id is None
    assert with_nulls.client_id is None
    assert with_nulls.empty_client is False

    defaults = parse_into(
        ServerLogStream,
        {"logStreamUrl": "/restapi/serverLogs/v2/1001:stream-3"},
    )
    assert defaults.bot_id is None
    assert defaults.client_id is None
    assert defaults.empty_client is False


@pytest.mark.parametrize("bad_value", [12345, True, ["secret-list"], {"a": "secret"}])
def test_server_log_stream_rejects_bad_id_types_without_values(bad_value: object) -> None:
    for field_name in ("botId", "clientId"):
        with pytest.raises(ModelDecodeError) as exc_info:
            parse_into(
                ServerLogStream,
                {
                    "logStreamUrl": "/restapi/serverLogs/v2/1001:stream-1",
                    field_name: bad_value,
                },
            )
        error = exc_info.value
        assert error.model == "ServerLogStream"
        assert error.field_path == field_name
        assert "secret-list" not in str(error)
        assert "12345" not in str(error)


@pytest.mark.parametrize("bad_value", ["true", "false", 1, 0, 42, None, [], {}])
def test_server_log_stream_rejects_non_bool_empty_client_without_values(
    bad_value: object,
) -> None:
    with pytest.raises(ModelDecodeError) as exc_info:
        parse_into(
            ServerLogStream,
            {
                "logStreamUrl": "/restapi/serverLogs/v2/1001:stream-1",
                "emptyClient": bad_value,
            },
        )

    error = exc_info.value
    assert error.model == "ServerLogStream"
    assert error.field_path == "emptyClient"
    assert "true" not in str(error)
    assert "42" not in str(error)


def test_server_log_stream_rejects_invalid_url_without_value() -> None:
    for bad_url in (
        "https://evil.example/restapi/serverLogs/v2/1001:stream-1",
        "/restapi/serverLogs/v2/1001:stream-1?secret=1",
        "/api/other/1001:stream-1",
        "",
    ):
        with pytest.raises(ModelDecodeError) as exc_info:
            parse_into(
                ServerLogStream,
                {"logStreamUrl": bad_url, "botId": "bot-1"},
            )
        error = exc_info.value
        assert error.model == "ServerLogStream"
        assert error.field_path == "logStreamUrl"
        assert "evil.example" not in str(error)
        assert "secret=1" not in str(error)
        assert "/api/other" not in str(error)
        assert error.__cause__ is None
        assert error.__suppress_context__ is True


def test_server_log_stream_requires_log_stream_url() -> None:
    with pytest.raises(ModelDecodeError) as exc_info:
        parse_into(ServerLogStream, {"botId": "bot-1"})

    assert exc_info.value.model == "ServerLogStream"
    assert exc_info.value.field_path == "logStreamUrl"


def test_server_log_stream_repr_hides_url_client_and_extra() -> None:
    stream = parse_into(
        ServerLogStream,
        {
            "logStreamUrl": "/restapi/serverLogs/v2/1001:secret-stream",
            "botId": "bot-visible",
            "clientId": "secret-client",
            "emptyClient": False,
            "extraField": "secret-extra",
        },
    )

    for text in (repr(stream), str(stream)):
        assert "bot-visible" in text
        assert "empty_client" in text
        assert "secret-stream" not in text
        assert "/restapi/serverLogs/v2/" not in text
        assert "secret-client" not in text
        assert "secret-extra" not in text


def test_server_log_batch_parses_both_lists_and_keeps_extra() -> None:
    batch = parse_into(
        ServerLogBatch,
        {
            "commonLogs": [
                {"timestamp": "2026-12-19T09:33:43.164Z", "message": "common-1"},
                {"timestamp": "2026-12-19T09:33:44.000Z", "message": "common-2"},
            ],
            "newRuntimeLogs": [
                {"timestamp": "2026-12-19T09:33:45.000Z", "message": "runtime-1"},
            ],
            "extraField": "kept",
        },
    )

    assert all(isinstance(entry, ServerLogEntry) for entry in batch.common_logs)
    assert [entry.message for entry in batch.common_logs] == ["common-1", "common-2"]
    assert all(isinstance(entry, ServerLogEntry) for entry in batch.new_runtime_logs)
    assert [entry.message for entry in batch.new_runtime_logs] == ["runtime-1"]
    assert batch.common_logs[0].timestamp == datetime(2026, 12, 19, 9, 33, 43, 164000, tzinfo=UTC)
    assert batch.model_extra == {"extraField": "kept"}


def test_server_log_batch_defaults_missing_and_empty_lists() -> None:
    empty = parse_into(ServerLogBatch, {})
    assert empty.common_logs == []
    assert empty.new_runtime_logs == []

    explicit = parse_into(
        ServerLogBatch,
        {"commonLogs": [], "newRuntimeLogs": []},
    )
    assert explicit.common_logs == []
    assert explicit.new_runtime_logs == []


@pytest.mark.parametrize(
    ("payload", "expected_path"),
    [
        ({"commonLogs": "secret-common"}, "commonLogs"),
        ({"newRuntimeLogs": "secret-runtime"}, "newRuntimeLogs"),
        ({"commonLogs": {"a": "secret-common"}}, "commonLogs"),
        (
            {"commonLogs": [{"timestamp": "2026-12-19T09:33:43.164Z"}]},
            "commonLogs.0.message",
        ),
        (
            {"newRuntimeLogs": [{"timestamp": "2026-12-19T09:33:43.164Z"}]},
            "newRuntimeLogs.0.message",
        ),
        (
            {
                "commonLogs": [
                    {"timestamp": "2026-12-19T09:33:43.164Z", "message": "secret-msg"},
                    {"timestamp": "2026-12-19T09:33:44.000Z"},
                ]
            },
            "commonLogs.1.message",
        ),
        (
            {"commonLogs": [{"timestamp": "bad-timestamp-secret", "message": "secret-msg"}]},
            "commonLogs.0.timestamp",
        ),
        (
            {"newRuntimeLogs": [{"timestamp": "bad-timestamp-secret", "message": "secret-msg"}]},
            "newRuntimeLogs.0.timestamp",
        ),
    ],
)
def test_server_log_batch_reports_error_paths_without_values(
    payload: dict[str, object],
    expected_path: str,
) -> None:
    with pytest.raises(ModelDecodeError) as exc_info:
        parse_into(ServerLogBatch, payload)

    error = exc_info.value
    assert error.model == "ServerLogBatch"
    assert error.field_path == expected_path
    assert "secret-common" not in str(error)
    assert "secret-runtime" not in str(error)
    assert "bad-timestamp-secret" not in str(error)
    assert "secret-msg" not in str(error)


def test_server_log_batch_repr_shows_only_counts() -> None:
    batch = parse_into(
        ServerLogBatch,
        {
            "commonLogs": [
                {"timestamp": "2026-12-19T09:33:43.164Z", "message": "secret-common-1"},
                {"timestamp": "2026-12-19T09:33:44.000Z", "message": "secret-common-2"},
            ],
            "newRuntimeLogs": [
                {"timestamp": "2026-12-19T09:33:45.000Z", "message": "secret-runtime-1"},
            ],
        },
    )

    for text in (repr(batch), str(batch)):
        assert "common_logs=2" in text
        assert "new_runtime_logs=1" in text
        assert "secret-common" not in text
        assert "secret-runtime" not in text
