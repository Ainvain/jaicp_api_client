"""Проверки иерархии ошибок и маскирования URL."""

import httpx
import pytest

from jaicp_api_client.errors import (
    AccountSwitchError,
    ApiError,
    AuthenticationError,
    JaicpError,
    ModelDecodeError,
    NotFoundError,
    RateLimitError,
    ResponseDecodeError,
    ServerError,
    TransportError,
    api_error_from_response,
    mask_url,
)


def _response(
    status: int, *, headers: dict[str, str] | None = None, body: str = ""
) -> httpx.Response:
    request = httpx.Request("GET", "https://jaicp.example/api/v1/projects?token=secret")
    return httpx.Response(status, request=request, headers=headers, content=body.encode())


def test_mask_url_hides_query_values_and_fragment() -> None:
    masked = mask_url("https://jaicp.example/api?token=secret&x=1#frag")

    assert "secret" not in masked
    assert "frag" not in masked
    assert "/api" in masked
    assert "jaicp.example" in masked


def test_mask_url_hides_userinfo() -> None:
    masked = mask_url("https://user:pass@jaicp.example/x")  # pragma: allowlist secret

    assert "user" not in masked
    assert "pass" not in masked
    assert "jaicp.example" in masked


def test_mask_url_keeps_url_without_query() -> None:
    assert (
        mask_url("https://jaicp.example/api/v1/projects") == "https://jaicp.example/api/v1/projects"
    )


def test_api_error_masks_url_and_hides_body_from_message() -> None:
    exc = ApiError(
        "HTTP 400 для GET https://jaicp.example/x?key=***",
        status_code=400,
        method="GET",
        url="https://jaicp.example/x?key=secret",
        body="raw-body",
    )

    assert exc.url == "https://jaicp.example/x?key=***"
    assert "secret" not in str(exc)
    assert "raw-body" not in str(exc)
    assert exc.body == "raw-body"


def test_api_error_truncates_long_body() -> None:
    exc = ApiError(
        "msg", status_code=500, method="GET", url="https://jaicp.example/x", body="a" * 5000
    )

    assert exc.body is not None
    assert len(exc.body) == 4096


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (401, AuthenticationError),
        (403, AuthenticationError),
        (404, NotFoundError),
        (429, RateLimitError),
        (500, ServerError),
        (503, ServerError),
        (302, ApiError),
        (400, ApiError),
    ],
)
def test_api_error_from_response_maps_statuses(status: int, expected: type[ApiError]) -> None:
    error = api_error_from_response(_response(status, body="oops"), method="GET")

    assert type(error) is expected
    assert error.status_code == status
    assert error.method == "GET"
    assert "secret" not in error.url
    assert error.body == "oops"


def test_rate_limit_parses_numeric_retry_after() -> None:
    error = api_error_from_response(_response(429, headers={"Retry-After": "3"}), method="GET")

    assert isinstance(error, RateLimitError)
    assert error.retry_after == 3.0


def test_rate_limit_ignores_http_date_retry_after() -> None:
    headers = {"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"}
    error = api_error_from_response(_response(429, headers=headers), method="GET")

    assert isinstance(error, RateLimitError)
    assert error.retry_after is None


def test_transport_error_masks_url() -> None:
    exc = TransportError(
        "Сеть: https://jaicp.example/x?x=***", method="GET", url="https://jaicp.example/x?x=1"
    )

    assert "x=1" not in exc.url
    assert exc.method == "GET"


def test_exception_hierarchy() -> None:
    assert issubclass(ApiError, JaicpError)
    assert issubclass(TransportError, JaicpError)
    assert issubclass(ResponseDecodeError, JaicpError)
    assert issubclass(AuthenticationError, ApiError)


@pytest.mark.parametrize("value", ["nan", "inf", "-inf"])
def test_rate_limit_ignores_non_finite_retry_after(value: str) -> None:
    error = api_error_from_response(_response(429, headers={"Retry-After": value}), method="GET")

    assert isinstance(error, RateLimitError)
    assert error.retry_after is None


def test_model_decode_error_exposes_model_and_path() -> None:
    exc = ModelDecodeError(
        "Ответ не соответствует модели Project: поле id — int_parsing",
        model="Project",
        field_path="id",
    )

    assert isinstance(exc, JaicpError)
    assert exc.model == "Project"
    assert exc.field_path == "id"
    assert "Project" in str(exc)
    assert "id" in str(exc)


def test_model_decode_error_allows_missing_field_path() -> None:
    exc = ModelDecodeError("Ответ не соответствует модели ChannelList", model="ChannelList")

    assert exc.field_path is None


def test_mask_url_replaces_secrets_in_path_longest_first_ignoring_empty() -> None:
    url = "https://jaicp.example/cailapub/api/caila/p/tok%2Fen/nlu/status"

    masked = mask_url(url, secrets=("tok", "", "tok%2Fen"))

    assert masked == "https://jaicp.example/cailapub/api/caila/p/***/nlu/status"


