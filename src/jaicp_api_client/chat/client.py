"""Клиент Chat API JAICP."""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import (
    ApiError,
    ChatChannelNotFoundError,
    ChatError,
    ChatPlatformError,
    ChatStateNotFoundError,
    ChatValidationError,
    ConfigurationError,
    ResponseDecodeError,
)
from jaicp_api_client.http.auth import BearerAuth
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.base import parse_into
from jaicp_api_client.models.chat import (
    ChatClientInfo,
    ChatEventsPage,
    ChatHistoryPage,
    ChatQuestion,
    ChatResponse,
    ChatState,
    parse_chat_state,
)
from jaicp_api_client.secrets import Secret
from jaicp_api_client.validation import reveal_secret_value, validate_path_segment

_UNIFIED_PREFIX = "/api/v1/messaging/chatapi"
_CHAT_TOKEN_HEADER = "CHAT-API-TOKEN"
_TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}$")
_ERROR_CODE_RE = re.compile(r'"error"\s*:\s*"((?:[^"\\]|\\.)*)"')


def _validate_token(token: Secret | str) -> tuple[str, Secret]:
    """Проверить токен канала Chat API и вернуть raw/Secret."""
    if not isinstance(token, Secret | str):
        raise ConfigurationError("token: ожидается Secret или строка")
    raw = reveal_secret_value(token, "token")
    if not isinstance(raw, str):
        raise ConfigurationError("token: ожидается Secret или строка")
    if raw in (".", "..") or any(
        char.isspace() or unicodedata.category(char) == "Cc" or char in "/\\?#%" for char in raw
    ):
        raise ConfigurationError("token: недопустимый токен канала Chat API")
    return raw, Secret(raw)


def _validate_client_id(value: object) -> str:
    """Проверить идентификатор клиента во всех методах Chat API."""
    if (
        not isinstance(value, str)
        or not value
        or value != value.strip()
        or not value.strip()
        or any(unicodedata.category(char) == "Cc" for char in value)
    ):
        raise ConfigurationError("client_id: недопустимый идентификатор клиента")
    return value


def _validate_optional_cid(value: object) -> str | None:
    """Проверить необязательный `cid`."""
    if value is None:
        return None
    return _validate_client_id(value)


def _format_chat_timestamp(value: object, field: str) -> str:
    """Привести datetime/строку к `YYYY-MM-DDTHH:MM:SS.mmm` UTC."""
    error = ConfigurationError(f"{field}: ожидается datetime или строка YYYY-MM-DDTHH:MM:SS.mmm")
    if isinstance(value, datetime):
        try:
            parsed = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
            return (
                f"{parsed.year:04d}-{parsed.month:02d}-{parsed.day:02d}T"
                f"{parsed.hour:02d}:{parsed.minute:02d}:{parsed.second:02d}."
                f"{parsed.microsecond // 1000:03d}"
            )
        except (OverflowError, OSError, ValueError):
            raise error from None
    if isinstance(value, str):
        if not _TIMESTAMP_RE.match(value):
            raise error
        try:
            datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%f")
        except ValueError:
            raise error from None
        return value
    raise error


def _format_ts(value: object) -> str | None:
    """Проверить и сериализовать `ts` для событий."""
    if value is None:
        return None
    if isinstance(value, bool):
        raise ConfigurationError("ts: ожидается неотрицательное целое, datetime или строка")
    if isinstance(value, int):
        if value < 0:
            raise ConfigurationError("ts: ожидается неотрицательное целое, datetime или строка")
        return str(value)
    if isinstance(value, datetime | str):
        return _format_chat_timestamp(value, "ts")
    raise ConfigurationError("ts: ожидается неотрицательное целое, datetime или строка")


def _validate_optional_date_ms(value: object, field: str) -> int | None:
    """Проверить необязательный epoch-мс: неотрицательный int, не bool."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ConfigurationError(f"{field}: ожидается неотрицательное целое")
    return value


def _validate_positive_int_arg(value: object, field: str) -> int:
    """Проверить положительный int, не bool."""
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ConfigurationError(f"{field}: ожидается положительное целое")
    return value


def _validate_non_negative_int_arg(value: object, field: str) -> int:
    """Проверить неотрицательный int, не bool."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ConfigurationError(f"{field}: ожидается неотрицательное целое")
    return value


