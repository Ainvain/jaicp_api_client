"""Тесты NlpTokenService: выпуск, чтение и отзыв токена NLP Direct."""

from __future__ import annotations

from typing import Any

import httpx
import pytest

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import ConfigurationError, ResponseDecodeError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.secrets import Secret
from jaicp_api_client.web.account import AccountResolver
from jaicp_api_client.web.nlp_token import NlpTokenService

TOKEN = "123e4567-e89b-12d3-a456-426614174000"
TOKEN2 = "223e4567-e89b-12d3-a456-426614174000"


class Api:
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
        if isinstance(spec, str):
            return httpx.Response(
                200, content=spec.encode("utf-8"), headers={"content-type": "application/json"}
            )
        return httpx.Response(200, json={})


async def _make(api: Api) -> tuple[NlpTokenService, HttpTransport, httpx.AsyncClient]:
    base = "https://jaicp.example"
    client = httpx.AsyncClient(transport=httpx.MockTransport(api.handler), base_url=base)
    transport = HttpTransport(base_url=base, config=JaicpConfig(base_url=base), client=client)
    account = AccountResolver(transport, account_id=42)
    return NlpTokenService(transport, account), transport, client


async def test_get_create_delete_paths_methods_and_values() -> None:
    api = Api()
    api.spec = TOKEN
    service, transport, client = await _make(api)
    async with client:
        got = await service.get("demo")
        api.spec = TOKEN2
        created = await service.create("demo")
        api.spec = {}
        deleted = await service.delete("demo")
        api.spec = httpx.Response(204)
        deleted_empty = await service.delete("demo")

    assert isinstance(got, Secret)
    assert got.reveal() == TOKEN
    assert isinstance(created, Secret)
    assert created.reveal() == TOKEN2
    assert created != got
    assert deleted is None
    assert deleted_empty is None
    assert [(r.method, r.url.path) for r in api.requests] == [
        ("GET", "/cailapub/api/caila/accounts/42/projects/demo/getAccessKey"),
        ("POST", "/cailapub/api/caila/accounts/42/projects/demo/createAccessKey"),
        ("POST", "/cailapub/api/caila/accounts/42/projects/demo/deleteAccessKey"),
        ("POST", "/cailapub/api/caila/accounts/42/projects/demo/deleteAccessKey"),
    ]
    assert TOKEN not in repr(got)
    assert TOKEN not in str(got)
    assert TOKEN not in repr(transport)
    assert TOKEN not in repr(service)
    assert TOKEN not in str(created)


async def test_get_accepts_quoted_uuid_and_encodes_project_name() -> None:
    api = Api()
    api.spec = f'"{TOKEN}"\n'
    service, _, client = await _make(api)
    async with client:
        token = await service.get("demo project")

    assert token.reveal() == TOKEN
    request = api.requests[0]
    assert request.url.raw_path == (
        b"/cailapub/api/caila/accounts/42/projects/demo%20project/getAccessKey"
    )


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        "not-a-uuid",
        f"prefix {TOKEN}",
        f'["{TOKEN}"]',
        '{"token": "secret-value"}',
        "secret-value",
    ],
)
async def test_get_bad_response_raises_without_raw_values(raw: str) -> None:
    api = Api()
    api.spec = raw
    service, _, client = await _make(api)
    async with client:
        with pytest.raises(ResponseDecodeError) as info:
            await service.get("demo")

    message = str(info.value)
    assert "secret-value" not in message
    assert TOKEN not in message
    assert "not-a-uuid" not in message
    assert "getAccessKey" in info.value.url


async def test_validation_before_requests() -> None:
    api = Api()
    api.spec = TOKEN
    service, _, client = await _make(api)
    async with client:
        with pytest.raises(ConfigurationError):
            await service.get("")
        with pytest.raises(ConfigurationError):
            await service.get("  ")
        with pytest.raises(ConfigurationError):
            await service.create("../escape")
        with pytest.raises(ConfigurationError):
            await service.delete("a/b")

    assert api.requests == []


async def test_token_absent_from_debug_logs(caplog: pytest.LogCaptureFixture) -> None:
    import logging

    api = Api()
    api.spec = TOKEN
    service, _, client = await _make(api)
    caplog.set_level(logging.DEBUG, logger="jaicp_api_client")
    async with client:
        await service.get("demo")
        await service.create("demo")

    assert TOKEN not in caplog.text