def test_mask_url_without_secrets_does_not_touch_path() -> None:
    url = "https://jaicp.example/cailapub/api/caila/p/tok/nlu"

    assert mask_url(url) == url


def test_transport_error_hides_secret_from_path() -> None:
    exc = TransportError(
        "Сетевая ошибка",
        method="GET",
        url="https://jaicp.example/cailapub/api/caila/p/tok/nlu",
        secrets=("tok",),
    )

    assert exc.url == "https://jaicp.example/cailapub/api/caila/p/***/nlu"
    assert "tok" not in exc.url


def test_response_decode_error_hides_secret_from_path() -> None:
    exc = ResponseDecodeError(
        "Ответ не является JSON",
        method="GET",
        url="https://jaicp.example/cailapub/api/caila/p/tok/nlu",
        secrets=("tok",),
    )

    assert exc.url == "https://jaicp.example/cailapub/api/caila/p/***/nlu"


def test_api_error_and_rate_limit_error_hide_secret_from_path() -> None:
    api = ApiError(
        "HTTP 400",
        status_code=400,
        method="GET",
        url="https://jaicp.example/cailapub/api/caila/p/tok/x",
        secrets=("tok",),
    )
    limited = RateLimitError(
        "HTTP 429",
        status_code=429,
        method="GET",
        url="https://jaicp.example/cailapub/api/caila/p/tok/x",
        secrets=("tok",),
    )

    assert api.url == "https://jaicp.example/cailapub/api/caila/p/***/x"
    assert limited.url == "https://jaicp.example/cailapub/api/caila/p/***/x"


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (400, ApiError),
        (401, AuthenticationError),
        (403, AuthenticationError),
        (404, NotFoundError),
        (405, ApiError),
        (415, ApiError),
        (429, RateLimitError),
        (500, ServerError),
    ],
)
def test_api_error_from_response_masks_path_secret_for_all_statuses(
    status: int, expected: type[ApiError]
) -> None:
    request = httpx.Request("GET", "https://jaicp.example/cailapub/api/caila/p/tok/x")
    response = httpx.Response(status, request=request, content=b"error")

    error = api_error_from_response(response, method="GET", secrets=("tok",))

    assert type(error) is expected
    assert error.url == "https://jaicp.example/cailapub/api/caila/p/***/x"
    assert "tok" not in error.url
    assert "tok" not in str(error)


def test_deploy_error_base_keeps_details_out_of_text() -> None:
    from jaicp_api_client.errors import DeployError

    exc = DeployError(
        "Публикация не удалась",
        request_id="req-1",
        task_id=7,
        status="failed",
        output="secret-output",
    )

    assert isinstance(exc, JaicpError)
    assert exc.request_id == "req-1"
    assert exc.task_id == 7
    assert exc.status == "failed"
    assert exc.output == "secret-output"
    assert "secret-output" not in str(exc)
    assert "secret-output" not in repr(exc)


def test_deploy_syntax_error_copies_issues_and_hides_them_from_text() -> None:
    from jaicp_api_client.errors import DeploySyntaxError
    from jaicp_api_client.models.deploy import DeploySyntaxIssue

    issue = DeploySyntaxIssue(file="src/main.sc", line=1, column=2, message="secret-syntax")
    issues = [issue]
    exc = DeploySyntaxError(
        "Ошибка синтаксиса",
        request_id="req-1",
        task_id=7,
        output="secret-output",
        issues=issues,
    )
    issues.clear()

    assert exc.status == "deployFailed"
    assert exc.task_id == 7
    assert exc.issues == [issue]
    for text in (str(exc), repr(exc)):
        assert "secret-output" not in text
        assert "secret-syntax" not in text


def test_deploy_tests_failed_error_copies_test_errors_and_hides_them_from_text() -> None:
    from jaicp_api_client.errors import DeployTestsFailedError
    from jaicp_api_client.models.deploy import DeployTestError

    error = DeployTestError(file="test.xml", test_case="fail", line=1, message="secret-test")
    errors = [error]
    exc = DeployTestsFailedError(
        "Тесты не прошли",
        request_id="req-2",
        task_id=8,
        output="secret-output",
        test_errors=errors,
    )
    errors.clear()

    assert exc.status == "testFailed"
    assert exc.task_id == 8
    assert exc.test_errors == [error]
    for text in (str(exc), repr(exc)):
        assert "secret-output" not in text
        assert "secret-test" not in text


def test_deploy_platform_error_hides_error_message_from_text() -> None:
    from jaicp_api_client.errors import DeployPlatformError

    exc = DeployPlatformError(
        "Ошибка платформы",
        request_id="req-3",
        task_id=9,
        status="failed",
        output="secret-output",
        error_code="deploy.failed",
        error_message="secret-error-message",
    )

    assert exc.request_id == "req-3"
    assert exc.task_id == 9
    assert exc.status == "failed"
    assert exc.error_code == "deploy.failed"
    assert exc.error_message == "secret-error-message"
    for text in (str(exc), repr(exc)):
        assert "secret-output" not in text
        assert "secret-error-message" not in text


