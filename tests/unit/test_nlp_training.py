"""Тесты TrainingService и NlpTrainingError."""

from __future__ import annotations

from typing import Any

import httpx
import pytest

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import ConfigurationError, NlpTrainingError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.nlp.models import TrainingStatus
from jaicp_api_client.nlp.training import TrainingService


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def _status_payload(status: str = "READY", **overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "trainingStatus": status,
        "lastError": None,
        "lastChangeInIntents": 1797602260084,
        "lastChangeInEntities": 0,
        "lastModelTrainStart": 1797602261000,
        "lastModelTrainTime": 119,
        "cachedModelTrainStart": 0,
        "cachedModelTrainTime": 0,
    }
    payload.update(overrides)
    return payload


async def _base_client(handler: Any) -> tuple[HttpTransport, httpx.AsyncClient]:
    base = "https://jaicp.example"
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url=base)
    transport = HttpTransport(base_url=base, config=JaicpConfig(base_url=base), client=client)
    return transport, client


async def test_train_sends_incremental_query_and_accepts_empty_object() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={})

    transport, client = await _base_client(handler)
    service = TrainingService(transport)
    async with client:
        result = await service.train()
        result_false = await service.train(incremental=False)

    assert result is None
    assert result_false is None
    assert [(r.method, r.url.path) for r in requests] == [
        ("POST", "/nlu/train"),
        ("POST", "/nlu/train"),
    ]
    assert requests[0].url.params["incremental"] == "true"
    assert requests[1].url.params["incremental"] == "false"


async def test_status_parses_training_status() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_status_payload("TRAINING"))

    transport, client = await _base_client(handler)
    service = TrainingService(transport)
    async with client:
        status = await service.status()

    assert seen[0].method == "GET"
    assert seen[0].url.path == "/nlu/status"
    assert isinstance(status, TrainingStatus)
    assert status.training_status == "TRAINING"
    assert status.last_model_train_time == 119
    assert status.last_change_in_entities is None
    assert status.cached_model_train_start is None


async def test_wait_returns_ready_and_none_immediately_without_sleep() -> None:
    responses = [_status_payload("READY"), _status_payload("NONE")]

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=responses.pop(0))

    transport, client = await _base_client(handler)
    clock = FakeClock()
    service = TrainingService(transport, sleep=clock.sleep, monotonic=clock.monotonic)
    async with client:
        ready = await service.wait_for_training()
        none_status = await service.wait_for_training()

    assert ready.training_status == "READY"
    assert none_status.training_status == "NONE"
    assert clock.sleeps == []


async def test_wait_polls_until_ready() -> None:
    responses = [
        _status_payload("TRAINING"),
        _status_payload("TRAINING"),
        _status_payload("READY"),
    ]
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=responses.pop(0))

    transport, client = await _base_client(handler)
    clock = FakeClock()
    service = TrainingService(transport, sleep=clock.sleep, monotonic=clock.monotonic)
    async with client:
        result = await service.wait_for_training(timeout=10, poll_interval=2)

    assert result.training_status == "READY"
    assert len(seen) == 3
    assert clock.sleeps == [2, 2]


async def test_wait_failed_raises_without_last_error_in_message() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(
            200, json=_status_payload("FAILED", lastError="секретная ошибка обучения")
        )

    transport, client = await _base_client(handler)
    clock = FakeClock()
    service = TrainingService(transport, sleep=clock.sleep, monotonic=clock.monotonic)
    async with client:
        with pytest.raises(NlpTrainingError) as info:
            await service.wait_for_training()

    exc = info.value
    assert exc.timed_out is False
    assert exc.status is not None
    assert exc.status.training_status == "FAILED"
    assert exc.last_error == "секретная ошибка обучения"
    assert "секретная ошибка обучения" not in str(exc)
    assert len(calls) == 1
    assert clock.sleeps == []


async def test_wait_timeout_raises_timed_out_and_does_not_oversleep() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, json=_status_payload("TRAINING", lastError="last-secret"))

    transport, client = await _base_client(handler)
    clock = FakeClock()
    service = TrainingService(transport, sleep=clock.sleep, monotonic=clock.monotonic)
    async with client:
        with pytest.raises(NlpTrainingError) as info:
            await service.wait_for_training(timeout=3, poll_interval=2)

    exc = info.value
    assert exc.timed_out is True
    assert exc.status is not None
    assert exc.status.training_status == "TRAINING"
    assert exc.last_error == "last-secret"
    assert "last-secret" not in str(exc)
    assert clock.sleeps == [2, 1]
    assert len(calls) == 3


async def test_wait_validates_timeout_and_poll_interval_before_requests() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=_status_payload())

    transport, client = await _base_client(handler)
    service = TrainingService(transport)
    async with client:
        for kwargs in (
            {"timeout": 0},
            {"timeout": -1},
            {"poll_interval": 0},
            {"poll_interval": -0.5},
        ):
            with pytest.raises(ConfigurationError):
                await service.wait_for_training(**kwargs)

    assert requests == []
