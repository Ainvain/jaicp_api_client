"""Тесты content-моделей и ProjectContentService (веб-API)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest

from jaicp_api_client.errors import ConfigurationError, ModelDecodeError
from jaicp_api_client.models.base import parse_into
from jaicp_api_client.web.models import ContentFile, ContentFileInfo, ContentTree


def test_content_tree_parses_known_and_unknown_fields() -> None:
    tree = parse_into(
        ContentTree,
        {
            "mainFile": "/src/main.sc",
            "files": [
                {
                    "name": "/src/main.sc",
                    "lastModified": 1797666887663,
                    "hasLocalChanges": False,
                    "storageType": "local",
                }
            ],
            "dependencies": [{"name": "/lib/a.sc", "lastModified": 0, "hasLocalChanges": True}],
            "systemDependencies": [
                {"name": "/sys/a.sc", "lastModified": 1797666887000, "hasLocalChanges": False}
            ],
        },
    )

    assert tree.main_file == "/src/main.sc"
    assert isinstance(tree.files[0], ContentFileInfo)
    assert tree.files[0].name == "/src/main.sc"
    assert tree.files[0].last_modified == datetime.fromtimestamp(1797666887663 / 1000, tz=UTC)
    assert tree.files[0].has_local_changes is False
    assert tree.files[0].model_extra == {"storageType": "local"}
    assert tree.dependencies[0].last_modified is None
    assert tree.dependencies[0].has_local_changes is True
    assert tree.system_dependencies[0].name == "/sys/a.sc"


def test_content_tree_allows_missing_optional_fields() -> None:
    tree = parse_into(ContentTree, {})

    assert tree.main_file is None
    assert tree.files == []
    assert tree.dependencies == []
    assert tree.system_dependencies == []


def test_content_file_parses_and_allows_empty_content() -> None:
    file = parse_into(
        ContentFile,
        {"name": "/src/empty.sc", "lastModified": 1797666887663, "content": ""},
    )

    assert file.name == "/src/empty.sc"
    assert file.content == ""
    assert file.last_modified == datetime.fromtimestamp(1797666887663 / 1000, tz=UTC)


@pytest.mark.parametrize("bad_date", [True, "2026-12-19", "bad-date", 10**100])
def test_content_models_reject_bad_dates_without_values(bad_date: object) -> None:
    with pytest.raises(ModelDecodeError) as tree_info:
        parse_into(ContentTree, {"files": [{"name": "/a.sc", "lastModified": bad_date}]})
    with pytest.raises(ModelDecodeError) as file_info:
        parse_into(
            ContentFile,
            {"name": "/a.sc", "lastModified": bad_date, "content": "x"},
        )

    assert "2026-12-19" not in str(tree_info.value)
    assert "bad-date" not in str(file_info.value)


def test_content_file_requires_name_and_content() -> None:
    with pytest.raises(ModelDecodeError):
        parse_into(ContentFile, {"name": "/a.sc"})
    with pytest.raises(ModelDecodeError):
        parse_into(ContentFile, {"content": "x"})


class _Api:
    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.spec: Any = None

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        spec = self.spec
        if callable(spec):
            result = spec(request)
            if isinstance(result, httpx.Response):
                return result
            return httpx.Response(200, json=result)
        if isinstance(spec, httpx.Response):
            spec.request = request
            return spec
        return httpx.Response(200, json=spec if spec is not None else {})


async def _make_content(
    api: _Api,
) -> tuple[Any, httpx.AsyncClient]:
    from jaicp_api_client.config import JaicpConfig
    from jaicp_api_client.http.transport import HttpTransport
    from jaicp_api_client.web.account import AccountResolver
    from jaicp_api_client.web.content import ProjectContentService

    base = "https://jaicp.example"
    client = httpx.AsyncClient(transport=httpx.MockTransport(api.handler), base_url=base)
    transport = HttpTransport(base_url=base, config=JaicpConfig(base_url=base), client=client)
    account = AccountResolver(transport, account_id=42)
    return ProjectContentService(transport, account), client


def _tree_payload() -> dict[str, Any]:
    return {
        "mainFile": "/src/main.sc",
        "files": [{"name": "/src/main.sc", "lastModified": 0, "hasLocalChanges": False}],
        "dependencies": [],
        "systemDependencies": [],
    }


def _file_payload(name: str = "/src/main.sc", content: str = "theme: /") -> dict[str, Any]:
    return {"name": name, "lastModified": 1797666887663, "content": content}


async def test_content_service_tree_read_write_delete_push() -> None:
    api = _Api()

    def handle(request: httpx.Request) -> Any:
        path = request.url.path
        if request.method == "GET" and path.endswith("/content/tree"):
            return _tree_payload()
        if request.method == "GET" and path.endswith("/content/file"):
            return _file_payload()
        if request.method == "POST" and path.endswith("/content/file"):
            sent = json.loads(request.content)
            return _file_payload(name=sent["name"], content=sent["content"])
        if request.method == "DELETE" and path.endswith("/content/file"):
            return {}
        if request.method == "POST" and path.endswith("/content/push"):
            return {}
        raise AssertionError((request.method, path))

    api.spec = handle
    service, client = await _make_content(api)
    async with client:
        tree = await service.tree("demo project")
        read = await service.read_file("demo project", "/src/main.sc")
        written = await service.write_file("demo project", "/src/main.sc", "theme: /", force=True)
        written_no_force = await service.write_file("demo project", "/src/main.sc", "", force=False)
        deleted = await service.delete_file("demo project", "/src/main.sc")
        pushed = await service.push("demo project", "update bot")

    from jaicp_api_client.web.models import ContentFile, ContentTree

    assert isinstance(tree, ContentTree)
    assert tree.main_file == "/src/main.sc"
    assert isinstance(read, ContentFile)
    assert read.content == "theme: /"
    assert isinstance(written, ContentFile)
    assert written.name == "/src/main.sc"
    assert written_no_force.content == ""
    assert deleted is None
    assert pushed is None

    assert len(api.requests) == 6
    first = api.requests[0]
    assert first.method == "GET"
    assert first.url.path == "/api/editorbe/accounts/42/projects/demo project/content/tree"
    assert b"demo%20project" in first.url.raw_path
    assert list(first.url.params) == []

    read_request = api.requests[1]
    assert read_request.method == "GET"
    assert read_request.url.path.endswith("/content/file")
    assert read_request.url.params["file"] == "/src/main.sc"

    write_request = api.requests[2]
    assert write_request.method == "POST"
    assert write_request.url.path.endswith("/content/file")
    assert write_request.url.params["file"] == "/src/main.sc"
    assert write_request.url.params["force"] == "true"

    assert json.loads(write_request.content) == {
        "name": "/src/main.sc",
        "content": "theme: /",
    }
    write_no_force = api.requests[3]
    assert write_no_force.url.params["force"] == "false"
    assert json.loads(write_no_force.content) == {"name": "/src/main.sc", "content": ""}

    delete_request = api.requests[4]
    assert delete_request.method == "DELETE"
    assert delete_request.url.path.endswith("/content/file")
    assert delete_request.url.params["file"] == "/src/main.sc"

    push_request = api.requests[5]
    assert push_request.method == "POST"
    assert push_request.url.path.endswith("/content/push")
    assert json.loads(push_request.content) == {"commitMessage": "update bot"}


async def test_content_service_maps_errors() -> None:
    from jaicp_api_client.errors import ApiError, NotFoundError, ServerError

    api = _Api()
    service, client = await _make_content(api)
    async with client:
        api.spec = lambda request: httpx.Response(
            400,
            json={
                "error": "editorbe.validation.file_path_slash",
                "message": "File path must starts with /",
            },
        )
        with pytest.raises(ApiError) as info:
            await service.read_file("demo", "/src/main.sc")
        assert "editorbe.validation.file_path_slash" not in str(info.value)

        api.spec = lambda request: httpx.Response(404, json={})
        with pytest.raises(NotFoundError):
            await service.tree("demo")

        api.spec = lambda request: httpx.Response(500, content=b"boom")
        with pytest.raises(ServerError):
            await service.delete_file("demo", "/src/main.sc")


async def test_content_service_validates_before_requests() -> None:
    api = _Api()
    service, client = await _make_content(api)
    async with client:
        for short_name in ("", "  ", "a/b", ".."):
            with pytest.raises(ConfigurationError):
                await service.tree(short_name)
        with pytest.raises(ConfigurationError):
            await service.read_file("demo", "src/main.sc")
        with pytest.raises(ConfigurationError):
            await service.write_file("demo", "/src/../secret", "x")
        with pytest.raises(ConfigurationError):
            await service.delete_file("demo", "/src/")
        with pytest.raises(ConfigurationError):
            await service.write_file("demo", "/src/main.sc", 123)  # type: ignore[arg-type]
        with pytest.raises(ConfigurationError):
            await service.push("demo", "")
        with pytest.raises(ConfigurationError):
            await service.push("demo", "   ")

    assert api.requests == []


def test_content_service_docstrings_warn_about_mutation() -> None:
    from jaicp_api_client.web.content import ProjectContentService

    for name in ("write_file", "delete_file", "push"):
        doc = (getattr(ProjectContentService, name).__doc__ or "").lower()
        assert "изменя" in doc
        assert "проект" in doc


def test_content_models_and_service_exported_from_web_package() -> None:
    import jaicp_api_client.web as web

    for name in ("ContentFile", "ContentFileInfo", "ContentTree", "ProjectContentService"):
        assert name in web.__all__
        assert getattr(web, name) is not None