def test_deploy_timeout_error_has_request_id_and_timeout() -> None:
    from jaicp_api_client.errors import DeployTimeoutError

    exc = DeployTimeoutError("Таймаут публикации", request_id="req-4", timeout=12.5)

    assert exc.request_id == "req-4"
    assert exc.timeout == 12.5
    assert exc.status is None
    assert exc.task_id is None
    assert exc.output is None
    assert "12.5" not in str(exc) or "Таймаут публикации" in str(exc)


def test_widget_timeout_error_exposes_timeout_outside_text() -> None:
    from jaicp_api_client.errors import TestWidgetTimeoutError

    assert issubclass(TestWidgetTimeoutError, JaicpError)

    exc = TestWidgetTimeoutError("Таймаут тестового виджета", timeout=0.25)

    assert exc.timeout == 0.25
    assert str(exc) == "Таймаут тестового виджета"
    assert "0.25" not in str(exc)
    assert "0.25" not in repr(exc)
    with pytest.raises(TypeError):
        TestWidgetTimeoutError("Таймаут тестового виджета", 0.25)


def test_report_error_base_stores_details_and_hides_them_from_text() -> None:
    from jaicp_api_client.errors import ReportError

    exc = ReportError(
        "Ошибка формирования отчёта",
        request_id="req-report-1",
        task_id="task-report-1",
        status="failed",
    )

    assert isinstance(exc, JaicpError)
    assert exc.request_id == "req-report-1"
    assert exc.task_id == "task-report-1"
    assert exc.status == "failed"
    assert str(exc) == "Ошибка формирования отчёта"
    assert exc.args == ("Ошибка формирования отчёта",)
    for text in (str(exc), repr(exc)):
        assert "req-report-1" not in text
        assert "task-report-1" not in text
        assert "failed" not in text


def test_report_error_details_default_to_none() -> None:
    from jaicp_api_client.errors import ReportError

    exc = ReportError("Ошибка формирования отчёта")

    assert exc.request_id is None
    assert exc.task_id is None
    assert exc.status is None


def test_report_generation_error_requires_status_and_stores_details() -> None:
    from jaicp_api_client.errors import ReportError, ReportGenerationError

    with pytest.raises(TypeError):
        ReportGenerationError("Отчёт не сформирован", request_id="req-report-2", task_id="task-2")

    exc = ReportGenerationError(
        "Отчёт не сформирован: задача завершилась ошибкой",
        request_id="req-report-2",
        task_id="task-2",
        status="FAILED",
    )

    assert isinstance(exc, ReportError)
    assert exc.request_id == "req-report-2"
    assert exc.task_id == "task-2"
    assert exc.status == "FAILED"
    for text in (str(exc), repr(exc)):
        assert "req-report-2" not in text
        assert "task-2" not in text
        assert "FAILED" not in text


def test_report_platform_error_hides_error_message_from_text() -> None:
    from jaicp_api_client.errors import ReportError, ReportPlatformError

    exc = ReportPlatformError(
        "Ошибка платформы при формировании отчёта",
        request_id="req-report-3",
        task_id="task-3",
        status="FAILED",
        error_code="report.failed",
        error_message="raw-error-message",
    )

    assert isinstance(exc, ReportError)
    assert exc.request_id == "req-report-3"
    assert exc.task_id == "task-3"
    assert exc.status == "FAILED"
    assert exc.error_code == "report.failed"
    assert exc.error_message == "raw-error-message"
    for text in (str(exc), repr(exc)):
        assert "raw-error-message" not in text


def test_report_timeout_error_requires_timeout_and_hides_it_from_text() -> None:
    from jaicp_api_client.errors import ReportError, ReportTimeoutError

    with pytest.raises(TypeError):
        ReportTimeoutError("Таймаут формирования отчёта", request_id="req-report-4")

    exc = ReportTimeoutError(
        "Таймаут формирования отчёта",
        request_id="req-report-4",
        timeout=12.5,
    )

    assert isinstance(exc, ReportError)
    assert exc.request_id == "req-report-4"
    assert exc.timeout == 12.5
    assert str(exc) == "Таймаут формирования отчёта"
    for text in (str(exc), repr(exc)):
        assert "12.5" not in text


def test_report_parse_error_keeps_only_message() -> None:
    from jaicp_api_client.errors import ReportError, ReportParseError

    exc = ReportParseError("Не удалось разобрать CSV-отчёт")

    assert issubclass(ReportParseError, JaicpError)
    assert not issubclass(ReportParseError, ReportError)
    assert str(exc) == "Не удалось разобрать CSV-отчёт"
    assert exc.args == ("Не удалось разобрать CSV-отчёт",)


def test_account_switch_error_hides_ids() -> None:
    exc = AccountSwitchError(
        "Активный аккаунт не совпал",
        requested_account_id=1001,
        actual_account_id=2002,
    )

    assert isinstance(exc, JaicpError)
    assert exc.requested_account_id == 1001
    assert exc.actual_account_id == 2002
    assert str(exc) == "Активный аккаунт не совпал"
    assert "1001" not in repr(exc)
    assert "2002" not in repr(exc)
