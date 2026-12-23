"""Безопасная сериализация результатов и ошибок MCP-инструментов."""

from __future__ import annotations

import dataclasses
import enum
import json
import logging
from collections.abc import Iterable, Mapping
from datetime import date, datetime, time
from typing import Any

import pydantic
from mcp.server.fastmcp.exceptions import ToolError
from pydantic import TypeAdapter

from jaicp_api_client import (
    AccountSwitchError,
    ApiError,
    ChatError,
    DeployError,
    DeployPlatformError,
    DeploySyntaxError,
    DeployTestsFailedError,
    DeployTimeoutError,
    JaicpError,
    ModelDecodeError,
    NlpTrainingError,
    RateLimitError,
    ReportPlatformError,
    ReportTimeoutError,
    ResponseDecodeError,
    Secret,
    TestWidgetTimeoutError,
    TransportError,
)
from mcp_server.masking import mask_sensitive_text

logger = logging.getLogger("mcp_server")

_OMIT_FIELDS: dict[str, frozenset[str]] = {
    "DeploymentResult": frozenset({"output"}),
    "AsyncEvent": frozenset({"payload", "error"}),
    "TrainingStatus": frozenset({"last_error"}),
    "ReportTask": frozenset({"file_url"}),
}


def to_jsonable(value: Any) -> Any:
    """Преобразовать значение в JSON-безопасное без раскрытия секретов."""
    if value is None or isinstance(value, str | int | float | bool):
        return value
    if isinstance(value, Secret):
        return "<secret>"
    if isinstance(value, enum.Enum):
        return to_jsonable(value.value)
    if isinstance(value, datetime | date | time):
        return value.isoformat()
    if isinstance(value, bytes):
        return "<binary>"
    if isinstance(value, pydantic.BaseModel):
        model_name = type(value).__name__
        omitted = _OMIT_FIELDS.get(model_name, frozenset())
        result: dict[str, Any] = {}
        for field_name in type(value).model_fields:
            if field_name in omitted or not hasattr(value, field_name):
                continue
            field_value = getattr(value, field_name)
            if (
                model_name == "Channel"
                and field_name == "custom_data"
                and isinstance(field_value, str)
            ):
                result[field_name] = "<скрыто>"
                continue
            result[field_name] = to_jsonable(field_value)
        return result
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {
            item.name: to_jsonable(getattr(value, item.name)) for item in dataclasses.fields(value)
        }
    if isinstance(value, Mapping):
        return {str(key): to_jsonable(item) for key, item in value.items()}
    if isinstance(value, list | tuple | set | frozenset):
        return [to_jsonable(item) for item in value]
    return str(value)


def _format_validation_error(exc: pydantic.ValidationError) -> str:
    details: list[str] = []
    for error in exc.errors(include_input=False, include_url=False):
        location = ".".join(str(part) for part in error.get("loc", ()))
        error_type = str(error.get("type", "validation_error"))
        details.append(f"{location}: {error_type}" if location else error_type)
    suffix = "; ".join(details) if details else "ошибка валидации"
    return f"Неверные параметры: {suffix}"


def validate_model[ModelT: pydantic.BaseModel](model_cls: type[ModelT], data: Any) -> ModelT:
    """Разобрать словарь в модель, не раскрывая значения в ошибке."""
    try:
        return model_cls.model_validate(data)
    except pydantic.ValidationError as exc:
        raise ToolError(_format_validation_error(exc)) from None


def validate_type(annotation: Any, data: Any) -> Any:
    """Проверить значение TypeAdapter'ом без раскрытия значений в ошибке."""
    try:
        return TypeAdapter(annotation).validate_python(data)
    except pydantic.ValidationError as exc:
        raise ToolError(_format_validation_error(exc)) from None


def _append_safe_attrs(exc: BaseException, parts: list[str]) -> None:
    if isinstance(exc, ModelDecodeError):
        parts.append(f"model={exc.model}")
        if exc.field_path:
            parts.append(f"field_path={exc.field_path}")
    if isinstance(exc, AccountSwitchError):
        parts.append(f"requested_account_id={exc.requested_account_id}")
        parts.append(f"actual_account_id={exc.actual_account_id}")
    if isinstance(exc, DeployError):
        for attr in ("request_id", "task_id", "status"):
            value = getattr(exc, attr)
            if value is not None:
                parts.append(f"{attr}={value}")
    if isinstance(exc, DeploySyntaxError):
        parts.append("issues=" + json.dumps(to_jsonable(list(exc.issues)), ensure_ascii=False))
    if isinstance(exc, DeployTestsFailedError):
        parts.append(
            "test_errors=" + json.dumps(to_jsonable(list(exc.test_errors)), ensure_ascii=False)
        )
    if isinstance(exc, DeployPlatformError) and exc.error_code:
        parts.append(f"error_code={exc.error_code}")
    if isinstance(exc, DeployTimeoutError | ReportTimeoutError | TestWidgetTimeoutError):
        parts.append(f"timeout={exc.timeout}")
    if isinstance(exc, NlpTrainingError):
        parts.append(f"timed_out={str(exc.timed_out).lower()}")
        if exc.status is not None:
            parts.append(
                "training_status=" + json.dumps(to_jsonable(exc.status), ensure_ascii=False)
            )
    if isinstance(exc, ReportPlatformError) and exc.error_code:
        parts.append(f"error_code={exc.error_code}")
    if isinstance(exc, ReportPlatformError | ReportTimeoutError) or (
        hasattr(exc, "request_id") and not isinstance(exc, DeployError)
    ):
        request_id = getattr(exc, "request_id", None)
        if request_id is not None:
            parts.append(f"request_id={request_id}")
        status = getattr(exc, "status", None)
        if status is not None and not isinstance(status, str | int | None):
            status = type(status).__name__
        if status is not None and not isinstance(exc, NlpTrainingError):
            parts.append(f"status={status}")
    if isinstance(exc, ChatError):
        if exc.status_code is not None:
            parts.append(f"status_code={exc.status_code}")
        if exc.error_code:
            parts.append(f"error_code={exc.error_code}")
    if isinstance(exc, RateLimitError) and exc.retry_after is not None:
        parts.append(f"retry_after={exc.retry_after}")


def tool_error(exc: BaseException, *, secrets: Iterable[str] = ()) -> ToolError:
    """Преобразовать исключение в безопасный ToolError без сырых деталей."""
    if isinstance(exc, ToolError):
        return exc
    if isinstance(exc, pydantic.ValidationError):
        return ToolError(_format_validation_error(exc))
    secret_values = tuple(secrets)
    if isinstance(exc, ApiError):
        parts = [f"Ошибка API (HTTP {exc.status_code})"]
        _append_safe_attrs(exc, parts)
        return ToolError("; ".join(parts))
    if isinstance(exc, TransportError):
        return ToolError("Сетевая ошибка")
    if isinstance(exc, ResponseDecodeError):
        return ToolError("Не удалось разобрать ответ платформы")
    if isinstance(exc, JaicpError):
        message = mask_sensitive_text(str(exc), secret_values).strip() or type(exc).__name__
        parts = [message]
        _append_safe_attrs(exc, parts)
        result = "; ".join(parts)
        return ToolError(mask_sensitive_text(result, secret_values))
    logger.error("Неожиданная ошибка инструмента: %s", type(exc).__name__)
    return ToolError(f"Внутренняя ошибка: {type(exc).__name__}")
