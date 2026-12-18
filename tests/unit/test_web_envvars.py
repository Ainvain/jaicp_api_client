"""Тесты EnvVarsService веб-контура через MockTransport."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable

import httpx
import pytest

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import (
    ApiError,
    ConfigurationError,
    ModelDecodeError,
    NotFoundError,
    ServerError,
)
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.secrets import Secret
from jaicp_api_client.web.account import AccountResolver
from jaicp_api_client.web.envvars import EnvVarsService

BASE = "https://jaicp.example"
ACCOUNT = 1001
PROJECT = "demo-project"
EV_PATH = f"/api/editorbe/accounts/{ACCOUNT}/projects/{PROJECT}/envvars"


def _envvar_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "accountId": ACCOUNT,
        "projectId": PROJECT,
        "envVarName": "R2_VAR",
        "envVarValue": "plain-value-123",
        "creationDate": 1797602260084,
        "updateDate": 1797602260369,
        "lastUserId": "1002",
        "exported": True,
        "published": True,
        "toDelete": False,
    }
    payload.update(overrides)
    return payload


def _service(
    handler: Callable[[httpx.Request], httpx.Response],
    *,
    auto_apply: bool = False,
) -> EnvVarsService:
    client = httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler))
    config = JaicpConfig(base_url=BASE)
    transport = HttpTransport(base_url=BASE, config=config, client=client)
    resolver = AccountResolver(transport, account_id=ACCOUNT)
    return EnvVarsService(transport, resolver, auto_apply=auto_apply)


def _json(data: object, status: int = 200) -> httpx.Response:
    return httpx.Response(status, json=data)


async def test_list_parses_envvars_and_masks_values() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json([_envvar_payload()])

    items = await _service(handler).list(PROJECT)

    assert seen[0].method == "GET"
    assert seen[0].url.path == EV_PATH
    assert [item.env_var_name for item in items] == ["R2_VAR"]
    assert isinstance(items[0].env_var_value, Secret)
    assert "plain-value-123" not in repr(items)


async def test_list_rejects_bad_shape() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return _json({"items": []})

    with pytest.raises(ModelDecodeError) as exc_info:
        await _service(handler).list(PROJECT)

    assert exc_info.value.model == "list[EnvVar]"


async def test_create_sends_exported_flag_without_apply_by_default() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json({})

    await _service(handler).create(PROJECT, "R2_VAR", Secret("v1"))

    assert [request.method for request in seen] == ["POST"]
    assert seen[0].url.path == f"{EV_PATH}/R2_VAR"
    assert json.loads(seen[0].content) == {"envVarValue": "v1", "isExported": False}


async def test_create_with_is_exported_true_and_auto_apply() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json({})

    await _service(handler).create(PROJECT, "R2_VAR", "v1", is_exported=True, auto_apply=True)

    assert [request.method for request in seen] == ["POST", "PUT"]
    assert json.loads(seen[0].content) == {"envVarValue": "v1", "isExported": True}
    assert seen[1].url.path == f"{EV_PATH}/apply"


async def test_service_level_auto_apply_and_per_call_override() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json({})

    service = _service(handler, auto_apply=True)
    await service.create(PROJECT, "A", "1")
    assert [request.method for request in seen] == ["POST", "PUT"]

    seen.clear()
    await service.create(PROJECT, "B", "2", auto_apply=False)
    assert [request.method for request in seen] == ["POST"]


async def test_update_with_explicit_flag_sends_it() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json({})

    service = _service(handler)
    await service.update(PROJECT, "R2_VAR", "v2", is_exported=True)
    await service.update(PROJECT, "R2_VAR", "v3", is_exported=False)

    assert [request.method for request in seen] == ["PUT", "PUT"]
    assert json.loads(seen[0].content) == {"envVarValue": "v2", "isExported": True}
    assert json.loads(seen[1].content) == {"envVarValue": "v3", "isExported": False}


async def test_update_without_flag_preserves_current_exported() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.method == "GET":
            return _json([_envvar_payload(exported=True)])
        return _json({})

    await _service(handler).update(PROJECT, "R2_VAR", "v2")

    assert [request.method for request in seen] == ["GET", "PUT"]
    assert json.loads(seen[1].content) == {"envVarValue": "v2", "isExported": True}


async def test_update_without_flag_missing_var_raises_not_found() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json([])

    with pytest.raises(NotFoundError):
        await _service(handler).update(PROJECT, "missing", "v2")

    assert [request.method for request in seen] == ["GET"]


async def test_delete_and_apply() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json({})

    service = _service(handler)
    await service.delete(PROJECT, "R2_VAR")
    await service.delete(PROJECT, "R2_VAR", auto_apply=True)
    await service.apply(PROJECT)

    assert seen[0].method == "DELETE"
    assert seen[0].url.path == f"{EV_PATH}/R2_VAR"
    assert [request.method for request in seen[1:]] == ["DELETE", "PUT", "PUT"]
    assert seen[2].url.path == f"{EV_PATH}/apply"
    assert seen[3].url.path == f"{EV_PATH}/apply"


async def test_quotes_project_and_variable_names() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json({})

    await _service(handler).create("my project", "my var", "v")

    assert seen[0].url.raw_path == (
        f"/api/editorbe/accounts/{ACCOUNT}/projects/my%20project/envvars/my%20var".encode()
    )


@pytest.mark.parametrize(
    ("project", "name", "value"),
    [
        ("", "A", "v"),
        (" ", "A", "v"),
        (PROJECT, "", "v"),
        (PROJECT, "A", ""),
        (PROJECT, "A", Secret(None)),
    ],
)
async def test_validates_arguments_before_request(
    project: str, name: str, value: Secret | str
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("запрос не должен отправляться")

    with pytest.raises(ConfigurationError):
        await _service(handler).create(project, name, value)


@pytest.mark.parametrize(
    ("status", "expected"),
    [(400, ApiError), (404, NotFoundError), (500, ServerError)],
)
async def test_errors_are_propagated(status: int, expected: type[Exception]) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json={"error": "x", "message": "y"})

    with pytest.raises(expected):
        await _service(handler).list(PROJECT)


async def test_secret_values_are_not_logged(caplog: pytest.LogCaptureFixture) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return _json([_envvar_payload(envVarValue="very-secret-value")])
        return _json({})

    service = _service(handler)
    caplog.set_level(logging.DEBUG, logger="jaicp_api_client")
    await service.list(PROJECT)
    await service.create(PROJECT, "R2_VAR", "very-secret-value")

    assert "very-secret-value" not in caplog.text
