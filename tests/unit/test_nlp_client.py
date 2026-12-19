"""Тесты фасада NlpDirectClient и экспортов пакета `nlp`."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from urllib.parse import quote

import httpx
import pytest

from jaicp_api_client import nlp
from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import ConfigurationError, NotFoundError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.nlp import (
    NlpDirectClient,
    NlpProjectService,
    NlpTrainingError,
    SpellerService,
)
from jaicp_api_client.nlp.entities import EntitiesService
from jaicp_api_client.nlp.inference import InferenceService
from jaicp_api_client.nlp.intents import IntentsService
from jaicp_api_client.nlp.training import TrainingService
from jaicp_api_client.secrets import Secret

BASE = "https://jaicp.example"
TOKEN = "tok/en-123"


def _config() -> JaicpConfig:
    return JaicpConfig(base_url=BASE)


@contextmanager
def _capture_logs(level: int = logging.DEBUG) -> Iterator[list[str]]:
    records: list[str] = []

    class Handler(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record.getMessage())

    logger = logging.getLogger("jaicp_api_client")
    handler = Handler()
    old_level = logger.level
    logger.addHandler(handler)
    logger.setLevel(level)
    try:
        yield records
    finally:
        logger.removeHandler(handler)
        logger.setLevel(old_level)


async def test_init_builds_base_url_auth_and_services() -> None:
    client = NlpDirectClient(config=_config(), token=Secret(TOKEN))
    try:
        transport = client._transport  # type: ignore[attr-defined]
        assert transport._base_url.endswith("/cailapub/api/caila/p/tok%2Fen-123")  # type: ignore[attr-defined]
        assert transport._auth is None  # type: ignore[attr-defined]
        assert quote(TOKEN, safe="") in transport._sensitive_url_values  # type: ignore[attr-defined]
        assert isinstance(client.intents, IntentsService)
        assert isinstance(client.entities, EntitiesService)
        assert isinstance(client.training, TrainingService)
        assert isinstance(client.inference, InferenceService)
        assert isinstance(client.speller, SpellerService)
        assert isinstance(client.project, NlpProjectService)
        text = f"{client!r} {client!s}"
        assert TOKEN not in text
        assert "tok%2Fen-123" not in text
    finally:
        await client.aclose()


def test_init_validates_config_and_token() -> None:
    with pytest.raises(ConfigurationError):
        NlpDirectClient(config="bad", token="ok")  # type: ignore[arg-type]
    with pytest.raises(ConfigurationError):
        NlpDirectClient(config=_config(), token="")
    with pytest.raises(ConfigurationError):
        NlpDirectClient(config=_config(), token=Secret(""))
    with pytest.raises(ConfigurationError):
        NlpDirectClient(config=_config(), token=123)  # type: ignore[arg-type]


async def test_token_absent_from_debug_logs() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=[])

    client = NlpDirectClient(config=_config(), token=TOKEN)
    own = client._transport  # type: ignore[attr-defined]
    await own._client.aclose()  # type: ignore[attr-defined]
    own._client = httpx.AsyncClient(  # type: ignore[attr-defined]
        transport=httpx.MockTransport(handler),
        base_url=own._base_url,  # type: ignore[attr-defined]
    )
    try:
        with _capture_logs() as records:
            await client.intents.list()
    finally:
        await client.aclose()

    assert seen[0].url.raw_path.startswith(b"/cailapub/api/caila/p/tok%2Fen-123/intents")
    assert records
    assert all(TOKEN not in record and "tok%2Fen-123" not in record for record in records)


async def test_from_transport_validates_token_masks_errors_and_does_not_close() -> None:
    encoded = quote(TOKEN, safe="")
    base = f"{BASE}/cailapub/api/caila/p/{encoded}"
    external_client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(404, json={})),
        base_url=base,
    )
    transport = HttpTransport(
        base_url=base,
        config=_config(),
        auth=None,
        client=external_client,
        sensitive_url_values=(),
    )

    with pytest.raises(ConfigurationError):
        NlpDirectClient.from_transport(transport, token="")

    client = NlpDirectClient.from_transport(transport, token=TOKEN)
    with pytest.raises(NotFoundError) as info:
        await client.intents.list()

    assert TOKEN not in info.value.url
    assert encoded not in info.value.url
    assert "***" in info.value.url
    await client.aclose()
    assert external_client.is_closed is False
    await external_client.aclose()


async def test_context_manager_closes_owned_transport_only() -> None:
    async with NlpDirectClient(config=_config(), token="ok") as client:
        owned = client._transport  # type: ignore[attr-defined]
        assert isinstance(client, NlpDirectClient)

    assert owned._client.is_closed is True  # type: ignore[attr-defined]


def test_nlp_package_exports() -> None:
    expected = {
        "NlpDirectClient",
        "IntentsService",
        "EntitiesService",
        "TrainingService",
        "InferenceService",
        "SpellerService",
        "NlpProjectService",
        "NlpTrainingError",
        "Intent",
        "IntentCreate",
        "IntentUpdate",
        "IntentSummary",
        "IntentSearchCriteria",
        "EntityRecordInput",
        "EntityRecord",
        "NamedEntity",
        "TrainingStatus",
        "InferenceRequest",
        "InferenceResponse",
        "AnalyzeRequest",
        "AnalyzeResponse",
        "SpellerEntry",
        "NluProjectData",
        "TRAINING_STATUSES",
        "NAMED_ENTITY_TYPES",
        "NAMED_ENTITY_RECORD_TYPES",
        "INTENT_IMPORT_STRATEGIES",
    }
    assert expected <= set(nlp.__all__)
    for name in expected:
        assert getattr(nlp, name) is not None
    assert nlp.NlpTrainingError is NlpTrainingError
