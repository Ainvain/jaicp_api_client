"""Тесты SecretsService веб-контура через MockTransport."""

from __future__ import annotations

import json
import logging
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
from jaicp_api_client.secrets import Secret
from jaicp_api_client.web.account import AccountResolver
from jaicp_api_client.web.secrets import SecretsService

BASE = "https://jaicp.example"
ACCOUNT = 1001
PROJECT = "demo-project"
SEC_PATH = f"/api/integrationadapter/v1/accounts/{ACCOUNT}/projects/{PROJECT}/secrets"


def _metadata_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "accountId": ACCOUNT,
        "projectId": PROJECT,
        "secretName": "R2_SECRET",  # pragma: allowlist secret
        "creationDate": "2026-01-15T10:00:00.000Z",
        "updateDate": "2026-01-15T10:05:00Z",
        "lastUserId": "1002",
    }
    payload.update(overrides)
    return payload


def _service(handler: Callable[[httpx.Request], httpx.Response]) -> SecretsService:
    client = httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler))
    config = JaicpConfig(base_url=BASE)
    transport = HttpTransport(base_url=BASE, config=config, client=client)
    resolver = AccountResolver(transport, account_id=ACCOUNT)
    return SecretsService(transport, resolver)


def _json(data: object, status: int = 200) -> httpx.Response:
    return httpx.Response(status, json=data)


async def test_list_returns_metadata_only() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json([_metadata_payload()])

    items = await _service(handler).list(PROJECT)

    assert seen[0].method == "GET"
    assert seen[0].url.path == SEC_PATH
    assert [item.secret_name for item in items] == ["R2_SECRET"]
    assert not hasattr(items[0], "secret_value")


async def test_create_update_delete_send_secret_value() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json({})

    service = _service(handler)
    await service.create(PROJECT, "R2_SECRET", Secret("secret-1"))
    await service.update(PROJECT, "R2_SECRET", "secret-2")
    await service.delete(PROJECT, "R2_SECRET")

    assert [request.method for request in seen] == ["POST", "PUT", "DELETE"]
    assert [request.url.path for request in seen] == [
        f"{SEC_PATH}/R2_SECRET",
        f"{SEC_PATH}/R2_SECRET",
        f"{SEC_PATH}/R2_SECRET",
    ]
    assert json.loads(seen[0].content) == {"secretValue": "secret-1"}  # pragma: allowlist secret
    assert json.loads(seen[1].content) == {"secretValue": "secret-2"}  # pragma: allowlist secret


async def test_quotes_project_and_secret_names() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _json({})

    await _service(handler).create("my project", "my secret", "v")

    assert (
        seen[0].url.raw_path
        == (
            f"/api/integrationadapter/v1/accounts/{ACCOUNT}/projects/my%20project/"
            "secrets/my%20secret"
        ).encode()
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
        await _service(handler).list(PROJECT)


async def test_secret_values_are_not_logged(caplog: pytest.LogCaptureFixture) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return _json({})

    caplog.set_level(logging.DEBUG, logger="jaicp_api_client")
    await _service(handler).create(PROJECT, "R2_SECRET", "very-private-value")

    assert "very-private-value" not in caplog.text
