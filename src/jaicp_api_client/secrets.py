"""Маскирующая обёртка над секретной строкой.

Секреты (токены каналов, пароли репозиториев) не должны попадать в `repr`,
`str`, f-строки, логи и тексты ошибок. Значение доступно только явным вызовом
`reveal()`. Учтите: `model_dump()` и `model_dump_json()` pydantic раскрывают
значение — дампы моделей с секретами не логируются.
"""

from __future__ import annotations

from typing import Any

from pydantic_core import core_schema


class Secret:
    """Неизменяемая обёртка, скрывающая значение в `repr` и `str`."""

    __slots__ = ("_value",)
    _value: str | None

    def __init__(self, value: str | None) -> None:
        object.__setattr__(self, "_value", value)

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError("Secret неизменяем")

    def __delattr__(self, name: str) -> None:
        raise AttributeError("Secret неизменяем")

    def reveal(self) -> str | None:
        """Вернуть исходное значение (единственный способ его получить)."""
        return self._value

    def __repr__(self) -> str:
        """Показать маску вместо значения."""
        return "<secret>" if self._value else "<empty secret>"

    def __str__(self) -> str:
        """Показать маску вместо значения."""
        return repr(self)

    def __bool__(self) -> bool:
        """Пустое значение и `None` считаются ложными."""
        return bool(self._value)

    def __eq__(self, other: object) -> bool:
        """Сравнивать только с другим `Secret`."""
        if not isinstance(other, Secret):
            return NotImplemented
        return self._value == other._value

    def __hash__(self) -> int:
        """Хеш по значению для использования в множествах и словарях."""
        return hash((Secret, self._value))

    @classmethod
    def _validate(cls, value: Any) -> Secret:
        if isinstance(value, cls):
            return value
        if isinstance(value, str):
            return cls(value)
        raise ValueError("Secret ожидает строку")

    @classmethod
    def _serialize(cls, value: Secret) -> str | None:
        return value.reveal()

    @classmethod
    def __get_pydantic_core_schema__(cls, source_type: Any, handler: Any) -> core_schema.CoreSchema:
        """Схема pydantic: из строки, сериализация раскрывает значение."""
        return core_schema.no_info_plain_validator_function(
            cls._validate,
            serialization=core_schema.plain_serializer_function_ser_schema(
                cls._serialize, return_schema=core_schema.nullable_schema(core_schema.str_schema())
            ),
            json_schema_input_schema=core_schema.str_schema(),
        )
