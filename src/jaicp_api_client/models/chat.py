"""Модели Chat API JAICP."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from typing import Annotated, Any

from pydantic import BeforeValidator, Field, RootModel, field_validator, model_validator

from jaicp_api_client.errors import ModelDecodeError
from jaicp_api_client.models.base import ApiModel, epoch_ms_to_datetime
from jaicp_api_client.secrets import Secret


def _require_int(value: object) -> int:
    """Принимать только int, не `bool` и не строку."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("ожидается целое число")
    return value


def _require_int_or_none(value: object) -> int | None:
    """Принимать `None` или int без `bool`."""
    if value is None:
        return None
    return _require_int(value)


def _require_number(value: object) -> float:
    """Принимать конечное число, не `bool` и не строку."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError("ожидается число")
    try:
        result = float(value)
    except OverflowError:
        raise ValueError("число вне допустимого диапазона") from None
    if not math.isfinite(result):
        raise ValueError("число должно быть конечным")
    return result


def _require_number_or_none(value: object) -> float | None:
    """Принимать `None` или конечное число без `bool`."""
    if value is None:
        return None
    return _require_number(value)


def _require_bool(value: object) -> bool:
    """Принимать только логическое значение."""
    if not isinstance(value, bool):
        raise ValueError("ожидается логическое значение")
    return value


def _require_bool_or_none(value: object) -> bool | None:
    """Принимать `None` или логическое значение."""
    if value is None:
        return None
    return _require_bool(value)


def _parse_utc_datetime(value: object) -> datetime:
    """Разобрать ISO-строку или `datetime`; naive считать UTC, aware — в UTC."""
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value)
        except ValueError:
            raise ValueError("ожидается строка ISO или datetime") from None
    else:
        raise ValueError("ожидается строка ISO или datetime")
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    try:
        return parsed.astimezone(UTC)
    except (OverflowError, OSError, ValueError):
        raise ValueError("дата вне допустимого диапазона") from None


ChatInt = Annotated[int, BeforeValidator(_require_int)]
ChatFloat = Annotated[float, BeforeValidator(_require_number)]
ChatBool = Annotated[bool, BeforeValidator(_require_bool)]
ChatOptionalInt = Annotated[int | None, BeforeValidator(_require_int_or_none)]
ChatOptionalFloat = Annotated[float | None, BeforeValidator(_require_number_or_none)]
ChatOptionalBool = Annotated[bool | None, BeforeValidator(_require_bool_or_none)]


class ChatClientInfo(ApiModel):
    """Информация о клиенте для передачи в операторский чат.

    Имена и ссылка на аватар не выводятся в `repr`/`str`.
    """

    first_name: str | None = None
    last_name: str | None = None
    user_pic: str | None = None

    def __repr__(self) -> str:
        """Не раскрывать персональные данные клиента."""
        return "ChatClientInfo()"

    def __str__(self) -> str:
        """Строковое представление без персональных данных."""
        return self.__repr__()


class ChatResponseData(ApiModel):
    """Данные ответа бота или оператора в Chat API.

    Содержимое ответа может включать пользовательский текст и поля
    `$response`, поэтому не выводится в `repr`/`str`.
    """

    nlp_class: str | None = None
    confidence: ChatOptionalFloat = None
    answer: str
    replies: list[dict[str, Any]] = Field(default_factory=list)
    new_session_started: ChatOptionalBool = None
    transition_history: list[str] | None = None
    state_history: list[str] | None = None
    is_new_client: ChatOptionalBool = None
    is_need_to_save_to_reporter: ChatOptionalBool = None
    end_session: ChatOptionalBool = None
    message_timestamp: datetime | None = None

    @field_validator("message_timestamp", mode="before")
    @classmethod
    def _parse_message_timestamp(cls, value: object) -> datetime | None:
        """Перевести epoch-мс `messageTimestamp` в `datetime` UTC."""
        return epoch_ms_to_datetime(value)

    @field_validator("replies", mode="before")
    @classmethod
    def _normalize_replies(cls, value: object) -> object:
        """Нормализовать `null` в пустой список реплик."""
        if value is None:
            return []
        return value

    def __repr__(self) -> str:
        """Не показывать текст ответа и пользовательские поля."""
        return "ChatResponseData()"

    def __str__(self) -> str:
        """Строковое представление без содержимого ответа."""
        return self.__repr__()


class ChatResponse(ApiModel):
    """Ответ бота или оператора из Chat API."""

    token: Secret | None = None
    client_id: str
    question_id: str
    data: ChatResponseData
    timestamp: datetime
    block_form: ChatOptionalBool = None
    status: str | None = None
    end_session: ChatOptionalBool = None

    @field_validator("timestamp", mode="before")
    @classmethod
    def _parse_timestamp(cls, value: object) -> datetime:
        """Разобрать время ответа и привести к UTC."""
        return _parse_utc_datetime(value)

    def __repr__(self) -> str:
        """Показать только время ответа, скрывая текст и токен."""
        return f"ChatResponse(timestamp={self.timestamp.isoformat()!r})"

    def __str__(self) -> str:
        """Строковое представление без содержимого ответа."""
        return self.__repr__()


class ChatQuestion(ApiModel):
    """Идентификатор асинхронно отправленного запроса."""

    question_id: str

    @field_validator("question_id", mode="before")
    @classmethod
    def _validate_question_id(cls, value: object) -> str:
        """Проверить непустой строковый идентификатор запроса."""
        if not isinstance(value, str) or not value.strip():
            raise ValueError("question_id: ожидается непустая строка")
        return value

    def __repr__(self) -> str:
        """Не раскрывать идентификатор запроса."""
        return "ChatQuestion()"

    def __str__(self) -> str:
        """Строковое представление без идентификатора."""
        return self.__repr__()


class ChatRequest(ApiModel):
    """Запрос клиента или событие из Chat API.

    Текст запроса, дополнительные данные и токен не выводятся в `repr`/`str`.
    """

    token: Secret | None = None
    client_id: str
    question_id: str | None = None
    query: str | None = None
    event: str | None = None
    data: dict[str, Any] | None = None
    client_info: ChatClientInfo | None = None
    timestamp: datetime
    status: str | None = None
    cid: str | None = None

    @field_validator("timestamp", mode="before")
    @classmethod
    def _parse_timestamp(cls, value: object) -> datetime:
        """Разобрать время запроса и привести к UTC."""
        return _parse_utc_datetime(value)

    def __repr__(self) -> str:
        """Показать только время запроса, скрывая текст и токен."""
        return f"ChatRequest(timestamp={self.timestamp.isoformat()!r})"

    def __str__(self) -> str:
        """Строковое представление без текста запроса."""
        return self.__repr__()


def _parse_typed_message(kind: object, raw: object) -> object:
    """Разобрать вложенное событие/сообщение по полю `type`."""
    if isinstance(raw, ChatRequest | ChatResponse):
        return raw
    if not isinstance(raw, dict):
        return raw
    if kind == "request":
        return ChatRequest.model_validate(raw)
    if kind in ("botResponse", "humanResponse"):
        return ChatResponse.model_validate(raw)
    return raw


class ChatEvent(ApiModel):
    """Событие из long polling Chat API."""

    timestamp: ChatInt = 0
    type: str
    event: dict[str, Any] | ChatRequest | ChatResponse = Field(union_mode="left_to_right")

    @model_validator(mode="before")
    @classmethod
    def _dispatch_event(cls, data: object) -> object:
        """Выбрать модель события по `type`, неизвестный тип оставить словарём."""
        if isinstance(data, dict):
            normalized = dict(data)
            normalized["event"] = _parse_typed_message(
                normalized.get("type"), normalized.get("event")
            )
            return normalized
        return data

    def __repr__(self) -> str:
        """Показать тип и время события без содержимого."""
        return f"ChatEvent(type={self.type!r}, timestamp={self.timestamp!r})"

    def __str__(self) -> str:
        """Строковое представление без содержимого события."""
        return self.__repr__()


class ChatEventsPage(ApiModel):
    """Ответ `GET .../events` со списком событий."""

    has_more: ChatBool
    events: list[ChatEvent] = Field(default_factory=list)

    def __repr__(self) -> str:
        """Показать признак продолжения и число событий."""
        return f"ChatEventsPage(has_more={self.has_more!r}, events={len(self.events)})"

    def __str__(self) -> str:
        """Строковое представление без содержимого событий."""
        return self.__repr__()


class ChatHistoryMessage(ApiModel):
    """Сообщение из истории переписки Chat API."""

    type: str
    message: dict[str, Any] | ChatRequest | ChatResponse = Field(union_mode="left_to_right")

    @model_validator(mode="before")
    @classmethod
    def _dispatch_message(cls, data: object) -> object:
        """Выбрать модель сообщения по `type`, неизвестный тип оставить словарём."""
        if isinstance(data, dict):
            normalized = dict(data)
            normalized["message"] = _parse_typed_message(
                normalized.get("type"), normalized.get("message")
            )
            return normalized
        return data

    def __repr__(self) -> str:
        """Показать только тип сообщения."""
        return f"ChatHistoryMessage(type={self.type!r})"

    def __str__(self) -> str:
        """Строковое представление без содержимого сообщения."""
        return self.__repr__()


class ChatHistoryPage(ApiModel):
    """Страница истории переписки Chat API."""

    page_size: ChatInt
    page_number: ChatInt
    total: ChatInt
    messages: list[ChatHistoryMessage] = Field(default_factory=list)

    def __repr__(self) -> str:
        """Показать размеры страницы и число сообщений без содержимого."""
        return (
            f"ChatHistoryPage(page_size={self.page_size!r}, "
            f"page_number={self.page_number!r}, total={self.total!r}, "
            f"messages={len(self.messages)})"
        )

    def __str__(self) -> str:
        """Строковое представление без содержимого сообщений."""
        return self.__repr__()


class ChatState(RootModel[dict[str, Any]]):
    """Произвольное состояние чат-приложения из Chat API.

    Содержимое может включать пользовательские данные, поэтому в `repr`/`str`
    показывается только число ключей.
    """

    root: dict[str, Any]

    def __repr__(self) -> str:
        """Показать только число ключей состояния."""
        return f"ChatState(key_count={len(self.root)})"

    def __str__(self) -> str:
        """Строковое представление без содержимого состояния."""
        return self.__repr__()


def parse_chat_state(data: Any) -> ChatState:
    """Разобрать JSON-объект состояния, не раскрывая значение в ошибке."""
    if not isinstance(data, dict):
        raise ModelDecodeError(
            "Ответ не соответствует модели ChatState: ожидался JSON-объект",
            model="ChatState",
        )
    return ChatState.model_validate(data)
