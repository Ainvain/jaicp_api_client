"""Тесты скачивания файлов отчётов веб-сессией через MockTransport."""

from __future__ import annotations

import io
import zipfile
from collections.abc import Callable

import httpx
import pytest

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import ApiError, ConfigurationError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.reporter import ReportSettings, ReportTask
from jaicp_api_client.report_parsing import ReportTable
from jaicp_api_client.web.account import AccountResolver
from jaicp_api_client.web.reports import ReportFile, ReportFilesService

BASE = "https://jaicp.example"
ACCOUNT = 1001
DOWNLOAD_PATH = f"/api/reporter/accounts/{ACCOUNT}/reports/tasks/task-1/download"


def _service(
    handler: Callable[[httpx.Request], httpx.Response],
    *,
    account_id: int = ACCOUNT,
) -> ReportFilesService:
    client = httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler))
    transport = HttpTransport(
        base_url=BASE,
        config=JaicpConfig(base_url=BASE),
        default_headers={"Product": "botadmin"},
        client=client,
    )
    return ReportFilesService(transport, AccountResolver(transport, account_id=account_id))


def _task(**overrides: object) -> ReportTask:
    data: dict[str, object] = {
        "task_id": "task-1",
        "account_id": ACCOUNT,
        "creation_time": "2026-12-19T10:00:00Z",
        "status": "COMPLETED",
        "report_type": "REPORT",
        "settings": ReportSettings(file_type="CSV", with_header=False, delimiter=";"),
    }
    data.update(overrides)
    return ReportTask.model_validate(data)


def _minimal_xlsx() -> bytes:
    sheet = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        "<sheetData>"
        '<row r="1"><c r="A1" t="inlineStr"><is><t>Заголовок</t></is></c></row>'
        "</sheetData></worksheet>"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("xl/worksheets/sheet1.xml", sheet)
    return buffer.getvalue()


async def test_download_builds_path_and_returns_file_fields() -> None:
    seen: list[httpx.Request] = []
    content = b"col1;col2\n1;2\n"

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            content=content,
            headers={
                "content-type": "text/csv",
                "content-disposition": ("attachment; filename*=UTF-8''messages_2026-12-19.csv"),
            },
        )

    file = await _service(handler).download(_task())

    assert len(seen) == 1
    request = seen[0]
    assert request.method == "GET"
    assert request.url.path == DOWNLOAD_PATH
    assert request.headers["accept"] == "*/*"
    assert request.headers["product"] == "botadmin"
    assert file.content == content
    assert file.content_type == "text/csv"
    assert file.filename == "messages_2026-12-19.csv"
    assert file.file_type == "CSV"
    assert file.with_header is False
    assert file.delimiter == ";"


async def test_download_uses_task_file_url_when_present() -> None:
    path = f"/api/reporter/accounts/{ACCOUNT}/reports/tasks/custom-task/download"
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=b"a,b\n1,2\n")

    await _service(handler).download(_task(file_url=path))

    assert seen[0].url.path == path


async def test_download_explicit_settings_override_task_settings() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"x")

    file = await _service(handler).download(
        _task(),
        file_type="XLSX",
        with_header=True,
        delimiter=",",
    )

    assert file.file_type == "XLSX"
    assert file.with_header is True
    assert file.delimiter == ","


async def test_download_from_string_url_uses_defaults() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=b"a,b\n1,2\n")

    file = await _service(handler).download(DOWNLOAD_PATH)

    assert seen[0].url.path == DOWNLOAD_PATH
    assert file.file_type is None
    assert file.with_header is True
    assert file.delimiter == ","


async def test_download_task_without_settings_uses_defaults() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"a,b\n1,2\n")

    file = await _service(handler).download(_task(settings=None))

    assert file.file_type is None
    assert file.with_header is True
    assert file.delimiter == ","


async def test_downloaded_csv_file_parses() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"a;b\n1;2\n")

    task = _task(settings=ReportSettings(file_type="CSV", with_header=True, delimiter=";"))
    file = await _service(handler).download(task)

    table = file.parse()

    assert table == ReportTable(headers=("a", "b"), rows=(("1", "2"),))


async def test_file_with_none_type_and_zip_content_parses_as_xlsx() -> None:
    path = f"/api/reporter/accounts/{ACCOUNT}/reports/tasks/task-x/download"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=_minimal_xlsx())

    file = await _service(handler).download(path)
    table = file.parse()

    assert file.file_type is None
    assert table.headers == ("Заголовок",)
    assert table.rows == ()


async def test_download_rejects_task_from_other_account_before_request() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    with pytest.raises(ConfigurationError):
        await _service(handler).download(_task(account_id=2002))


async def test_download_rejects_unsupported_task_type_before_request() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    with pytest.raises(ConfigurationError):
        await _service(handler).download(42)  # type: ignore[arg-type]


