"""Сервис разбора фраз NLP Direct API."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from jaicp_api_client.errors import ConfigurationError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.base import parse_into, parse_list_into, parse_string_list
from jaicp_api_client.nlp.models import (
    AnalyzeRequest,
    AnalyzeResponse,
    InferenceMultipleRequest,
    InferenceRequest,
    InferenceResponse,
    InferenceResult,
    InitialMarkup,
    PhraseMarkup,
)
from jaicp_api_client.validation import validate_string_list


def _require_non_empty(value: str, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigurationError(f"{field}: значение не может быть пустым")
    return value


def _request_headers(timezone: str | None, ref_time: int | None) -> dict[str, str] | None:
    if timezone is not None and not isinstance(timezone, str):
        raise ConfigurationError("timezone: ожидается строка")
    if ref_time is not None and (isinstance(ref_time, bool) or not isinstance(ref_time, int)):
        raise ConfigurationError("ref_time: ожидается целое число")
    headers: dict[str, str] = {}
    if timezone is not None:
        headers["Z-timezone"] = timezone
    if ref_time is not None:
        headers["Z-refTime"] = str(ref_time)
    return headers or None


_TEXT_HEADERS = {"Accept": "text/plain"}


class InferenceService:
    """Операции разбора фраз, сущностей, морфологии и определения языка."""

    def __init__(self, transport: HttpTransport) -> None:
        """Создать сервис поверх транспорта NLP Direct API.

        Args:
            transport: Транспорт с базовым URL, содержащим токен.
        """
        self._transport = transport

    async def markup(self, text: str) -> InitialMarkup:
        """Выполнить начальную разметку текста.

        Args:
            text: Исходный текст.

        Returns:
            Начальная разметка.
        """
        _require_non_empty(text, "text")
        data = await self._transport.request_json("GET", "/nlu/markup", params={"query": text})
        return parse_into(InitialMarkup, data)

    async def entities_lookup(
        self,
        text: str,
        *,
        show_all: bool = False,
        client_id: str | None = None,
        timezone: str | None = None,
        ref_time: int | None = None,
    ) -> PhraseMarkup:
        """Найти именованные сущности в тексте.

        Args:
            text: Исходный текст.
            show_all: Не применять разрешение конфликтов сущностей.
            client_id: Идентификатор клиента (query-параметр).
            timezone: Часовой пояс для зависимых от времени сущностей.
            ref_time: Текущее время epoch-мс для зависимых от времени сущностей.

        Returns:
            Разметка фразы с найденными сущностями.
        """
        _require_non_empty(text, "query")
        headers = _request_headers(timezone, ref_time)
        params: dict[str, str] = {
            "query": text,
            "showAll": "true" if show_all else "false",
        }
        if client_id is not None:
            params["clientId"] = client_id
        data = await self._transport.request_json(
            "GET", "/nlu/entities", params=params, headers=headers
        )
        return parse_into(PhraseMarkup, data)

    async def simple_inference(
        self,
        query: str,
        *,
        timezone: str | None = None,
        ref_time: int | None = None,
        client_id: str | None = None,
    ) -> InferenceResult:
        """Выполнить простой разбор фразы (GET).

        Args:
            query: Текст фразы.
            timezone: Часовой пояс.
            ref_time: Текущее время epoch-мс.
            client_id: Идентификатор клиента (query-параметр).

        Returns:
            Результат разбора.
        """
        _require_non_empty(query, "query")
        headers = _request_headers(timezone, ref_time)
        params: dict[str, str] = {"query": query}
        if client_id is not None:
            params["clientId"] = client_id
        data = await self._transport.request_json(
            "GET", "/nlu/inference", params=params, headers=headers
        )
        return parse_into(InferenceResult, data)

    async def inference(
        self,
        request: InferenceRequest,
        *,
        timezone: str | None = None,
        ref_time: int | None = None,
    ) -> InferenceResponse:
        """Выполнить полный разбор фразы (POST).

        `clientId` передаётся в JSON-теле (`InferenceRequest.client_id`);
        query-параметра `clientId` у метода нет.

        Args:
            request: Запрос с фразой и известными слотами.
            timezone: Часовой пояс.
            ref_time: Текущее время epoch-мс.

        Returns:
            Результат разбора с вариантами.
        """
        headers = _request_headers(timezone, ref_time)
        data = await self._transport.request_json(
            "POST",
            "/nlu/inference",
            json=request.model_dump(by_alias=True, exclude_unset=True),
            headers=headers,
        )
        return parse_into(InferenceResponse, data)

    async def inference_multiple(
        self,
        request: InferenceMultipleRequest,
        *,
        timezone: str | None = None,
        ref_time: int | None = None,
    ) -> list[InferenceResponse]:
        """Выполнить пакетный разбор фраз.

        Args:
            request: Запрос со списком фраз.
            timezone: Часовой пояс.
            ref_time: Текущее время epoch-мс.

        Returns:
            Результаты разбора для каждой фразы.
        """
        headers = _request_headers(timezone, ref_time)
        data = await self._transport.request_json(
            "POST",
            "/nlu/inference-multiple",
            json=request.model_dump(by_alias=True, exclude_unset=True),
            headers=headers,
        )
        return parse_list_into(InferenceResponse, data)

    async def analyze(
        self,
        request: AnalyzeRequest,
        *,
        timezone: str | None = None,
        ref_time: int | None = None,
    ) -> AnalyzeResponse:
        """Выполнить разметку, поиск сущностей и разбор за один запрос.

        `clientId` передаётся внутри JSON-поля `data` (`request.data.client_id`).

        Args:
            request: Запрос анализа.
            timezone: Часовой пояс.
            ref_time: Текущее время epoch-мс.

        Returns:
            Разметка, сущности и результат разбора.
        """
        headers = _request_headers(timezone, ref_time)
        data = await self._transport.request_json(
            "POST",
            "/nlu/analyze",
            json=request.model_dump(by_alias=True, exclude_unset=True),
            headers=headers,
        )
        return parse_into(AnalyzeResponse, data)

    async def conform(self, text: str, number: int) -> str:
        """Согласовать текст с числом.

        Args:
            text: Текст для согласования.
            number: Неотрицательное число.

        Returns:
            Согласованный текст.
        """
        _require_non_empty(text, "text")
        if isinstance(number, bool) or not isinstance(number, int):
            raise ConfigurationError("number: ожидается целое число")
        if number < 0:
            raise ConfigurationError("number: значение не может быть отрицательным")
        response = await self._transport.request(
            "GET",
            "/nlu/conform",
            params={"text": text, "number": number},
            headers=_TEXT_HEADERS,
        )
        return response.text

    async def inflect(
        self,
        text: str,
        tags: Sequence[str],
        *,
        dictionary: str | None = None,
    ) -> str:
        """Просклонять текст по граммемам.

        Args:
            text: Текст для склонения.
            tags: Непустой список граммем (повторяющиеся query-параметры `tags`).
            dictionary: Версия словаря pymorphy (query-параметр `dict`).

        Returns:
            Просклонённый текст.
        """
        _require_non_empty(text, "text")
        checked_tags = validate_string_list(tags, "tags")
        if dictionary is not None and not isinstance(dictionary, str):
            raise ConfigurationError("dictionary: ожидается строка")
        params: dict[str, Any] = {"text": text, "tags": checked_tags}
        if dictionary is not None:
            params["dict"] = dictionary
        response = await self._transport.request(
            "GET",
            "/nlu/inflect",
            params=params,
            headers=_TEXT_HEADERS,
        )
        return response.text

    async def detect_language(self, documents: Sequence[str]) -> list[str]:
        """Определить язык каждого текста.

        Args:
            documents: Непустой список текстов.

        Returns:
            Коды языков в порядке документов.
        """
        checked = validate_string_list(documents, "documents")
        data = await self._transport.request_json(
            "POST", "/nlu/detectlanguage", json={"documents": checked}
        )
        return parse_string_list(data)
