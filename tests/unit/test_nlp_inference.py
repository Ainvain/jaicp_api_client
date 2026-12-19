"""Тесты InferenceService (NLP Direct API)."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import (
    ApiError,
    ConfigurationError,
    ModelDecodeError,
    NotFoundError,
    RateLimitError,
    ResponseDecodeError,
    ServerError,
)
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.nlp.inference import InferenceService
from jaicp_api_client.nlp.models import (
    AnalyzeRequest,
    AnalyzeResponse,
    InferenceMultipleRequest,
    InferencePhraseRequest,
    InferenceRequest,
    InferenceResponse,
    InferenceResult,
    InitialMarkup,
    PhraseMarkup,
)


def _initial_markup() -> dict[str, Any]:
    return {
        "source": "заказать пиццу",
        "correctedText": "заказать пиццу",
        "words": [{"word": "заказать"}],
    }


def _phrase_markup() -> dict[str, Any]:
    return {
        "text": "заказать пиццу",
        "entities": [],
        "phraseMarkup": [{"word": "заказать"}],
    }


def _inference_result() -> dict[str, Any]:
    return {
        "intent": {"id": 10, "path": "/order", "answer": "ok"},
        "confidence": 1.0,
        "weights": {"phrases": 1.0},
        "slots": [{"name": "dish", "value": "пицца"}],
        "debug": None,
        "content": None,
        "classificationRules": {"refs": []},
    }


def _inference_response() -> dict[str, Any]:
    return {
        "phrase": _phrase_markup(),
        "variants": [
            {
                "intent": {"id": 10, "path": "/order", "answer": "ok"},
                "confidence": 1.0,
                "weights": {"phrases": 1.0},
                "slots": [{"name": "dish", "value": "пицца"}],
                "debug": None,
            }
        ],
        "spelledWords": ["заказать", "пиццу"],
    }


def _analyze_response() -> dict[str, Any]:
    return {
        "markup": _initial_markup(),
        "entitiesLookup": _phrase_markup(),
        "inference": _inference_response(),
    }


class Api:
    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.response: Any = None

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        spec = self.response
        if callable(spec):
            result = spec(request)
            if isinstance(result, httpx.Response):
                return result
            return httpx.Response(200, json=result)
        if isinstance(spec, httpx.Response):
            spec.request = request
            return spec
        return httpx.Response(200, json=spec)


async def _make(api: Api) -> tuple[InferenceService, httpx.AsyncClient]:
    base = "https://jaicp.example"
    client = httpx.AsyncClient(transport=httpx.MockTransport(api.handler), base_url=base)
    transport = HttpTransport(base_url=base, config=JaicpConfig(base_url=base), client=client)
    return InferenceService(transport), client


def _json_body(request: httpx.Request) -> Any:
    return json.loads(request.content)


async def test_markup_entities_lookup_and_simple_inference() -> None:
    api = Api()

    def handle(request: httpx.Request) -> Any:
        path = request.url.path
        if path == "/nlu/markup":
            return _initial_markup()
        if path == "/nlu/entities":
            return _phrase_markup()
        if path == "/nlu/inference":
            return _inference_result()
        raise AssertionError(path)

    api.response = handle
    service, client = await _make(api)
    async with client:
        markup = await service.markup("заказать пиццу")
        found = await service.entities_lookup(
            "заказать пиццу",
            show_all=True,
            client_id="cli-1",
            timezone="Europe/Moscow",
            ref_time=1700000000000,
        )
        found_defaults = await service.entities_lookup("x")
        inferred = await service.simple_inference(
            "заказать пиццу", client_id="cli-2", timezone="UTC", ref_time=123
        )
        inferred_defaults = await service.simple_inference("x")

    assert isinstance(markup, InitialMarkup)
    assert markup.corrected_text == "заказать пиццу"
    assert isinstance(found, PhraseMarkup)
    assert found.text == "заказать пиццу"
    assert found_defaults.text == "заказать пиццу"
    assert isinstance(inferred, InferenceResult)
    assert inferred.intent is not None and inferred.intent.path == "/order"
    assert inferred_defaults.confidence == 1.0

    markup_request = api.requests[0]
    assert markup_request.method == "GET"
    assert markup_request.url.params["query"] == "заказать пиццу"

    lookup = api.requests[1]
    assert lookup.url.path == "/nlu/entities"
    assert lookup.url.params["query"] == "заказать пиццу"
    assert lookup.url.params["showAll"] == "true"
    assert lookup.url.params["clientId"] == "cli-1"
    assert lookup.headers["Z-timezone"] == "Europe/Moscow"
    assert lookup.headers["Z-refTime"] == "1700000000000"

    lookup_defaults = api.requests[2]
    assert lookup_defaults.url.params["showAll"] == "false"
    assert "clientId" not in lookup_defaults.url.params
    assert "Z-timezone" not in lookup_defaults.headers
    assert "Z-refTime" not in lookup_defaults.headers

    simple = api.requests[3]
    assert simple.url.path == "/nlu/inference"
    assert simple.url.params["query"] == "заказать пиццу"
    assert simple.url.params["clientId"] == "cli-2"
    assert simple.headers["Z-timezone"] == "UTC"
    assert simple.headers["Z-refTime"] == "123"

    simple_defaults = api.requests[4]
    assert "clientId" not in simple_defaults.url.params
    assert "Z-timezone" not in simple_defaults.headers
    assert "Z-refTime" not in simple_defaults.headers


async def test_inference_post_sends_client_id_in_body_not_query() -> None:
    api = Api()
    api.response = _inference_response()
    request = InferenceRequest(
        phrase=PhraseMarkup(text="заказать пиццу"),
        n_best=2,
        show_debug_info=True,
        client_id="cli-body",
    )
    service, client = await _make(api)
    async with client:
        response = await service.inference(request, timezone="Europe/Moscow", ref_time=456)
        response_defaults = await service.inference(request)

    assert isinstance(response, InferenceResponse)
    assert response.variants[0].intent is not None
    assert response.variants[0].intent.path == "/order"
    assert response.spelled_words == ["заказать", "пиццу"]
    assert response_defaults.variants[0].confidence == 1.0

    first = api.requests[0]
    assert first.method == "POST"
    assert first.url.path == "/nlu/inference"
    assert "clientId" not in first.url.params
    body = _json_body(first)
    assert body["phrase"] == {"text": "заказать пиццу"}
    assert body["clientId"] == "cli-body"
    assert body["nBest"] == 2
    assert body["showDebugInfo"] is True
    assert first.headers["Z-timezone"] == "Europe/Moscow"
    assert first.headers["Z-refTime"] == "456"
    second = api.requests[1]
    assert "Z-timezone" not in second.headers
    assert "Z-refTime" not in second.headers
    assert "clientId" not in second.url.params


async def test_inference_multiple_has_no_client_id_query_or_field() -> None:
    api = Api()
    api.response = [_inference_response(), _inference_response()]
    request = InferenceMultipleRequest(
        phrases=[InferencePhraseRequest(phrase=PhraseMarkup(text="привет"))],
        n_best=2,
    )
    assert "client_id" not in InferenceMultipleRequest.model_fields
    service, client = await _make(api)
    async with client:
        responses = await service.inference_multiple(request, timezone="UTC", ref_time=789)

    assert len(responses) == 2
    assert all(isinstance(item, InferenceResponse) for item in responses)
    sent = api.requests[0]
    assert sent.method == "POST"
    assert sent.url.path == "/nlu/inference-multiple"
    assert "clientId" not in sent.url.params
    assert _json_body(sent) == {
        "phrases": [{"phrase": {"text": "привет"}}],
        "nBest": 2,
    }
    assert sent.headers["Z-timezone"] == "UTC"
    assert sent.headers["Z-refTime"] == "789"


async def test_analyze_sends_client_id_inside_data() -> None:
    api = Api()
    api.response = _analyze_response()
    request = AnalyzeRequest(
        data=InferenceRequest(phrase=PhraseMarkup(text="заказать пиццу"), client_id="cli-data"),
        show_all=True,
        timeout=500,
    )
    service, client = await _make(api)
    async with client:
        result = await service.analyze(request, timezone="Europe/Moscow", ref_time=101)

    assert isinstance(result, AnalyzeResponse)
    assert result.markup.corrected_text == "заказать пиццу"
    assert result.inference.variants[0].intent is not None
    sent = api.requests[0]
    assert sent.method == "POST"
    assert sent.url.path == "/nlu/analyze"
    assert "clientId" not in sent.url.params
    body = _json_body(sent)
    assert body["data"]["phrase"] == {"text": "заказать пиццу"}
    assert body["data"]["clientId"] == "cli-data"
    assert body["showAll"] is True
    assert body["timeout"] == 500
    assert sent.headers["Z-timezone"] == "Europe/Moscow"
    assert sent.headers["Z-refTime"] == "101"


async def test_conform_inflect_and_detect_language() -> None:
    api = Api()

    def handle(request: httpx.Request) -> Any:
        path = request.url.path
        if path == "/nlu/conform":
            return httpx.Response(
                200, content="рублей".encode(), headers={"content-type": "text/plain"}
            )
        if path == "/nlu/inflect":
            return httpx.Response(
                200, content="рублями".encode(), headers={"content-type": "text/plain"}
            )
        if path == "/nlu/detectlanguage":
            return ["ru", "en"]
        raise AssertionError(path)

    api.response = handle
    service, client = await _make(api)
    async with client:
        conformed = await service.conform("рубль", 5)
        inflected = await service.inflect("рубль", ["gent", "plur"], dictionary="opencorpora")
        inflected_defaults = await service.inflect("рубль", ["gent"])
        languages = await service.detect_language(["привет", "hello"])

    assert conformed == "рублей"
    assert inflected == "рублями"
    assert inflected_defaults == "рублями"
    assert languages == ["ru", "en"]

    conform = api.requests[0]
    assert conform.method == "GET"
    assert conform.url.path == "/nlu/conform"
    assert conform.url.params["text"] == "рубль"
    assert conform.url.params["number"] == "5"

    inflect = api.requests[1]
    assert inflect.url.path == "/nlu/inflect"
    assert inflect.url.params["text"] == "рубль"
    assert inflect.url.params.get_list("tags") == ["gent", "plur"]
    assert inflect.url.params["dict"] == "opencorpora"

    inflect_defaults = api.requests[2]
    assert inflect_defaults.url.params.get_list("tags") == ["gent"]
    assert "dict" not in inflect_defaults.url.params

    detect = api.requests[3]
    assert detect.method == "POST"
    assert detect.url.path == "/nlu/detectlanguage"
    assert _json_body(detect) == {"documents": ["привет", "hello"]}


async def test_detect_language_rejects_bad_response() -> None:
    api = Api()
    api.response = {"not": "a list"}
    service, client = await _make(api)
    async with client:
        with pytest.raises(ModelDecodeError):
            await service.detect_language(["привет"])


async def test_validation_before_requests() -> None:
    api = Api()
    service, client = await _make(api)
    async with client:
        with pytest.raises(ConfigurationError):
            await service.markup("   ")
        with pytest.raises(ConfigurationError):
            await service.entities_lookup("")
        with pytest.raises(ConfigurationError):
            await service.simple_inference(" ")
        with pytest.raises(ConfigurationError):
            await service.inflect("", ["gent"])
        with pytest.raises(ConfigurationError):
            await service.inflect("рубль", [])
        with pytest.raises(ConfigurationError):
            await service.inflect("рубль", "gent")  # type: ignore[arg-type]
        with pytest.raises(ConfigurationError):
            await service.inflect("рубль", [""])
        with pytest.raises(ConfigurationError):
            await service.conform("", 1)
        with pytest.raises(ConfigurationError):
            await service.conform("рубль", -1)
        with pytest.raises(ConfigurationError):
            await service.conform("рубль", True)
        with pytest.raises(ConfigurationError):
            await service.detect_language([])
        with pytest.raises(ConfigurationError):
            await service.detect_language([""])
        with pytest.raises(ConfigurationError):
            await service.entities_lookup("x", timezone=123)  # type: ignore[arg-type]
        with pytest.raises(ConfigurationError):
            await service.entities_lookup("x", ref_time="123")  # type: ignore[arg-type]
        with pytest.raises(ConfigurationError):
            await service.simple_inference("x", ref_time=True)  # type: ignore[arg-type]
        with pytest.raises(ConfigurationError):
            await service.inference(
                InferenceRequest(phrase=PhraseMarkup(text="x")),
                timezone=1,  # type: ignore[arg-type]
            )

    assert api.requests == []


async def test_error_statuses_and_bad_json_are_mapped() -> None:
    api = Api()
    service, client = await _make(api)
    async with client:
        api.response = lambda request: httpx.Response(
            400, json={"errors": [{"errorCode": "caila.nlu.bad", "message": "bad"}]}
        )
        with pytest.raises(ApiError) as info:
            await service.markup("x")
        assert "caila.nlu.bad" not in str(info.value)

        api.response = lambda request: httpx.Response(404, json={})
        with pytest.raises(NotFoundError):
            await service.simple_inference("x")

        api.response = lambda request: httpx.Response(
            429, content=b"slow", headers={"Retry-After": "1"}
        )
        with pytest.raises(RateLimitError):
            await service.entities_lookup("x")

        api.response = lambda request: httpx.Response(500, content=b"boom")
        with pytest.raises(ServerError):
            await service.conform("x", 1)

        api.response = lambda request: httpx.Response(200, content=b"not-json")
        with pytest.raises(ResponseDecodeError):
            await service.detect_language(["x"])
