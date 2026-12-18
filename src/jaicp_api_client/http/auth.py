"""Объекты авторизации: базовый контракт, Bearer-токен и веб-сессия."""

from __future__ import annotations

import abc
import asyncio
from http.cookiejar import Cookie
from http.cookies import CookieError, SimpleCookie

import httpx

from jaicp_api_client.errors import (
    ConfigurationError,
    TransportError,
    api_error_from_response,
    mask_url,
)

# Методы, для которых веб-сессия требует заголовок x-xsrf-token.
_UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

# Имя cookie с XSRF-токеном — гипотеза со статусом «требует проверки»
# (см. docs/knowledge/platform.md).
_XSRF_COOKIE_NAME = "XSRF-TOKEN"
_XSRF_HEADER_NAME = "x-xsrf-token"

DEFAULT_LOGIN_PATH = "/api/accountsadmin/public/authorization/login"
DEFAULT_LOGOUT_PATH = "/api/accountsadmin/c/authorization/logout"


class Auth(abc.ABC):
    """Контракт авторизации, который вызывает транспорт."""

    @abc.abstractmethod
    async def ensure_session(self, client: httpx.AsyncClient) -> int | None:
        """Подготовить сессию до сборки запроса.

        Для веб-сессии выполняет ленивый вход и ставит cookie в jar клиента;
        для статичных заголовков ничего не делает.

        Args:
            client: HTTP-клиент транспорта.

        Returns:
            Номер поколения сессии или `None`, если сессия не ведётся.
        """

    @abc.abstractmethod
    def apply(self, request: httpx.Request) -> None:
        """Добавить заголовки авторизации к собранному запросу.

        Args:
            request: Подготовленный запрос.
        """

    async def refresh(self, client: httpx.AsyncClient, *, generation: int | None) -> bool:
        """Обновить сессию после ответа 401.

        Args:
            client: HTTP-клиент транспорта.
            generation: Поколение сессии, с которым был отправлен запрос.

        Returns:
            `True`, если запрос можно повторить один раз.
        """
        return False


class BearerAuth(Auth):
    """Bearer-токен unified API для публичного контура `/api/v1/*`."""

    def __init__(self, token: str) -> None:
        """Создать авторизацию по Bearer-токену.

        Args:
            token: Непустой токен unified API.

        Raises:
            ConfigurationError: токен пустой.
        """
        # Хвосты `\r` из Windows-файлов не должны попадать в заголовок.
        token = token.strip()
        if not token:
            raise ConfigurationError("Токен Bearer не может быть пустым")
        self._token = token

    def __repr__(self) -> str:
        # Токен не раскрывается даже в отладочном представлении.
        return "BearerAuth(token=***)"

    async def ensure_session(self, client: httpx.AsyncClient) -> int | None:
        """Ничего не делает: токен статичен и не требует сессии."""
        return None

    def apply(self, request: httpx.Request) -> None:
        """Добавить заголовок `Authorization: Bearer`."""
        request.headers["Authorization"] = f"Bearer {self._token}"


