"""Тесты общих проверок аргументов."""

from __future__ import annotations

import pytest

from jaicp_api_client.errors import ConfigurationError
from jaicp_api_client.validation import (
    build_report_file_url,
    validate_file_path,
    validate_intent_path,
    validate_log_stream_path,
    validate_path_segment,
    validate_positive_id,
    validate_positive_ids,
    validate_report_file_url,
    validate_string_list,
    validate_test_widget_script_url,
)


def test_validate_positive_id_accepts_positive() -> None:
    validate_positive_id(1, "project_id")
    validate_positive_id(1001, "channel_id")


@pytest.mark.parametrize("value", [0, -1, -100])
def test_validate_positive_id_rejects_non_positive(value: int) -> None:
    with pytest.raises(ConfigurationError):
        validate_positive_id(value, "project_id")


def test_validate_path_segment_quotes_space() -> None:
    assert validate_path_segment("my project", "name") == "my%20project"
    assert validate_path_segment("демо", "name") == "%D0%B4%D0%B5%D0%BC%D0%BE"


@pytest.mark.parametrize("value", ["", "   ", ".", "..", "a/b", "a\\b"])
def test_validate_path_segment_rejects_bad_values(value: str) -> None:
    with pytest.raises(ConfigurationError):
        validate_path_segment(value, "short_name")


def test_validate_intent_path_accepts_leading_slash() -> None:
    assert validate_intent_path("/order") == "/order"
    assert validate_intent_path("/order/pizza") == "/order/pizza"


@pytest.mark.parametrize("value", ["", "order", " /order", "   "])
def test_validate_intent_path_rejects_empty_or_missing_slash(value: str) -> None:
    with pytest.raises(ConfigurationError):
        validate_intent_path(value)


def test_validate_positive_ids_accepts_single_and_list() -> None:
    assert validate_positive_ids(1, "intent_id") == [1]
    assert validate_positive_ids([1, 2], "intent_id") == [1, 2]


@pytest.mark.parametrize(
    "value",
    [True, False, None, 3.5, "1", b"1", [], [1, 0], [1, -2], [True]],
)
def test_validate_positive_ids_rejects_bad_values(value: object) -> None:
    with pytest.raises(ConfigurationError):
        validate_positive_ids(value, "intent_id")  # type: ignore[arg-type]


def test_validate_string_list_accepts_non_empty_strings() -> None:
    assert validate_string_list(["menu", " city "], "names") == ["menu", " city "]


@pytest.mark.parametrize(
    "value",
    ["menu", b"menu", None, 42, [], ["menu", ""], ["menu", "   "], [1]],
)
def test_validate_string_list_rejects_bad_values(value: object) -> None:
    with pytest.raises(ConfigurationError):
        validate_string_list(value, "names")  # type: ignore[arg-type]


def test_validate_file_path_accepts_absolute_path_without_encoding() -> None:
    assert validate_file_path("/src/main.sc") == "/src/main.sc"
    assert validate_file_path("/src/my file.sc") == "/src/my file.sc"
    assert validate_file_path("/демо/файл.sc") == "/демо/файл.sc"


@pytest.mark.parametrize(
    "value",
    [
        None,
        42,
        "",
        "   ",
        "/",
        "src/main.sc",
        "/src/",
        "//",
        "/src//main.sc",
        "/src/../secret",
        "/./file",
        "/src/.",
        "/src\\main.sc",
        "/src/fi\x00le",
        "/src/fi\nle",
        "/src/ ",
    ],
)
def test_validate_file_path_rejects_bad_values(value: object) -> None:
    with pytest.raises(ConfigurationError):
        validate_file_path(value)  # type: ignore[arg-type]


def test_validate_log_stream_path_returns_valid_path_as_is() -> None:
    path = "/restapi/serverLogs/v2/<account-id>:<stream-id>"

    assert validate_log_stream_path(path) == path


