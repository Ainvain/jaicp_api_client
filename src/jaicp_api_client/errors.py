"""Иерархия исключений клиента и маскирование URL.

Правила:
- все ошибки библиотеки наследуются от `JaicpError`;
- URL в полях и сообщениях всегда замаскирован (`mask_url`);
- тело ответа хранится в исключении, но никогда не попадает в `str(exc)` и логи.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from urllib.parse import parse_qsl, quote, urlsplit, urlunsplit

import httpx

# Ограничение длины тела ответа, сохраняемого в исключении.
MAX_BODY_LENGTH = 4096


def mask_url(url: str) -> str:
    """Замаскировать URL: скрыть userinfo, значения query и fragment.

    Путь не маскируется: путь может нести идентификатор (например, токен канала),
    но для служебных URL с query-секретами достаточно скрыть query.

    Args:
        url: Исходный URL.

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
    return urlunsplit((parts.scheme, netloc, parts.path, query, ""))


class JaicpError(Exception):
    """Базовая ошибка клиента JAICP."""


class ConfigurationError(JaicpError):
    """Некорректная конфигурация или параметры вызова."""


class TransportError(JaicpError):
    """Сетевая ошибка, таймаут или ошибка TLS после всех попыток."""

    def __init__(self, message: str, *, method: str, url: str) -> None:
        super().__init__(message)
        self.method = method
        self.url = mask_url(url)


class ResponseDecodeError(JaicpError):
    """Ответ 2xx не является корректным JSON."""

    def __init__(self, message: str, *, method: str, url: str) -> None:
        super().__init__(message)
        self.method = method
        self.url = mask_url(url)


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
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.method = method
        self.url = mask_url(url)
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
    ) -> None:
        super().__init__(
            message,
            status_code=status_code,
            method=method,
            url=url,
            body=body,
            headers=headers,
        )
        self.retry_after = retry_after


class ServerError(ApiError):
    """5xx: ошибка на стороне платформы."""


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


def api_error_from_response(response: httpx.Response, *, method: str) -> ApiError:
    """Построить исключение по HTTP-ответу со статусом не 2xx.

    Args:
        response: Ответ httpx.
        method: HTTP-метод запроса (в верхнем регистре).

    Returns:
        Исключение соответствующего типа с замаскированным URL и телом ответа.
    """
    status = response.status_code
    raw_url = str(response.request.url)
    masked = mask_url(raw_url)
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
        )
    if status >= 500:
        return build(ServerError)
    return build(ApiError)