class WebSessionAuth(Auth):
    """Веб-сессия: логин по email/паролю, cookie jar и `x-xsrf-token` на изменяющих методах."""

    def __init__(
        self,
        email: str,
        password: str,
        *,
        login_path: str = DEFAULT_LOGIN_PATH,
        logout_path: str = DEFAULT_LOGOUT_PATH,
    ) -> None:
        """Создать веб-сессию.

        Args:
            email: Email тестовой или рабочей учётной записи; пробелы по краям обрезаются.
            password: Пароль учётной записи; пробелы и `\r` по краям обрезаются.
            login_path: Путь входа относительно базового URL контура.
            logout_path: Путь выхода относительно базового URL контура.

        Raises:
            ConfigurationError: пустые учётные данные или путь без ведущего `/`.
        """
        # Хвосты `\r` из Windows-файлов не должны попадать в тело логина.
        email = email.strip()
        password = password.strip()
        if not email or not password:
            raise ConfigurationError("Для входа нужны email и пароль")
        if not login_path.startswith("/") or not logout_path.startswith("/"):
            raise ConfigurationError("Пути входа и выхода должны начинаться с /")
        self._email = email
        self._password = password
        self._login_path = login_path
        self._logout_path = logout_path
        self._lock = asyncio.Lock()
        self._generation = 0
        self._session_generation: int | None = None
        self._xsrf_token: str | None = None

    def __repr__(self) -> str:
        # Учётные данные не раскрываются даже в отладочном представлении.
        return "WebSessionAuth(email=***, password=***)"

    @property
    def is_authenticated(self) -> bool:
        """Есть ли локально активная сессия (без проверки на сервере)."""
        return self._session_generation is not None

    async def ensure_session(self, client: httpx.AsyncClient) -> int:
        """Выполнить ленивый вход и обновить XSRF-токен из cookie текущего хоста.

        Args:
            client: HTTP-клиент с `base_url` контура.

        Returns:
            Номер поколения активной сессии.

        Raises:
            ConfigurationError: у клиента нет `base_url` или путь входа некорректен.
            TransportError: сетевая ошибка при входе.
            ApiError: сервер отклонил вход.
        """
        if self._session_generation is not None:
            # Токен мог смениться в jar после ответа сервера — читаем актуальный.
            self._xsrf_token = self._host_xsrf_token(client)
            return self._session_generation
        async with self._lock:
            if self._session_generation is None:
                await self._login(client)
            else:
                self._xsrf_token = self._host_xsrf_token(client)
            assert self._session_generation is not None
            return self._session_generation

    def apply(self, request: httpx.Request) -> None:
        """Добавить `x-xsrf-token` к изменяющим методам, если токен известен.

        Токен берётся из cookie, которую httpx уже положил в запрос: так учитывается
        фактический путь запроса, а не путь базового URL. Если cookie в запросе нет,
        используется значение, прочитанное при входе.
        """
        if request.method.upper() not in _UNSAFE_METHODS:
            return
        token = self._xsrf_from_request(request) or self._xsrf_token
        if token is not None:
            request.headers[_XSRF_HEADER_NAME] = token

    async def refresh(self, client: httpx.AsyncClient, *, generation: int | None) -> bool:
        """Перелогиниться после 401, если сессию ещё не обновил другой запрос.

        Args:
            client: HTTP-клиент транспорта.
            generation: Поколение сессии, с которым был отправлен запрос.

        Returns:
            `True`: исходный запрос можно повторить один раз.

        Raises:
            ConfigurationError: у клиента нет `base_url` или путь входа некорректен.
            TransportError: сетевая ошибка при входе.
            ApiError: сервер отклонил вход.
        """
        async with self._lock:
            # Если сессию уже обновил параллельный запрос — просто повторяем исходный.
            if (
                generation is not None
                and self._session_generation is not None
                and self._session_generation != generation
            ):
                self._xsrf_token = self._host_xsrf_token(client)
                return True
            self._session_generation = None
            self._xsrf_token = None
            await self._login(client)
            return True

    async def logout(self, client: httpx.AsyncClient) -> None:
        """Завершить сессию на сервере и очистить локальное состояние и cookie хоста.

        Args:
            client: HTTP-клиент транспорта с тем же `base_url`.

        Raises:
            ConfigurationError: у клиента не задан `base_url` или путь выхода некорректен.
            TransportError: сетевая ошибка при выходе.
            ApiError: сервер вернул не 2xx.
        """
        url = self._endpoint(client, self._logout_path)
        try:
            request = client.build_request("POST", url)
        except httpx.InvalidURL as exc:
            raise ConfigurationError("Некорректный URL выхода из веб-сессии") from exc
        xsrf = self._xsrf_from_request(request) or self._xsrf_token
        if xsrf is not None:
            request.headers[_XSRF_HEADER_NAME] = xsrf
        try:
            response = await client.send(request)
        except httpx.TransportError as exc:
            raise TransportError(
                f"Не удалось выйти из веб-сессии: POST {mask_url(str(url))}",
                method="POST",
                url=str(url),
            ) from exc
        finally:
            self._session_generation = None
            self._xsrf_token = None
            self._clear_host_cookies(client)
        if not response.is_success:
            raise api_error_from_response(response, method="POST")

    def _base_url(self, client: httpx.AsyncClient) -> httpx.URL:
        if not str(client.base_url):
            raise ConfigurationError("У HTTP-клиента не задан base_url")
        return client.base_url

    def _endpoint(self, client: httpx.AsyncClient, path: str) -> httpx.URL:
        try:
            return self._base_url(client).join(path)
        except httpx.InvalidURL as exc:
            raise ConfigurationError(f"Некорректный путь авторизации: {mask_url(path)}") from exc

    async def _login(self, client: httpx.AsyncClient) -> None:
        url = self._endpoint(client, self._login_path)
        try:
            response = await client.post(
                url,
                json={"email": self._email, "password": self._password},
            )
        except httpx.InvalidURL as exc:
            raise ConfigurationError(f"Некорректный URL входа: {mask_url(str(url))}") from exc
        except httpx.TransportError as exc:
            raise TransportError(
                f"Не удалось выполнить вход: POST {mask_url(str(url))}",
                method="POST",
                url=str(url),
            ) from exc
        if not response.is_success:
            raise api_error_from_response(response, method="POST")
        # Сначала читаем токен, и только потом фиксируем состояние сессии.
        xsrf_token = self._host_xsrf_token(client)
        self._generation += 1
        self._session_generation = self._generation
        self._xsrf_token = xsrf_token

    def _host_xsrf_token(self, client: httpx.AsyncClient) -> str | None:
        """Найти XSRF-токен текущего хоста для пути входа.

        Учитываются только cookie, применимые к пути входа; при нескольких
        кандидатах выбирается cookie с самым длинным совпадающим `Path`.
        """
        host = client.base_url.host
        if not host:
            return None
        best: tuple[int, str] | None = None
        for cookie in client.cookies.jar:
            if cookie.name != _XSRF_COOKIE_NAME:
                continue
            if not self._cookie_matches_host(cookie, host):
                continue
            cookie_path = cookie.path or "/"
            value = cookie.value
            if value is None:
                continue
            if cookie_path != "/" and not self._login_path.startswith(cookie_path):
                continue
            if best is None or len(cookie_path) > best[0]:
                best = (len(cookie_path), value)
        return best[1] if best is not None else None

    @staticmethod
    def _xsrf_from_request(request: httpx.Request) -> str | None:
        """Извлечь XSRF-токен из cookie, уже приложенной httpx к запросу."""
        raw = request.headers.get("cookie")
        if not raw:
            return None
        parsed = SimpleCookie()
        try:
            parsed.load(raw)
        except CookieError:
            return None
        morsel = parsed.get(_XSRF_COOKIE_NAME)
        return morsel.value if morsel is not None else None

    @staticmethod
    def _clear_host_cookies(client: httpx.AsyncClient) -> None:
        host = client.base_url.host
        if not host:
            return
        for cookie in list(client.cookies.jar):
            if WebSessionAuth._cookie_matches_host(cookie, host):
                client.cookies.jar.clear(cookie.domain, cookie.path, cookie.name)

    @staticmethod
    def _cookie_matches_host(cookie: Cookie, host: str) -> bool:
        domain = cookie.domain.lstrip(".").lower()
        host_lower = host.lower()
        return host_lower == domain or host_lower.endswith(f".{domain}")