async def test_download_rejects_file_url_from_other_account_before_request() -> None:
    path = "/api/reporter/accounts/2002/reports/tasks/task-1/download"

    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    with pytest.raises(ConfigurationError):
        await _service(handler).download(_task(file_url=path))


@pytest.mark.parametrize(
    "file_url",
    [
        "https://jaicp.example/api/reporter/accounts/1001/reports/tasks/task-1/download",
        f"{DOWNLOAD_PATH}?x=1",
        "/api/reporter/accounts/1001/reports/tasks/../download",
    ],
)
async def test_download_rejects_invalid_task_file_url_before_request(file_url: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    with pytest.raises(ConfigurationError):
        await _service(handler).download(_task(file_url=file_url))


@pytest.mark.parametrize(
    "url",
    [
        "",
        "https://jaicp.example/api/reporter/accounts/1001/reports/tasks/task-1/download",
        f"{DOWNLOAD_PATH}?x=1",
        "/api/reporter/accounts/1001/reports/tasks/../download",
    ],
)
async def test_download_rejects_invalid_url_string_before_request(url: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    with pytest.raises(ConfigurationError):
        await _service(handler).download(url)


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        ('attachment; filename="plain.csv"', "plain.csv"),
        ("attachment; filename*=UTF-8''messages_2026-12-19.csv", "messages_2026-12-19.csv"),
        (
            "attachment; filename=\"fallback.csv\"; filename*=UTF-8''preferred.csv",
            "preferred.csv",
        ),
        (
            "attachment; filename*=UTF-8''preferred.csv; filename=\"fallback.csv\"",
            "preferred.csv",
        ),
    ],
)
async def test_download_parses_filename_from_content_disposition(
    header: str, expected: str
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"x", headers={"content-disposition": header})

    file = await _service(handler).download(_task())

    assert file.filename == expected


@pytest.mark.parametrize(
    "header",
    [
        'attachment; filename="../evil.csv"',
        r'attachment; filename="..\evil.csv"',
        'attachment; filename="%2E%2E%2Fevil.csv"',
        'attachment; filename="..%5Cevil.csv"',
        "attachment; filename*=UTF-8''%2E%2E%2Fevil.csv",
        "attachment; filename*=UTF-8''..%5Cevil.csv",
    ],
)
async def test_download_filename_uses_only_safe_basename(header: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"x", headers={"content-disposition": header})

    file = await _service(handler).download(_task())

    assert file.filename == "evil.csv"


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"content-disposition": ""},
        {"content-disposition": "attachment"},
        {"content-disposition": 'attachment; filename=""'},
        {"content-disposition": "attachment; filename="},
        {"content-disposition": 'attachment; filename=".."'},
        {"content-disposition": 'attachment; filename="."'},
        {"content-disposition": 'attachment; filename="../"'},
        {"content-disposition": 'attachment; filename="unterminated'},
        {"content-disposition": "attachment; filename*=UTF-8''"},
        {"content-disposition": "attachment; filename*=bad"},
    ],
)
async def test_download_invalid_content_disposition_gives_none(
    headers: dict[str, str],
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"x", headers=headers)

    file = await _service(handler).download(_task())

    assert file.filename is None


@pytest.mark.parametrize(
    ("status", "headers"),
    [
        (302, {}),
        (302, {"location": f"{BASE}/other"}),
        (404, {}),
        (500, {}),
    ],
)
async def test_download_non_2xx_raises_api_error(status: int, headers: dict[str, str]) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(status, headers=headers)

    with pytest.raises(ApiError):
        await _service(handler).download(_task())

    assert len(seen) == 1


async def test_report_file_parse_overrides_stored_properties() -> None:
    file = ReportFile(
        content=b"a;b\n1;2\n",
        content_type="text/csv",
        filename="x.csv",
        file_type="XLSX",
        with_header=True,
        delimiter=",",
    )

    table = file.parse(file_type="CSV", delimiter=";", with_header=False)

    assert table == ReportTable(headers=(), rows=(("a", "b"), ("1", "2")))


def test_report_file_repr_and_str_hide_content_and_filename() -> None:
    content = b"secret-report-content"
    file = ReportFile(
        content=content,
        content_type="text/csv",
        filename="secret-name.csv",
        file_type="CSV",
        with_header=True,
        delimiter=",",
    )

    assert repr(file) == "ReportFile(size=21, file_type='CSV')"
    assert str(file) == "ReportFile(size=21, file_type='CSV')"
    assert "secret" not in repr(file)
    assert "secret" not in str(file)


def test_report_file_is_slotted() -> None:
    file = ReportFile(
        content=b"x",
        content_type=None,
        filename=None,
        file_type=None,
        with_header=True,
        delimiter=",",
    )

    assert not hasattr(file, "__dict__")
