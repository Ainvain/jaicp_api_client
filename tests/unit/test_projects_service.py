"""Тесты ProjectService через HttpTransport и httpx.MockTransport."""

from __future__ import annotations

import json
from collections.abc import Callable

import httpx
import pytest

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import (
    ApiError,
    AuthenticationError,
    ConfigurationError,
    NotFoundError,
    ServerError,
)
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.enums import ProjectSortField
from jaicp_api_client.models.project import ProjectCreate, ProjectSettings, ProjectUpdate
from jaicp_api_client.services.projects import ProjectService

BASE = "https://jaicp.example"


def _project_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "id": 7,
        "name": "Demo",
        "shortName": "demo",
        "botChannelsType": "CHAT_BOT",
        "lastModificationTime": "2026-01-15T10:00:00Z",
        "tagLabels": [],
        "repository": {"url": None, "login": None, "authType": None, "justAiKey": None},
        "botChannels": [],
        "product": "botadmin",
        "defaultBranch": "master",
        "contentDirectory": ".",
    }
    payload.update(overrides)
    return payload


def _service(handler: Callable[[httpx.Request], httpx.Response]) -> ProjectService:
    client = httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler))
    transport = HttpTransport(base_url=BASE, config=JaicpConfig(base_url=BASE), client=client)
    return ProjectService(transport)


def _json(data: object, status: int = 200) -> httpx.Response:
    return httpx.Response(status, json=data)


async def test_list_passes_paging_without_sorting_field() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json(
            {
                "projects": [_project_payload()],
                "paging": {"pageNum": 1, "pageSize": 5, "totalCount": 1},
            }
        )

    result = await _service(handler).list(page=1, size=5)

    assert seen[0].method == "GET"
    assert seen[0].url.path == "/api/v1/projects"
    assert dict(seen[0].url.params) == {"page": "1", "size": "5"}
    assert "sortingField" not in seen[0].url.params
    assert result.paging.total_count == 1
    assert result.projects[0].id == 7


@pytest.mark.parametrize(("page", "size"), [(-1, 20), (0, 0), (0, -5)])
async def test_list_validates_paging(page: int, size: int) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    with pytest.raises(ConfigurationError):
        await _service(handler).list(page=page, size=size)


async def test_list_sorts_page_client_side() -> None:
    projects = [
        _project_payload(
            id=1, shortName="b", name="beta", lastModificationTime="2026-01-03T00:00:00Z"
        ),
        _project_payload(
            id=2, shortName="A", name="Alpha", lastModificationTime="2026-01-01T00:00:00Z"
        ),
        _project_payload(
            id=3, shortName="c", name="gamma", lastModificationTime="2026-01-02T00:00:00Z"
        ),
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        return _json(
            {"projects": projects, "paging": {"pageNum": 0, "pageSize": 20, "totalCount": 3}}
        )

    service = _service(handler)
    by_short = await service.list(sort_by=ProjectSortField.SHORT_NAME)
    by_short_desc = await service.list(sort_by=ProjectSortField.SHORT_NAME, descending=True)
    by_name = await service.list(sort_by=ProjectSortField.NAME)
    by_time = await service.list(sort_by=ProjectSortField.LAST_MODIFICATION_TIME)

    assert [p.id for p in by_short.projects] == [2, 1, 3]
    assert [p.id for p in by_short_desc.projects] == [3, 1, 2]
    assert [p.id for p in by_name.projects] == [2, 1, 3]
    assert [p.id for p in by_time.projects] == [2, 3, 1]

    by_name_str = await service.list(sort_by="name")  # type: ignore[arg-type]
    assert [p.id for p in by_name_str.projects] == [2, 1, 3]


async def test_list_rejects_unknown_sort_field() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    with pytest.raises(ConfigurationError):
        await _service(handler).list(sort_by="unknown")  # type: ignore[arg-type]


async def test_list_rejects_descending_without_sort_field() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    with pytest.raises(ConfigurationError):
        await _service(handler).list(descending=True)


@pytest.mark.parametrize("project_id", [0, -1])
async def test_get_validates_project_id(project_id: int) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    with pytest.raises(ConfigurationError):
        await _service(handler).get(project_id)


async def test_get_and_get_by_short_name() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json(_project_payload())

    service = _service(handler)
    await service.get(7)
    await service.get_by_short_name("my project")

    assert seen[0].url.path == "/api/v1/projects/7"
    assert seen[1].url.raw_path == b"/api/v1/projects/my%20project/by-project-short-name"


@pytest.mark.parametrize("short_name", ["", ".", "..", "a/b", "a\\b"])
async def test_get_by_short_name_rejects_bad_segment(short_name: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    with pytest.raises(ConfigurationError):
        await _service(handler).get_by_short_name(short_name)


async def test_create_sends_only_set_fields_and_project_settings_data() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json(_project_payload(), status=200)

    payload = ProjectCreate(name="Demo", project_settings=ProjectSettings(language="ru"))
    created = await _service(handler).create(payload)

    assert created.id == 7
    assert seen[0].method == "POST"
    assert seen[0].url.path == "/api/v1/projects"
    assert json.loads(seen[0].content) == {
        "name": "Demo",
        "projectSettingsData": {"language": "ru"},
    }


async def test_update_sends_put_with_project_settings_data() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json(_project_payload(description="new"))

    updated = await _service(handler).update(
        7,
        ProjectUpdate(
            name="Demo", description="new", project_settings=ProjectSettings(language="ru")
        ),
    )

    assert updated.description == "new"
    assert seen[0].method == "PUT"
    assert seen[0].url.path == "/api/v1/projects/7"
    assert json.loads(seen[0].content) == {
        "name": "Demo",
        "description": "new",
        "projectSettingsData": {"language": "ru"},
    }


async def test_update_validates_project_id() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    with pytest.raises(ConfigurationError):
        await _service(handler).update(0, ProjectUpdate(name="Demo"))


async def test_delete_returns_project() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json(_project_payload())

    deleted = await _service(handler).delete(7)

    assert deleted.id == 7
    assert seen[0].method == "DELETE"
    assert seen[0].url.path == "/api/v1/projects/7"


async def test_delete_validates_project_id() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    with pytest.raises(ConfigurationError):
        await _service(handler).delete(-1)


async def test_clone_passes_name_query() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json(_project_payload(id=8, shortName="demo-copy"))

    cloned = await _service(handler).clone(7, "Copy")

    assert cloned.id == 8
    assert seen[0].method == "POST"
    assert seen[0].url.path == "/api/v1/projects/7/clone"
    assert dict(seen[0].url.params) == {"name": "Copy"}


@pytest.mark.parametrize("name", ["", "   "])
async def test_clone_rejects_empty_name(name: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    with pytest.raises(ConfigurationError):
        await _service(handler).clone(7, name)


async def test_clone_validates_project_id() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    with pytest.raises(ConfigurationError):
        await _service(handler).clone(0, "Copy")


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (400, ApiError),
        (401, AuthenticationError),
        (404, NotFoundError),
        (500, ServerError),
    ],
)
async def test_errors_are_propagated(status: int, expected: type[Exception]) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json={"error": "x", "message": "y"})

    with pytest.raises(expected):
        await _service(handler).get(7)
