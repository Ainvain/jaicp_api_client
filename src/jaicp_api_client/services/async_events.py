"""Сервис Async API: получение результатов асинхронных операций."""

from __future__ import annotations

import json
from typing import Any

from jaicp_api_client.errors import ConfigurationError, ModelDecodeError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.base import parse_list_into
from jaicp_api_client.models.deploy import AsyncEvent


def _validate_int(value: int | None, field: str) -> None:
    if value is None:
        return
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ConfigurationError(f"{field}: ожидается неотрицательное целое число")


def _decode_response(data: Any) -> list[Any]:
    if not isinstance(data, dict) or "response" not in data:
        raise ModelDecodeError(
            "Ответ не соответствует модели AsyncResponses: нет поля response",
            model="AsyncResponses",
        )
    response = data["response"]
    if isinstance(response, str):
        try:
            response = json.loads(response)
        except ValueError:
            raise ModelDecodeError(
                "Ответ не соответствует модели AsyncResponses: response не JSON",
                model="AsyncResponses",
            ) from None
    if not isinstance(response, list):
        raise ModelDecodeError(
            "Ответ не соответствует модели AsyncResponses: response не массив",
            model="AsyncResponses",
        )
    return response


class AsyncEventService:
    """Доступ к `GET /api/v1/async/events` публичного контура.

    `timeout` — секунды long polling. Для запроса с заданным `timeout`
    read-таймаут HTTP поднимается до `max(read_timeout конфигурации,
    timeout + 5.0)`; остальные фазы таймаута берутся из конфигурации.
    """

    def __init__(self, transport: HttpTransport) -> None:
        """Создать сервис поверх транспорта публичного контура.

        Args:
            transport: транспорт контура `public`.
        """
        self._transport = transport

    async def get_events(
        self,
        *,
        request_id: str | None = None,
        timeout: int | None = None,
        start_time: int | None = None,
    ) -> list[AsyncEvent]:
        """Запросить результаты асинхронных операций.

        Args:
            request_id: Идентификатор запроса; `None` — без фильтра.
            timeout: Секунды long polling, неотрицательное целое.
            start_time: Начальное время epoch-мс, неотрицательное целое.

        Returns:
            Список асинхронных событий.

        Raises:
            ConfigurationError: неверный тип или значение параметра.
            ModelDecodeError: ответ не соответствует формату Async API.
            ApiError: ошибка платформы.
        """
        params: dict[str, str | int] = {}
        if request_id is not None:
            if not isinstance(request_id, str) or not request_id.strip():
                raise ConfigurationError("request_id: значение не может быть пустым")
            params["requestId"] = request_id
        _validate_int(timeout, "timeout")
        _validate_int(start_time, "start_time")
        if timeout is not None:
            params["timeout"] = timeout
        if start_time is not None:
            params["startTime"] = start_time
        request_timeout = (
            self._transport.timeout_with_read(timeout + 5.0) if timeout is not None else None
        )
        data = await self._transport.request_json(
            "GET",
            "/api/v1/async/events",
            params=params or None,
            timeout=request_timeout,
        )
        return parse_list_into(AsyncEvent, _decode_response(data))
