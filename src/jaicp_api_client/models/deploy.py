"""Модели публикации в канал и Async API JAICP."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic import field_validator

from jaicp_api_client.models.base import ApiModel, epoch_ms_to_datetime


class DeployRequest(ApiModel):
    """Тело запроса `POST /api/v1/async/bot-channels/deploy`."""

    project_short_name: str
    bot_id: str
    force_deploy: bool = False
    skip_notifications: bool = False
    skip_tests: bool = False
    run_tests_in_background: bool = False


class DeployHandle(ApiModel):
    """Идентификатор асинхронного запроса публикации из заголовка ответа."""

    request_id: str


class DeploySyntaxIssue(ApiModel):
    """Ошибка синтаксиса, разобранная из `output` публикации."""

    file: str
    line: int
    column: int
    message: str


class DeployTestError(ApiModel):
    """Ошибка автотеста, разобранная из `output` публикации."""

    file: str | None = None
    test_case: str
    line: int | None = None
    message: str


class DeploymentResult(ApiModel):
    """Результат публикации из `payload` асинхронного события."""

    bot_id: str | None = None
    task_id: int | None = None
    status: str
    ref_type: str | None = None
    ref_value: str | None = None
    revision_comment: str | None = None
    revision_hash: str | None = None
    start_date: datetime | None = None
    finish_date: datetime | None = None
    output: str | None = None

    @field_validator("start_date", "finish_date", mode="before")
    @classmethod
    def _parse_ms_date(cls, value: object) -> datetime | None:
        """Перевести epoch-мс платформы в `datetime` UTC."""
        return epoch_ms_to_datetime(value)

    def __repr__(self) -> str:
        """Показать только безопасные для логов поля без `output` и `model_extra`."""
        return (
            f"DeploymentResult(bot_id={self.bot_id!r}, task_id={self.task_id!r}, "
            f"status={self.status!r}, start_date={self.start_date!r}, "
            f"finish_date={self.finish_date!r})"
        )

    def __str__(self) -> str:
        """Использовать безопасное представление без `output` и `model_extra`."""
        return self.__repr__()


class AsyncEvent(ApiModel):
    """Элемент ответа `GET /api/v1/async/events`."""

    is_ok: bool
    request_id: str
    is_async: bool | None = None
    request_time: datetime | None = None
    response_time: datetime | None = None
    # Any: payload классифицируется в DeployService (dict/не-dict).
    payload: Any = None
    error: dict[str, Any] | str | None = None

    @field_validator("request_time", "response_time", mode="before")
    @classmethod
    def _parse_datetime(cls, value: object) -> datetime | None:
        """Разобрать время платформы; пустая строка и `None` дают `None`."""
        if value is None:
            return None
        if isinstance(value, datetime):
            return value if value.tzinfo is not None else value.replace(tzinfo=UTC)
        if isinstance(value, str):
            text = value.strip()
            if not text:
                return None
            try:
                parsed = datetime.fromisoformat(text)
            except ValueError:
                raise ValueError("дата должна быть строкой ISO") from None
            if parsed.tzinfo is None:
                return parsed.replace(tzinfo=UTC)
            return parsed.astimezone(UTC)
        raise ValueError("дата должна быть строкой ISO")

    def __repr__(self) -> str:
        """Показать безопасные поля без `payload` и `error`."""
        return (
            f"AsyncEvent(is_ok={self.is_ok!r}, request_id={self.request_id!r}, "
            f"request_time={self.request_time!r}, response_time={self.response_time!r})"
        )

    def __str__(self) -> str:
        """Использовать безопасное представление без `payload` и `error`."""
        return self.__repr__()
