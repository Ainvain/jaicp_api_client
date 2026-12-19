"""Иерархия исключений клиента и маскирование URL.

Правила:
- все ошибки библиотеки наследуются от `JaicpError`;
- URL в полях и сообщениях всегда замаскирован (`mask_url`);
- тело ответа хранится в исключении, но никогда не попадает в `str(exc)` и логи.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING
from urllib.parse import parse_qsl, quote, urlsplit, urlunsplit

import httpx

if TYPE_CHECKING:
    from jaicp_api_client.models.deploy import DeploySyntaxIssue, DeployTestError
    from jaicp_api_client.nlp.models import TrainingStatus

# Ограничение длины тела ответа, сохраняемого в исключении.
MAX_BODY_LENGTH = 4096


def mask_url(url: str, *, secrets: Sequence[str] = ()) -> str:
    """Замаскировать URL: скрыть userinfo, query, fragment и известные секреты.

    Значения `secrets` заменяются на `***` по всему URL (длинные раньше
    коротких, пустые игнорируются); это нужно для токенов в пути.
    Без `secrets` поведение прежнее: путь не изменяется.

    Args:
        url: Исходный URL.
        secrets: Значения, которые нельзя раскрывать в URL.

    Returns:
        URL без userinfo, со скрытыми значениями query и без fragment.
    """
    parts = urlsplit(url)
    # Удаляем userinfo (user:password@) из netloc, сохраняя хост и порт как есть.
    netloc = parts.netloc.rsplit("@", 1)[-1]
    query = ""
    if parts.query:
        pairs = parse_qsl(parts.query, keep_blank_values=True)
        masked = "&".join(f"{quote(key, safe='')}=***" for key, _ in pairs)
        query = masked
    result = urlunsplit((parts.scheme, netloc, parts.path, query, ""))
    for secret in sorted((value for value in secrets if value), key=len, reverse=True):
        result = result.replace(secret, "***")
    return result


class JaicpError(Exception):
    """Базовая ошибка клиента JAICP."""


class ConfigurationError(JaicpError):
    """Некорректная конфигурация или параметры вызова."""


class TransportError(JaicpError):
    """Сетевая ошибка, таймаут или ошибка TLS после всех попыток."""

    def __init__(self, message: str, *, method: str, url: str, secrets: Sequence[str] = ()) -> None:
        super().__init__(message)
        self.method = method
        self.url = mask_url(url, secrets=secrets)


class ResponseDecodeError(JaicpError):
    """Ответ 2xx не является корректным JSON."""

    def __init__(self, message: str, *, method: str, url: str, secrets: Sequence[str] = ()) -> None:
        super().__init__(message)
        self.method = method
        self.url = mask_url(url, secrets=secrets)


class ModelDecodeError(JaicpError):
    """JSON-ответ 2xx не соответствует ожидаемой модели.

    Сообщение содержит только имя модели, путь до поля и тип ошибки pydantic;
    значения полей и исходный фрагмент ответа в него не попадают.
    """

    def __init__(self, message: str, *, model: str, field_path: str | None = None) -> None:
        super().__init__(message)
        self.model = model
        self.field_path = field_path


class ApiError(JaicpError):
    """Платформа вернула HTTP-статус, отличный от 2xx."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int,
        method: str,
        url: str,
        body: str | None = None,
        headers: Mapping[str, str] | None = None,
        secrets: Sequence[str] = (),
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.method = method
        self.url = mask_url(url, secrets=secrets)
        # Тело и заголовки доступны только как атрибуты и не входят в текст ошибки.
        self.body = body[:MAX_BODY_LENGTH] if body is not None else None
        self.headers = dict(headers) if headers is not None else {}


class AuthenticationError(ApiError):
    """401 или 403: учётные данные не приняты или прав недостаточно."""


class NotFoundError(ApiError):
    """404: ресурс не найден."""