@pytest.mark.parametrize(
    "value",
    [
        None,
        42,
        "",
        "   ",
        " /restapi/serverLogs/v2/account:stream",
        "/restapi/serverLogs/v2/account:stream ",
        "/restapi/serverLogs/v2/acc ount:stream",
        "/restapi/serverLogs/v2/account:str eam",
        "/serverLogs/v2/account:stream",
        "restapi/serverLogs/v2/account:stream",
        "/restapi/serverLogs/v2",
        "/restapi/serverLogs/v2/",
        "https://example.test/restapi/serverLogs/v2/account:stream",
        "/restapi/serverLogs/v2/account:stream?limit=1",
        "/restapi/serverLogs/v2/account:stream#fragment",
        "/restapi/serverLogs/v2/account:stream\\tail",
        "/restapi/serverLogs/v2/account%3Astream",
        "/restapi/serverLogs/v2/account:str\x00eam",
        "/restapi/serverLogs/v2/account:str\neam",
        "/restapi//serverLogs/v2/account:stream",
        "/restapi/serverLogs/v2//account:stream",
        "/restapi/serverLogs/v2/account//stream",
        "/restapi/serverLogs/v2/account:stream/",
        "/restapi/serverLogs/v2/accountstream",
        "/restapi/serverLogs/v2/account:stream:extra",
        "/restapi/serverLogs/v2/:stream",
        "/restapi/serverLogs/v2/account:",
        "/restapi/serverLogs/v2/.:stream",
        "/restapi/serverLogs/v2/..:stream",
        "/restapi/serverLogs/v2/account:.",
        "/restapi/serverLogs/v2/account:..",
    ],
)
def test_validate_log_stream_path_rejects_invalid_values(value: object) -> None:
    with pytest.raises(ConfigurationError):
        validate_log_stream_path(value)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "value",
    [
        "/restapi/serverLogs/v2/account:str\x80eam",
        "/restapi/serverLogs/v2/account:str\x9feam",
    ],
)
def test_validate_log_stream_path_rejects_c1_control_characters(value: str) -> None:
    with pytest.raises(ConfigurationError):
        validate_log_stream_path(value)


@pytest.mark.parametrize(
    "value",
    [
        "https://widget.example/chatwidget/acct:tok/justwidget.js",
        "http://widget.example/prefix/chatwidget/token/justwidget.js",
    ],
)
def test_validate_test_widget_script_url_returns_valid_url_as_is(value: str) -> None:
    assert validate_test_widget_script_url(value) == value


@pytest.mark.parametrize(
    "value",
    [
        None,
        42,
        "",
        "   ",
        "https://widget.example/chatwidget/acct:tok/justwidget.js ",
        "https://widget.example/chatwidget/acct:tok/justwidget.js\n",
        "https://widget.example/chatwidget/acct:tok/justwidget.js\x00",
        "/chatwidget/acct:tok/justwidget.js",
        "chatwidget/acct:tok/justwidget.js",
        "https:///chatwidget/acct:tok/justwidget.js",
        "https://:443/chatwidget/acct:tok/justwidget.js",
        "https://widget.example:bad/chatwidget/acct:tok/justwidget.js",
        "https://widget.example:99999/chatwidget/acct:tok/justwidget.js",
        "https://[::1/chatwidget/acct:tok/justwidget.js",
        "ftp://widget.example/chatwidget/acct:tok/justwidget.js",
        "https://u:p@w.example/chatwidget/acct:tok/justwidget.js",  # pragma: allowlist secret
        "https://widget.example/chatwidget/acct:tok/justwidget.js?x=1",
        "https://widget.example/chatwidget/acct:tok/justwidget.js#x",
        "https://widget.example/chatwidget/acct\\tok/justwidget.js",
        "https://widget.example/chatwidget/acct%3Atok/justwidget.js",
        "https://widget.example/acct:tok/justwidget.js",
        "https://widget.example/chatwidget/acct:tok/other.js",
        "https://widget.example/chatwidget//justwidget.js",
        "https://widget.example/chatwidget/./justwidget.js",
        "https://widget.example/chatwidget/../justwidget.js",
        "https://widget.example//chatwidget/acct:tok/justwidget.js",
        "https://widget.example/prefix//chatwidget/acct:tok/justwidget.js",
        "https://widget.example/prefix/../chatwidget/acct:tok/justwidget.js",
        "https://widget.example/chatwidget/acct/tok/justwidget.js",
        "https://widget.example/chatwidget/acct:tok/justwidget.js/",
    ],
)
def test_validate_test_widget_script_url_rejects_invalid_values(value: object) -> None:
    with pytest.raises(ConfigurationError):
        validate_test_widget_script_url(value)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "value",
    [
        "/api/reporter/accounts/1001/reports/tasks/task-1/download",
        "/api/reporter/accounts/1001/reports/tasks/a.b-c/download",
    ],
)
def test_validate_report_file_url_returns_valid_path_as_is(value: str) -> None:
    assert validate_report_file_url(value) == value


