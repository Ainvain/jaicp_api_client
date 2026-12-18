"""HTTP-транспорт ядра клиента."""

from __future__ import annotations

import asyncio
import logging
import ssl
from collections.abc import Awaitable, Callable, Mapping
from typing import Any, Literal

import httpx

from jaicp_api_client.config import JaicpConfig, validate_base_url
from jaicp_api_client.errors import (
    ConfigurationError,
    ResponseDecodeError,
    TransportError,
    api_error_from_response,
    mask_url,
)
from jaicp_api_client.http.auth import Auth
from jaicp_api_client.version import __version__

logger = logging.getLogger(__name__)

Contour = Literal["public", "web", "chat"]

_HEADERS_BY_DEFAULT = {
    "User-Agent": f"jaicp-api-client/{__version__}",
    "Accept": "application/json",
}

# Ретраи допускаются только для идемпотентных методов по HTTP-семантике.
_IDEMPOTENT_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "PUT", "DELETE"})
_RETRY_STATUSES = frozenset({502, 503, 504})


class HttpTransport:
    """Асинхронный HTTP-транспорт одного контура JAICP.

    Не знает про доменные модели: возвращает `httpx.Response` или разобранный JSON
    и маппит HTTP-статусы в исключения ядра.
    """

    def __init__(
        self,
        *,
        base_url: str,
        config: JaicpConfig,
        auth: Auth | None = None,
        default_headers: Mapping[str, str] | None = None,
        client: httpx.AsyncClient | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        """Создать транспорт контура.

        Args:
            base_url: Базовый URL контура (приоритетнее `config.base_url`).
            config: Конфигурация ядра: таймауты, CA-бандл, прокси, ретраи.
            auth: Объект авторизации; `None` — запросы без авторизации.
            default_headers: Заголовки по умолчанию поверх `User-Agent` и `Accept`.
            client: Внешний HTTP-клиент; его настройки не переопределяются и он не закрывается.
            sleep: Функция задержки перед повтором, инжектируется в тестах.

        Raises:
            ConfigurationError: невалидный URL, параметры или настройки TLS/клиента.
        """
        validate_base_url("base_url", base_url)
        self._base_url = base_url.rstrip("/")
        self._config = config
        self._auth = auth
        self._default_headers = dict(_HEADERS_BY_DEFAULT)
        if default_headers is not None:
            self._default_headers.update(default_headers)
        self._sleep = sleep
        self._owns_client = client is None
        if client is not None and not str(client.base_url):
            raise ConfigurationError("У внешнего HTTP-клиента не задан base_url")
        self._client = client if client is not None else self._create_client()

    @classmethod
    def from_config(
        cls,
        config: JaicpConfig,
        *,
        contour: Contour = "public",
        auth: Auth | None = None,
        default_headers: Mapping[str, str] | None = None,
        client: httpx.AsyncClient | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> HttpTransport:
        """Собрать транспорт для контура из конфигурации.

        Args:
            config: Конфигурация ядра.
            contour: `public` (base_url), `web` (web_base_url или base_url),
                `chat` (chat_base_url).
            auth: Объект авторизации контура.
            default_headers: Дополнительные заголовки по умолчанию.
            client: Внешний HTTP-клиент (не закрывается транспортом).
            sleep: Функция задержки перед повтором (инжектируется в тестах).

        Returns:
            Настроенный транспорт.

        Raises:
            ConfigurationError: для `chat` не задан `chat_base_url`.
        """
        if contour == "public":
            base_url = config.base_url
        elif contour == "web":
            base_url = config.web_base_url or config.base_url
        elif contour == "chat":
            if not config.chat_base_url:
                raise ConfigurationError("Для контура chat не задан chat_base_url")
            base_url = config.chat_base_url
        else:
            raise ConfigurationError(f"Неизвестный контур: {contour}")
        return cls(
            base_url=base_url,
            config=config,
            auth=auth,
            default_headers=default_headers,
            client=client,
            sleep=sleep,
        )

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, str | int | bool] | None = None,
        json: Any = None,  # Any: произвольная JSON-структура на границе внешнего API
        files: Mapping[str, tuple[str, bytes, str]] | None = None,
        headers: Mapping[str, str] | None = None,
        timeout: float | None = None,
    ) -> httpx.Response:
        """Выполнить HTTP-запрос и вернуть ответ 2xx.

        Args:
            method: HTTP-метод (нормализуется в верхний регистр).
            path: Путь, начинающийся с `/`.
            params: Query-параметры.
            json: Тело запроса в JSON.
            files: Поля multipart-формы: имя поля → `(filename, content, content_type)`.
                Нельзя сочетать с `json`.
            headers: Заголовки запроса (перекрывают заголовки по умолчанию).
            timeout: Таймаут на запрос; по умолчанию — из конфигурации.

        Returns:
            Ответ `httpx.Response` со статусом 2xx.

        Raises:
            ConfigurationError: некорректные параметры, URL или `json` вместе с `files`.
            TransportError: сетевая ошибка после всех попыток.
            ApiError: ответ с не-2xx статусом (наследники по статусу).
        """
        method = method.upper()
        self._validate_request_args(path, timeout)
        if files is not None and json is not None:
            raise ConfigurationError("Нельзя одновременно передавать json и files")
        url = self._base_url + path
        attempt = 0
        auth_refreshed = False
        while True:
            try:
                response, generation = await self._send_once(
                    method,
                    url,
                    params=params,
                    json=json,
                    files=files,
                    headers=headers,
                    timeout=timeout,
                )
            except httpx.TransportError as exc:
                if method in _IDEMPOTENT_METHODS and attempt < self._config.max_retries:
                    await self._sleep(self._config.retry_backoff * (2**attempt))
                    attempt += 1
                    continue
                logger.debug("HTTP %s %s -> сетевая ошибка", method, mask_url(url))
                raise TransportError(
                    f"Сетевая ошибка: {method} {mask_url(url)}",
                    method=method,
                    url=url,
                ) from exc
            if response.status_code == 401 and self._auth is not None and not auth_refreshed:
                auth_refreshed = True
                if await self._auth.refresh(self._client, generation=generation):
                    continue
            if (
                response.status_code in _RETRY_STATUSES
                and method in _IDEMPOTENT_METHODS
                and attempt < self._config.max_retries
            ):
                await self._sleep(self._config.retry_backoff * (2**attempt))
                attempt += 1
                continue
            logger.debug("HTTP %s %s -> %s", method, mask_url(url), response.status_code)
            if response.is_success:
                return response
            raise api_error_from_response(response, method=method)

    async def request_json(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, str | int | bool] | None = None,
        json: Any = None,  # Any: произвольная JSON-структура на границе внешнего API
        files: Mapping[str, tuple[str, bytes, str]] | None = None,
        headers: Mapping[str, str] | None = None,
        timeout: float | None = None,
    ) -> Any:
        """Выполнить запрос и разобрать JSON-ответ.

        Пустое тело или 204 возвращают `None`.

        Args:
            method: HTTP-метод.
            path: Путь, начинающийся с `/`.
            params: Query-параметры.
            json: Тело запроса в JSON.
            files: Поля multipart-формы: имя поля → `(filename, content, content_type)`;
                нельзя сочетать с `json`.
            headers: Заголовки запроса.
            timeout: Таймаут на запрос.

        Returns:
            Разобранный JSON или `None`.

        Raises:
            ResponseDecodeError: тело 2xx не является JSON.
            ConfigurationError: некорректные параметры.
            TransportError: сетевая ошибка.
            ApiError: не-2xx ответ.
        """
        response = await self.request(
            method,
            path,
            params=params,
            json=json,
            files=files,
            headers=headers,
            timeout=timeout,
        )
        if response.status_code == 204 or not response.content:
            return None
        try:
            return response.json()
        except ValueError as exc:
            url = self._base_url + path
            raise ResponseDecodeError(
                f"Ответ не является JSON: {method.upper()} {mask_url(url)}",
                method=method.upper(),
                url=url,
            ) from exc

    async def aclose(self) -> None:
        """Закрыть собственный HTTP-клиент (внешний клиент не закрывается)."""
        if self._owns_client:
            await self._client.aclose()

    async def __aenter__(self) -> HttpTransport:
        """Войти в асинхронный контекст транспорта."""
        return self

    async def __aexit__(self, *exc: object) -> None:
        """Закрыть собственный клиент при выходе из контекста."""
        await self.aclose()

    def _create_client(self) -> httpx.AsyncClient:
        config = self._config
        timeout = httpx.Timeout(
            config.read_timeout,
            connect=config.connect_timeout,
            write=config.write_timeout,
            pool=config.pool_timeout,
        )
        verify: ssl.SSLContext | bool = True
        try:
            if config.ca_bundle is not None:
                verify = ssl.create_default_context(cafile=str(config.ca_bundle))
            return httpx.AsyncClient(
                base_url=self._base_url,
                timeout=timeout,
                verify=verify,
                proxy=config.proxy,
                trust_env=True,
                follow_redirects=False,
            )
        except (ssl.SSLError, OSError, ValueError) as exc:
            # Текст исходной ошибки не включается: он может содержать фрагменты proxy.
            raise ConfigurationError(
                "Не удалось настроить HTTP-клиент: проверьте ca_bundle и proxy"
            ) from exc

    def _validate_request_args(self, path: str, timeout: float | None) -> None:
        if not path.startswith("/"):
            raise ConfigurationError("path запроса должен начинаться с /")
        if timeout is not None and not timeout > 0:
            raise ConfigurationError("timeout должен быть положительным")

    async def _send_once(
        self,
        method: str,
        url: str,
        *,
        params: Mapping[str, str | int | bool] | None,
        json: Any,
        files: Mapping[str, tuple[str, bytes, str]] | None,
        headers: Mapping[str, str] | None,
        timeout: float | None,
    ) -> tuple[httpx.Response, int | None]:
        generation: int | None = None
        if self._auth is not None:
            # Сессия готовится до сборки запроса, чтобы cookie логина попали в него.
            generation = await self._auth.ensure_session(self._client)
        merged_headers = dict(self._default_headers)
        if headers is not None:
            merged_headers.update(headers)
        try:
            request = self._client.build_request(
                method,
                url,
                params=params,
                json=json,
                files=files,
                headers=merged_headers,
                timeout=timeout if timeout is not None else httpx.USE_CLIENT_DEFAULT,
            )
        except httpx.InvalidURL as exc:
            raise ConfigurationError(f"Некорректный URL запроса: {mask_url(url)}") from exc
        if self._auth is not None:
            self._auth.apply(request)
        logger.debug("HTTP %s %s", method, mask_url(str(request.url)))
        response = await self._client.send(request)
        return response, generation
