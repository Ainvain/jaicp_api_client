"""Тесты SpellerService: TSV словаря исправления опечаток."""

from __future__ import annotations

import httpx
import pytest

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import ResponseDecodeError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.nlp.models import SpellerEntry
from jaicp_api_client.nlp.speller import SpellerService


class Api:
    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.text: str = ""

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(
            200,
            content=self.text.encode("utf-8"),
            headers={"content-type": "text/plain"},
        )


async def _make(api: Api) -> tuple[SpellerService, httpx.AsyncClient]:
    base = "https://jaicp.example"
    client = httpx.AsyncClient(transport=httpx.MockTransport(api.handler), base_url=base)
    transport = HttpTransport(base_url=base, config=JaicpConfig(base_url=base), client=client)
    return SpellerService(transport), client


async def test_get_parses_tsv_trailing_newline_and_empty() -> None:
    api = Api()
    api.text = "пицца\t10\nсуп\t-2\n"
    service, client = await _make(api)
    async with client:
        entries = await service.get()
        api.text = ""
        empty = await service.get()

    assert entries == [
        SpellerEntry(word="пицца", frequency=10),
        SpellerEntry(word="суп", frequency=-2),
    ]
    assert api.requests[0].method == "GET"
    assert api.requests[0].url.path == "/speller"
    assert empty == []


@pytest.mark.parametrize(
    "raw",
    ["badline\n", "\t10\n", "   \t10\n", "пицца\tten\n", "пицца\t1.5\n"],
)
async def test_get_rejects_malformed_tsv_without_raw_values(raw: str) -> None:
    api = Api()
    api.text = raw
    service, client = await _make(api)
    async with client:
        with pytest.raises(ResponseDecodeError) as info:
            await service.get()

    message = str(info.value)
    for secret in ("badline", "пицца", "ten", "1.5"):
        assert secret not in message
        assert secret not in info.value.url
    assert info.value.url == "/speller"


async def test_upload_entries_serializes_tsv_multipart_and_parses_response() -> None:
    api = Api()
    api.text = "пицца\t11\n"
    service, client = await _make(api)
    async with client:
        result = await service.upload(
            [
                SpellerEntry(word="пицца", frequency=10),
                SpellerEntry(word="суп", frequency=-2),
            ]
        )

    assert result == [SpellerEntry(word="пицца", frequency=11)]
    request = api.requests[0]
    assert request.method == "POST"
    assert request.url.path == "/speller"
    assert "multipart/form-data" in request.headers["content-type"]
    assert request.headers["accept"] == "text/plain"
    assert b'filename="speller.tsv"' in request.content
    assert b"text/tab-separated-values" in request.content
    assert "пицца\t10\nсуп\t-2\n".encode() in request.content


async def test_upload_ready_string_is_sent_as_is() -> None:
    api = Api()
    api.text = ""
    service, client = await _make(api)
    raw = "слово\t5\n"
    async with client:
        result = await service.upload(raw)
        entries = await service.upload([])

    assert result == []
    assert entries == []
    request = api.requests[0]
    assert raw.encode() in request.content
    assert b'filename="speller.tsv"' in request.content
    assert b"text/tab-separated-values" in request.content


async def test_upload_bad_response_raises_without_values() -> None:
    api = Api()
    api.text = "секрет-слово\tне-число\n"
    service, client = await _make(api)
    async with client:
        with pytest.raises(ResponseDecodeError) as info:
            await service.upload("секрет-слово\t5\n")

    assert "секрет-слово" not in str(info.value)
    assert "не-число" not in str(info.value)
    assert info.value.url == "/speller"