def test_build_report_file_url_builds_expected_path() -> None:
    url = build_report_file_url(1001, "task-1")

    assert url == "/api/reporter/accounts/1001/reports/tasks/task-1/download"
    assert validate_report_file_url(url) == url


@pytest.mark.parametrize(
    "value",
    [
        None,
        42,
        b"/api/reporter/accounts/1001/reports/tasks/task-1/download",
        "",
        "   ",
        "https://example.test/api/reporter/accounts/1001/reports/tasks/task-1/download",
        "//host/api/reporter/accounts/1001/reports/tasks/task-1/download",
        "/api/other/accounts/1001/reports/tasks/task-1/download",
        "api/reporter/accounts/1001/reports/tasks/task-1/download",
        "/api/reporter/accounts/1001/reports/tasks/task-1/download/",
        "/api/reporter/accounts/1001/reports/tasks/task-1/download/extra",
        "/api/reporter/accounts/1001/reports/tasks/task-1",
        "/api/reporter//accounts/1001/reports/tasks/task-1/download",
        "/api/reporter/accounts/1001/reports/tasks/task-1/preview",
        "/api/reporter/accounts//reports/tasks/task-1/download",
        "/api/reporter/accounts/abc/reports/tasks/task-1/download",
        "/api/reporter/accounts/1001a/reports/tasks/task-1/download",
        "/api/reporter/accounts/+1001/reports/tasks/task-1/download",
        "/api/reporter/accounts/-1001/reports/tasks/task-1/download",
        "/api/reporter/accounts/0/reports/tasks/task-1/download",
        "/api/reporter/accounts/000/reports/tasks/task-1/download",
        "/api/reporter/accounts/" + "9" * 4400 + "/reports/tasks/task-1/download",
        "/api/reporter/accounts/1001/reports/tasks//download",
        "/api/reporter/accounts/1001/reports/tasks/./download",
        "/api/reporter/accounts/1001/reports/tasks/../download",
        "/api/reporter/accounts/1001/reports/tasks/task%2D1/download",
        "/api/reporter/accounts/1001/reports/tasks/task\\1/download",
        "/api/reporter/accounts/1001/reports/tasks/task 1/download",
        "/api/reporter/accounts/1001/reports/tasks/task-1/download ",
        " /api/reporter/accounts/1001/reports/tasks/task-1/download",
        "/api/reporter/accounts/1001/reports/tasks/task-1/download?x=1",
        "/api/reporter/accounts/1001/reports/tasks/task-1/download#x",
        "/api/reporter/accounts/1001%2Freports/tasks/task-1/download",
        "/api/reporter/accounts/1001\\reports/tasks/task-1/download",
        "/api/reporter/accounts/1001/reports/tasks/task\x001/download",
        "/api/reporter/accounts/1001/reports/tasks/task\n1/download",
        "/api/reporter/accounts/1001/reports/tasks/task\x801/download",
    ],
)
def test_validate_report_file_url_rejects_invalid_values(value: object) -> None:
    with pytest.raises(ConfigurationError):
        validate_report_file_url(value)  # type: ignore[arg-type]


def test_validate_report_file_url_error_does_not_echo_value() -> None:
    value = "/api/reporter/accounts/1001/reports/tasks/secret-value/download?token=abc"

    with pytest.raises(ConfigurationError) as exc_info:
        validate_report_file_url(value)

    assert "secret-value" not in str(exc_info.value)
    assert "token=abc" not in str(exc_info.value)


@pytest.mark.parametrize(
    "account_id",
    [True, False, 0, -1, -1001, "1001", 1.5, None],
)
def test_build_report_file_url_rejects_bad_account_id(account_id: object) -> None:
    with pytest.raises(ConfigurationError):
        build_report_file_url(account_id, "task-1")  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "task_id",
    [
        None,
        42,
        "",
        "   ",
        ".",
        "..",
        "task/1",
        "task\\1",
        "task%2D1",
        "task?x=1",
        "task#frag",
        "task 1",
        " task-1",
        "task-1 ",
        "task\x001",
        "task\n1",
        "task\x801",
    ],
)
def test_build_report_file_url_rejects_unsafe_task_id(task_id: object) -> None:
    with pytest.raises(ConfigurationError):
        build_report_file_url(1001, task_id)  # type: ignore[arg-type]


def test_build_report_file_url_error_does_not_echo_task_id() -> None:
    with pytest.raises(ConfigurationError) as exc_info:
        build_report_file_url(1001, "secret-task/evil")

    assert "secret-task" not in str(exc_info.value)