def _validate_json_object(value: object, field: str) -> dict[str, Any]:
    """Проверить JSON-объект: Mapping, строковые ключи, сериализуемость."""
    if isinstance(value, str | bytes) or not isinstance(value, Mapping):
        raise ConfigurationError(f"{field}: ожидается JSON-объект")
    result = dict(value)
    if any(not isinstance(key, str) for key in result):
        raise ConfigurationError(f"{field}: ключи JSON-объекта должны быть строками")
    try:
        json.dumps(result, allow_nan=False)
    except (TypeError, ValueError, OverflowError, RecursionError):
        raise ConfigurationError(f"{field}: значение должно быть JSON-сериализуемым") from None
    return result


def _chat_error_from_code(code: str, exc: ApiError, error_message: str | None) -> ChatError:
    """Построить типизированную ошибку Chat API по коду `chatadapter.*`."""
    if code == "chatadapter.validation.token_not_found":
        return ChatChannelNotFoundError(
            "Токен канала Chat API не найден или недействителен",
            status_code=exc.status_code,
            error_code=code,
            error_message=error_message,
        )
    if code == "chatadapter.validation.chat_state_not_found":
        return ChatStateNotFoundError(
            "Состояние чат-приложения не найдено",
            status_code=exc.status_code,
            error_code=code,
            error_message=error_message,
        )
    if code.startswith("chatadapter.validation."):
        return ChatValidationError(
            "Запрос Chat API отклонён валидацией",
            status_code=exc.status_code,
            error_code=code,
            error_message=error_message,
        )
    return ChatPlatformError(
        "Ошибка Chat API на стороне платформы",
        status_code=exc.status_code,
        error_code=code,
        error_message=error_message,
    )


def _translate_chat_error(exc: ApiError) -> ChatError | None:
    """Перевести ошибку `chatadapter.*` из тела `ApiError` в `ChatError`."""
    if not exc.body:
        return None
    error_message: str | None = None
    try:
        data = json.loads(exc.body)
    except (TypeError, ValueError):
        # ApiError.body ограничен MAX_BODY_LENGTH: при длинном сообщении JSON
        # обрезан, но поле error обычно остаётся в начале тела.
        match = _ERROR_CODE_RE.search(exc.body)
        if match is None:
            return None
        try:
            code = json.loads(f'"{match.group(1)}"')
        except ValueError:
            return None
    else:
        if not isinstance(data, dict):
            return None
        code = data.get("error")
        raw_message = data.get("message")
        error_message = raw_message if isinstance(raw_message, str) else None
    if not isinstance(code, str) or not code.startswith("chatadapter."):
        return None
    return _chat_error_from_code(code, exc, error_message)


def _build_send_payload(
    client_id: str,
    *,
    query: str | None,
    event: str | None,
    data: Mapping[str, Any] | None,
    client_info: ChatClientInfo | None,
    timestamp: datetime | str | None,
    cid: str | None,
) -> dict[str, Any]:
    """Проверить и собрать JSON-тело запроса клиента."""
    _validate_client_id(client_id)
    if query is not None and event is not None:
        raise ConfigurationError("send: нужно передать только query или только event")
    if query is None and event is None:
        raise ConfigurationError("send: нужно передать query или event")
    text = query if query is not None else event
    if not isinstance(text, str) or not text.strip():
        raise ConfigurationError("query/event: ожидается непустая строка")
    payload: dict[str, Any] = {"clientId": client_id}
    if query is not None:
        payload["query"] = query
    else:
        payload["event"] = event
    if data is not None:
        payload["data"] = _validate_json_object(data, "data")
    if client_info is not None:
        if not isinstance(client_info, ChatClientInfo):
            raise ConfigurationError("client_info: ожидается ChatClientInfo")
        payload["clientInfo"] = client_info.model_dump(by_alias=True, exclude_none=True)
    if timestamp is not None:
        payload["timestamp"] = _format_chat_timestamp(timestamp, "timestamp")
    if cid is not None:
        payload["cid"] = _validate_optional_cid(cid)
    return payload