class RateLimitError(ApiError):
    """429: превышен лимит запросов."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int,
        method: str,
        url: str,
        body: str | None = None,
        headers: Mapping[str, str] | None = None,
        retry_after: float | None = None,
        secrets: Sequence[str] = (),
    ) -> None:
        super().__init__(
            message,
            status_code=status_code,
            method=method,
            url=url,
            body=body,
            headers=headers,
            secrets=secrets,
        )
        self.retry_after = retry_after


class ServerError(ApiError):
    """5xx: ошибка на стороне платформы."""


class NlpTrainingError(JaicpError):
    """Обучение NLU завершилось ошибкой или истёк таймаут ожидания.

    `last_error` доступен атрибутом и не включается в текст исключения.
    """

    def __init__(
        self,
        message: str,
        *,
        status: TrainingStatus | None = None,
        timed_out: bool = False,
        last_error: str | None = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.timed_out = timed_out
        self.last_error = last_error


class DeployError(JaicpError):
    """Базовая ошибка публикации в канал.

    Детали (`output`, `error_message`) доступны атрибутами и не попадают в
    `str(exc)`/`repr(exc)`.
    """

    def __init__(
        self,
        message: str,
        *,
        request_id: str | None = None,
        task_id: int | None = None,
        status: str | None = None,
        output: str | None = None,
    ) -> None:
        super().__init__(message)
        self.request_id = request_id
        self.task_id = task_id
        self.status = status
        self.output = output


class DeploySyntaxError(DeployError):
    """Публикация завершилась ошибкой синтаксиса (`deployFailed`)."""

    def __init__(
        self,
        message: str,
        *,
        request_id: str | None = None,
        task_id: int | None = None,
        status: str | None = "deployFailed",
        output: str | None = None,
        issues: Sequence[DeploySyntaxIssue] = (),
    ) -> None:
        super().__init__(
            message,
            request_id=request_id,
            task_id=task_id,
            status=status,
            output=output,
        )
        self.issues = list(issues)


class DeployTestsFailedError(DeployError):
    """Публикация завершилась провалом автотестов (`testFailed`)."""

    def __init__(
        self,
        message: str,
        *,
        request_id: str | None = None,
        task_id: int | None = None,
        status: str | None = "testFailed",
        output: str | None = None,
        test_errors: Sequence[DeployTestError] = (),
    ) -> None:
        super().__init__(
            message,
            request_id=request_id,
            task_id=task_id,
            status=status,
            output=output,
        )
        self.test_errors = list(test_errors)


class DeployPlatformError(DeployError):
    """Ошибка публикации на стороне платформы или неизвестный статус."""

    def __init__(
        self,
        message: str,
        *,
        request_id: str | None = None,
        task_id: int | None = None,
        status: str | None = None,
        output: str | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> None:
        super().__init__(
            message,
            request_id=request_id,
            task_id=task_id,
            status=status,
            output=output,
        )
        self.error_code = error_code
        self.error_message = error_message


class DeployTimeoutError(DeployError):
    """Истёк таймаут ожидания завершения публикации."""

    def __init__(
        self,
        message: str,
        *,
        request_id: str | None = None,
        timeout: float,
    ) -> None:
        super().__init__(message, request_id=request_id)
        self.timeout = timeout


class TestWidgetTimeoutError(JaicpError):
    """Истёк таймаут ожидания ответа тестового виджета."""

    def __init__(self, message: str, *, timeout: float) -> None:
        super().__init__(message)
        self.timeout = timeout


class ReportError(JaicpError):
    """Базовая ошибка формирования отчёта.

    Детали (`request_id`, `task_id`, `status`) доступны атрибутами и не
    попадают в `str(exc)`/`repr(exc)`.
    """

    def __init__(
        self,
        message: str,
        *,
        request_id: str | None = None,
        task_id: str | None = None,
        status: str | None = None,
    ) -> None:
        super().__init__(message)
        self.request_id = request_id
        self.task_id = task_id
        self.status = status


class ReportGenerationError(ReportError):
    """Задача формирования отчёта завершилась статусом ошибки."""

    def __init__(
        self,
        message: str,
        *,
        status: str,
        request_id: str | None = None,
        task_id: str | None = None,
    ) -> None:
        super().__init__(
            message,
            request_id=request_id,
            task_id=task_id,
            status=status,
        )


class ReportPlatformError(ReportError):
    """Ошибка платформы при формировании отчёта.

    `error_message` доступен атрибутом и не попадает в
    `str(exc)`/`repr(exc)`.
    """

    def __init__(
        self,
        message: str,
        *,
        request_id: str | None = None,
        task_id: str | None = None,
        status: str | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> None:
        super().__init__(
            message,
            request_id=request_id,
            task_id=task_id,
            status=status,
        )
        self.error_code = error_code
        self.error_message = error_message


class ReportTimeoutError(ReportError):
    """Истёк таймаут ожидания формирования отчёта."""

    def __init__(
        self,
        message: str,
        *,
        request_id: str | None = None,
        task_id: str | None = None,
        status: str | None = None,
        timeout: float,
    ) -> None:
        super().__init__(
            message,
            request_id=request_id,
            task_id=task_id,
            status=status,
        )
        self.timeout = timeout


class ReportParseError(JaicpError):
    """Не удалось разобрать CSV- или XLSX-отчёт."""


class AccountSwitchError(JaicpError):
    """После переключения активным стал не тот аккаунт, что запрошен.

    Идентификаторы доступны атрибутами и не попадают в `str`/`repr`.
    """

    def __init__(
        self,
        message: str,
        *,
        requested_account_id: int,
        actual_account_id: int,
    ) -> None:
        super().__init__(message)
        self.requested_account_id = requested_account_id
        self.actual_account_id = actual_account_id


class ChatError(JaicpError):
    """Базовая ошибка Chat API.

    Детали (`status_code`, `error_code`, `error_message`) доступны
    атрибутами и не попадают в `str`/`repr`.
    """

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.error_code = error_code
        self.error_message = error_message


class ChatChannelNotFoundError(ChatError):
    """Токен канала Chat API не найден или недействителен."""


class ChatStateNotFoundError(ChatError):
    """Состояние чат-приложения для клиента не найдено."""


class ChatValidationError(ChatError):
    """Запрос отклонён валидацией Chat API."""


class ChatPlatformError(ChatError):
    """Иная ошибка Chat API на стороне платформы."""


def parse_retry_after(value: str | None) -> float | None:
    """Разобрать `Retry-After`: принимается только неотрицательное число секунд."""
    if value is None:
        return None
    try:
        seconds = float(value.strip())
    except ValueError:
        return None
    if not math.isfinite(seconds) or seconds < 0:
        return None
    return seconds


def api_error_from_response(
    response: httpx.Response, *, method: str, secrets: Sequence[str] = ()
) -> ApiError:
    """Построить исключение по HTTP-ответу со статусом не 2xx.

    Args:
        response: Ответ httpx.
        method: HTTP-метод запроса (в верхнем регистре).
        secrets: Значения, которые нужно замаскировать в URL.

    Returns:
        Исключение соответствующего типа с замаскированным URL и телом ответа.
    """
    status = response.status_code
    raw_url = str(response.request.url)
    masked = mask_url(raw_url, secrets=secrets)
    message = f"HTTP {status} для {method} {masked}"
    body = response.text
    headers = response.headers

    def build(cls: type[ApiError]) -> ApiError:
        return cls(
            message,
            status_code=status,
            method=method,
            url=raw_url,
            body=body,
            headers=dict(headers),
            secrets=secrets,
        )

    if status in (401, 403):
        return build(AuthenticationError)
    if status == 404:
        return build(NotFoundError)
    if status == 429:
        return RateLimitError(
            message,
            status_code=status,
            method=method,
            url=raw_url,
            body=body,
            headers=dict(headers),
            retry_after=parse_retry_after(headers.get("retry-after")),
            secrets=secrets,
        )
    if status >= 500:
        return build(ServerError)
    return build(ApiError)
