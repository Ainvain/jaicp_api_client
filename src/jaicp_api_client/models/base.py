"""Базовая модель API и безопасный разбор ответов платформы."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError
from pydantic.alias_generators import to_camel

from jaicp_api_client.errors import ModelDecodeError


def epoch_ms_to_datetime(value: object) -> datetime | None:
    """Перевести epoch-мс платформы в `datetime` UTC; 0 и `None` — `None`.

    Aware `datetime` возвращается как есть, naive `datetime` получает UTC.

    Args:
        value: epoch-мс, `datetime`, `None`.

    Returns:
        `datetime` в UTC или `None`.

    Raises:
        ValueError: значение не является числом миллисекунд или `datetime`.
    """
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=UTC)
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError("время должно быть числом миллисекунд")
    if value == 0:
        return None
    try:
        return datetime.fromtimestamp(value / 1000, tz=UTC)
    except (OverflowError, OSError, ValueError):
        raise ValueError("время вне допустимого диапазона") from None


class ApiModel(BaseModel):
    """Базовая модель ответов и запросов JAICP.

    Поля в Python пишутся в snake_case, в JSON — в camelCase; лишние поля
    сохраняются в `model_extra`, чтобы новые поля платформы не ломали разбор.
    """

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="allow",
    )


def parse_into[ModelT: ApiModel](model_cls: type[ModelT], data: Any) -> ModelT:
    """Разобрать JSON-ответ в модель, не раскрывая значения в ошибке.

    Args:
        model_cls: класс модели-наследника `ApiModel`.
        data: разобранный JSON ответа.

    Returns:
        Экземпляр модели.

    Raises:
        ModelDecodeError: ответ не является объектом или не соответствует модели;
            в сообщение попадают только имя модели, путь поля и тип ошибки.
    """
    name = model_cls.__name__
    if not isinstance(data, dict):
        raise ModelDecodeError(
            f"Ответ не соответствует модели {name}: ожидался JSON-объект",
            model=name,
        )
    try:
        return model_cls.model_validate(data)
    except ValidationError as exc:
        first = exc.errors()[0]
        loc = first["loc"]
        path = ".".join(str(part) for part in loc) or None
        error_type = first["type"]
        where = f": поле {path}" if path else ""
        raise ModelDecodeError(
            f"Ответ не соответствует модели {name}{where} — {error_type}",
            model=name,
            field_path=path,
        ) from None


def parse_string_list(data: Any) -> list[str]:
    """Разобрать JSON-массив строк, не раскрывая значения в ошибке."""
    if not isinstance(data, list) or any(not isinstance(item, str) for item in data):
        raise ModelDecodeError("Ответ не соответствует модели list[str]", model="list[str]")
    return data


def parse_list_into[ModelT: ApiModel](item_cls: type[ModelT], data: Any) -> list[ModelT]:
    """Разобрать JSON-массив ответа в список моделей.

    Args:
        item_cls: класс элемента-наследника `ApiModel`.
        data: разобранный JSON ответа.

    Returns:
        Список моделей.

    Raises:
        ModelDecodeError: ответ не является массивом или элемент не соответствует
            модели; в сообщение попадают имя `list[<Модель>]`, путь `[i].поле`
            и тип ошибки без значения.
    """
    name = f"list[{item_cls.__name__}]"
    if not isinstance(data, list):
        raise ModelDecodeError(
            f"Ответ не соответствует модели {name}: ожидался JSON-массив",
            model=name,
        )
    items: list[ModelT] = []
    for index, raw in enumerate(data):
        try:
            items.append(item_cls.model_validate(raw))
        except ValidationError as exc:
            first = exc.errors()[0]
            loc = first["loc"]
            suffix = ".".join(str(part) for part in loc)
            path = f"[{index}]" + (f".{suffix}" if suffix else "")
            error_type = first["type"]
            raise ModelDecodeError(
                f"Ответ не соответствует модели {name}: поле {path} — {error_type}",
                model=name,
                field_path=path,
            ) from None
    return items