class ChatClient:
    """Клиент Chat API: отправка запросов, события, история и состояние.

    Поддерживает два режима:
    - `auth=None`: токен канала в пути `/chatapi/{token}` на `chat_base_url`;
    - `auth=BearerAuth(...)`: единый токен `MESSAGING_API` на `base_url`,
      путь `/api/v1/messaging/chatapi`, токен канала в заголовке
      `CHAT-API-TOKEN`.
    Текст запросов, токены и состояние не выводятся в `repr`/`str`.
    """

    def __init__(
        self,
        *,
        config: JaicpConfig,
        token: Secret | str,
        auth: BearerAuth | None = None,
    ) -> None:
        """Создать клиент Chat API и собственный транспорт.

        Args:
            config: конфигурация ядра; channel-режиму нужен `chat_base_url`.
            token: токен канала Chat API (`Secret` или строка).
            auth: `None` для channel-режима или `BearerAuth` для unified-режима.

        Raises:
            ConfigurationError: неверные `config`, `token` или `auth`,
                либо не задан `chat_base_url` в channel-режиме.
        """
        if not isinstance(config, JaicpConfig):
            raise ConfigurationError("ChatClient требует JaicpConfig")
        if auth is not None and not isinstance(auth, BearerAuth):
            raise ConfigurationError("auth: ожидается BearerAuth или None")
        raw, secret = _validate_token(token)
        if auth is not None and not raw.isascii():
            raise ConfigurationError("token: токен канала для unified-режима должен быть ASCII")
        encoded = quote(raw, safe=":")
        self._token = secret
        self._raw_token = raw
        self._sensitive_values = tuple(dict.fromkeys((raw, encoded)))
        self._unified = auth is not None
        if auth is None:
            self._transport = HttpTransport.from_config(
                config,
                contour="chat",
                auth=None,
                sensitive_url_values=self._sensitive_values,
            )
            self._prefix = f"/chatapi/{encoded}"
        else:
            self._transport = HttpTransport.from_config(
                config,
                contour="public",
                auth=auth,
            )
            self._prefix = _UNIFIED_PREFIX
        self._owns_transport = True

    @classmethod
    def from_transport(
        cls,
        transport: HttpTransport,
        *,
        token: Secret | str,
        unified: bool = False,
    ) -> ChatClient:
        """Создать клиент поверх готового транспорта.

        Внешний транспорт клиент не закрывает. В channel-режиме токен
        добавляется в чувствительные значения транспорта. В unified-режиме
        внешний транспорт должен уже иметь Bearer-авторизацию; клиент
        добавляет заголовок `CHAT-API-TOKEN`.

        Args:
            transport: настроенный транспорт Chat API.
            token: токен канала Chat API (`Secret` или строка).
            unified: `True` для unified-режима (`/api/v1/messaging/chatapi`).

        Returns:
            Клиент с методами Chat API.

        Raises:
            ConfigurationError: неверный транспорт, токен или `unified`.
        """
        if not isinstance(transport, HttpTransport):
            raise ConfigurationError("from_transport: ожидается HttpTransport")
        if not isinstance(unified, bool):
            raise ConfigurationError("unified: ожидается логическое значение")
        raw, secret = _validate_token(token)
        if unified and not raw.isascii():
            raise ConfigurationError("token: токен канала для unified-режима должен быть ASCII")
        encoded = quote(raw, safe=":")
        instance = cls.__new__(cls)
        instance._token = secret
        instance._raw_token = raw
        instance._sensitive_values = tuple(dict.fromkeys((raw, encoded)))
        instance._unified = unified
        instance._transport = transport
        instance._owns_transport = False
        instance._prefix = _UNIFIED_PREFIX if unified else f"/chatapi/{encoded}"
        if not unified:
            transport.add_sensitive_url_values(instance._sensitive_values)
        return instance

    def __repr__(self) -> str:
        """Не показывать токен и базовый URL."""
        return "ChatClient()"

    def _path(self, suffix: str) -> str:
        """Собрать путь запроса относительно базового URL транспорта."""
        return f"{self._prefix}{suffix}"

    def _request_headers(self) -> dict[str, str] | None:
        """Заголовки режима: только `CHAT-API-TOKEN` в unified-режиме."""
        if not self._unified:
            return None
        return {_CHAT_TOKEN_HEADER: self._raw_token}

    async def _request_json(
        self,
        method: str,
        suffix: str,
        *,
        params: Mapping[str, str | bool | int] | None = None,
        json_body: Any = None,  # Any: произвольная JSON-структура запроса Chat API
    ) -> Any:
        """Выполнить запрос и перевести ошибки `chatadapter.*` в `ChatError`."""
        try:
            return await self._transport.request_json(
                method,
                self._path(suffix),
                params=params,
                json=json_body,
                headers=self._request_headers(),
            )
        except ApiError as exc:
            translated = _translate_chat_error(exc)
            if translated is not None:
                raise translated from None
            raise

    async def send(
        self,
        client_id: str,
        *,
        query: str | None = None,
        event: str | None = None,
        data: Mapping[str, Any] | None = None,
        client_info: ChatClientInfo | None = None,
        timestamp: datetime | str | None = None,
        cid: str | None = None,
    ) -> ChatResponse:
        """Синхронно отправить запрос клиента в чат.

        Args:
            client_id: идентификатор клиента.
            query: текст запроса (ровно одно из `query`/`event`).
            event: имя события (ровно одно из `query`/`event`).
            data: дополнительные данные для сценария (JSON-объект).
            client_info: информация о клиенте для операторского чата.
            timestamp: время запроса (UTC или строка `YYYY-MM-DDTHH:MM:SS.mmm`).
            cid: идентификатор соединения.

        Returns:
            Ответ бота или оператора.

        Raises:
            ConfigurationError: недопустимые аргументы до запроса.
            ChatError: типизированная ошибка Chat API.
            ModelDecodeError: ответ не соответствует `ChatResponse`.
            ResponseDecodeError: ответ не является JSON.
            TransportError: сетевая ошибка.
        """
        payload = _build_send_payload(
            client_id,
            query=query,
            event=event,
            data=data,
            client_info=client_info,
            timestamp=timestamp,
            cid=cid,
        )
        response = await self._request_json("POST", "", json_body=payload)
        return parse_into(ChatResponse, response)

    async def send_async(
        self,
        client_id: str,
        *,
        query: str | None = None,
        event: str | None = None,
        data: Mapping[str, Any] | None = None,
        client_info: ChatClientInfo | None = None,
        timestamp: datetime | str | None = None,
        cid: str | None = None,
    ) -> ChatQuestion:
        """Асинхронно отправить запрос клиента в чат.

        Аргументы и проверки совпадают с `send`. Ответ — идентификатор
        запроса; пустое тело (в частности, unified-режим облака) даёт
        `ResponseDecodeError`.

        Args:
            client_id: идентификатор клиента.
            query: текст запроса (ровно одно из `query`/`event`).
            event: имя события (ровно одно из `query`/`event`).
            data: дополнительные данные для сценария (JSON-объект).
            client_info: информация о клиенте для операторского чата.
            timestamp: время запроса (UTC или строка `YYYY-MM-DDTHH:MM:SS.mmm`).
            cid: идентификатор соединения.

        Returns:
            Идентификатор асинхронно отправленного запроса.

        Raises:
            ConfigurationError: недопустимые аргументы до запроса.
            ChatError: типизированная ошибка Chat API.
            ModelDecodeError: ответ не соответствует `ChatQuestion`.
            ResponseDecodeError: пустое тело или невалидный JSON.
            TransportError: сетевая ошибка.
        """
        payload = _build_send_payload(
            client_id,
            query=query,
            event=event,
            data=data,
            client_info=client_info,
            timestamp=timestamp,
            cid=cid,
        )
        response = await self._request_json("POST", "/async", json_body=payload)
        if response is None:
            raise ResponseDecodeError(
                "Ответ асинхронной отправки Chat API пуст",
                method="POST",
                url=self._path("/async"),
                secrets=self._sensitive_values,
            )
        return parse_into(ChatQuestion, response)

    async def get_events(
        self,
        client_id: str,
        *,
        all: bool = True,
        cid: str | None = None,
        ts: int | datetime | str | None = None,
    ) -> ChatEventsPage:
        """Получить асинхронные события чата (long polling).

        Args:
            client_id: идентификатор клиента.
            all: `True` — все события (поведение по умолчанию платформы),
                `False` — только ответы оператора.
            cid: необязательный идентификатор соединения.
            ts: фильтр времени: неотрицательный epoch-мс (`0` передаётся),
                `datetime` или строка `YYYY-MM-DDTHH:MM:SS.mmm`; `None` —
                параметр не передаётся.

        Returns:
            Страница событий `ChatEventsPage`.

        Raises:
            ConfigurationError: недопустимые аргументы до запроса.
            ChatError: типизированная ошибка Chat API.
            ModelDecodeError: ответ не соответствует `ChatEventsPage`.
            ResponseDecodeError: ответ не является JSON.
            TransportError: сетевая ошибка или таймаут long polling.
        """
        _validate_client_id(client_id)
        if not isinstance(all, bool):
            raise ConfigurationError("all: ожидается логическое значение")
        cid_value = _validate_optional_cid(cid)
        ts_value = _format_ts(ts)
        params: dict[str, str] = {
            "clientId": client_id,
            "all": "true" if all else "false",
        }
        if cid_value is not None:
            params["cid"] = cid_value
        if ts_value is not None:
            params["ts"] = ts_value
        data = await self._request_json("GET", "/events", params=params)
        return parse_into(ChatEventsPage, data)

    async def history(
        self,
        client_id: str,
        *,
        date_from: int | None = None,
        date_to: int | None = None,
        page_size: int = 10,
        page_num: int = 0,
    ) -> ChatHistoryPage:
        """Получить страницу истории переписки с клиентом.

        Args:
            client_id: идентификатор клиента (сегмент пути).
            date_from: начало периода, epoch-мс (неотрицательный int).
            date_to: конец периода, epoch-мс (неотрицательный int).
            page_size: число сообщений на странице (> 0).
            page_num: номер страницы (>= 0).

        Returns:
            Страница истории `ChatHistoryPage`.

        Raises:
            ConfigurationError: недопустимые аргументы до запроса.
            ChatError: типизированная ошибка Chat API.
            ModelDecodeError: ответ не соответствует `ChatHistoryPage`.
            ResponseDecodeError: ответ не является JSON.
            TransportError: сетевая ошибка.
        """
        _validate_client_id(client_id)
        segment = validate_path_segment(client_id, "client_id")
        date_from_value = _validate_optional_date_ms(date_from, "date_from")
        date_to_value = _validate_optional_date_ms(date_to, "date_to")
        page_size_value = _validate_positive_int_arg(page_size, "page_size")
        page_num_value = _validate_non_negative_int_arg(page_num, "page_num")
        params: dict[str, str | int] = {
            "pageSize": page_size_value,
            "pageNum": page_num_value,
        }
        if date_from_value is not None:
            params["dateFrom"] = date_from_value
        if date_to_value is not None:
            params["dateTo"] = date_to_value
        data = await self._request_json("GET", f"/client/{segment}/history", params=params)
        return parse_into(ChatHistoryPage, data)

    async def get_state(self, client_id: str) -> ChatState:
        """Загрузить состояние чат-приложения для клиента.

        Args:
            client_id: идентификатор клиента (сегмент пути).

        Returns:
            Сохранённое состояние `ChatState`.

        Raises:
            ConfigurationError: недопустимый `client_id` до запроса.
            ChatStateNotFoundError: состояние для клиента не найдено.
            ChatError: иная типизированная ошибка Chat API.
            ModelDecodeError: ответ не является JSON-объектом.
            ResponseDecodeError: ответ не является JSON.
            TransportError: сетевая ошибка.
        """
        _validate_client_id(client_id)
        segment = validate_path_segment(client_id, "client_id")
        data = await self._request_json("GET", f"/client/{segment}/state")
        return parse_chat_state(data)

    async def save_state(self, client_id: str, state: Mapping[str, Any] | ChatState) -> None:
        """Сохранить состояние чат-приложения для клиента.

        Args:
            client_id: идентификатор клиента (сегмент пути).
            state: JSON-объект с строковыми ключами или `ChatState`.

        Raises:
            ConfigurationError: недопустимый `client_id` или состояние не
                является JSON-сериализуемым объектом.
            ChatError: типизированная ошибка Chat API.
            ResponseDecodeError: ответ не является JSON.
            TransportError: сетевая ошибка.
        """
        _validate_client_id(client_id)
        segment = validate_path_segment(client_id, "client_id")
        if isinstance(state, ChatState):
            raw_state: object = state.root
        elif isinstance(state, str | bytes) or not isinstance(state, Mapping):
            raise ConfigurationError("state: ожидается JSON-объект или ChatState")
        else:
            raw_state = state
        payload = _validate_json_object(raw_state, "state")
        await self._request_json("POST", f"/client/{segment}/state", json_body=payload)

    async def aclose(self) -> None:
        """Закрыть транспорт, если клиент создал его сам."""
        if self._owns_transport:
            await self._transport.aclose()

    async def __aenter__(self) -> ChatClient:
        """Войти в асинхронный контекст."""
        return self

    async def __aexit__(self, *exc: object) -> None:
        """Закрыть собственный транспорт при выходе из контекста."""
        await self.aclose()
