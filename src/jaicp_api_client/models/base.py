"""Базовая модель API и безопасный разбор ответов платформы."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError
from pydantic.alias_generators import to_camel

from jaicp_api_client.errors import ModelDecodeError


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
