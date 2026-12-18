"""Тесты ProjectBackupService веб-контура через MockTransport."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import ApiError, ConfigurationError, NotFoundError, ServerError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.web.account import AccountResolver
from jaicp_api_client.web.backup import ProjectBackupService

BASE = "https://jaicp.example"
ACCOUNT = 1001
PROJECT = "demo-project"
EXPORT_PATH = f"/api/editorbe/accounts/{ACCOUNT}/projects/{PROJECT}/content/export"
IMPORT_PATH = f"/api/editorbe/accounts/{ACCOUNT}/projects/{PROJECT}/content/import"
ZIP_BYTES = b"PK\x03\x04archive-bytes"


def _service(handler: Callable[[httpx.Request], httpx.Response]) -> ProjectBackupService:
    client = httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler))
    config = JaicpConfig(base_url=BASE)
    transport = HttpTransport(base_url=BASE, config=config, client=client)
    resolver = AccountResolver(transport, account_id=ACCOUNT)
    return ProjectBackupService(transport, resolver)


async def test_export_project_sends_accept_and_returns_bytes() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200, content=ZIP_BYTES, headers={"content-type": "application/octet-stream"}
        )

    data = await _service(handler).export_project(PROJECT)

    assert data == ZIP_BYTES
    assert seen[0].method == "GET"
    assert seen[0].url.path == EXPORT_PATH
    assert seen[0].headers["accept"] == "application/octet-stream"


async def test_export_to_file_writes_file(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=ZIP_BYTES)

    target = tmp_path / "backup.zip"
    result = await _service(handler).export_to_file(PROJECT, target)

    assert result == target
    assert target.read_bytes() == ZIP_BYTES


async def test_export_to_file_propagates_os_error(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=ZIP_BYTES)

    target = tmp_path / "missing-dir" / "backup.zip"
    with pytest.raises(OSError):
        await _service(handler).export_to_file(PROJECT, target)


async def test_import_project_bytes_builds_multipart() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={})

    await _service(handler).import_project(PROJECT, ZIP_BYTES)

    request = seen[0]
    assert request.method == "POST"
    assert request.url.path == IMPORT_PATH
    assert dict(request.url.params) == {"commit": "false"}
    assert request.headers["content-type"].startswith("multipart/form-data; boundary=")
    assert b'name="file"' in request.content
    assert b'filename="project.zip"' in request.content
    assert b"application/zip" in request.content
    assert ZIP_BYTES in request.content


async def test_import_project_path_uses_file_name_and_commit_true(tmp_path: Path) -> None:
    archive = tmp_path / "backup.zip"
    archive.write_bytes(ZIP_BYTES)
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={})

    await _service(handler).import_project(PROJECT, archive, commit=True)

    assert dict(seen[0].url.params) == {"commit": "true"}
    assert b'filename="backup.zip"' in seen[0].content
    assert ZIP_BYTES in seen[0].content


async def test_import_missing_path_rejected_before_request(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    with pytest.raises(ConfigurationError):
        await _service(handler).import_project(PROJECT, tmp_path / "absent.zip")


@pytest.mark.parametrize("project", ["", "   ", ".", "..", "a/b"])
async def test_validates_project_name(project: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    service = _service(handler)
    with pytest.raises(ConfigurationError):
        await service.export_project(project)
    with pytest.raises(ConfigurationError):
        await service.import_project(project, ZIP_BYTES)


async def test_quotes_project_name() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=b"zip")

    await _service(handler).export_project("my project")

    assert seen[0].url.raw_path == (
        f"/api/editorbe/accounts/{ACCOUNT}/projects/my%20project/content/export".encode()
    )


@pytest.mark.parametrize(
    ("status", "expected"),
    [(404, NotFoundError), (406, ApiError), (500, ServerError)],
)
async def test_export_errors_are_propagated(status: int, expected: type[Exception]) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json={"error": "x"})

    with pytest.raises(expected):
        await _service(handler).export_project(PROJECT)


@pytest.mark.parametrize(
    ("status", "expected"),
    [(404, NotFoundError), (500, ServerError)],
)
async def test_import_errors_are_propagated(status: int, expected: type[Exception]) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json={"error": "x"})

    with pytest.raises(expected):
        await _service(handler).import_project(PROJECT, ZIP_BYTES)
