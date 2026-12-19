"""Публикация и диалог тестового чат-виджета через недокументированный веб-API.

Эндпоинт `/restapi/botconfig/testwidget/{projectId}/publish` и протокол
`messaging-api` не входят в публичную документацию и могут меняться между
сборками.
"""

from __future__ import annotations

import asyncio
import math
import re
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import NoReturn
from urllib.parse import quote, urlsplit

from jaicp_api_client.errors import (
    ConfigurationError,
    DeploySyntaxError,
    DeployTestsFailedError,
    ModelDecodeError,
    ResponseDecodeError,
    ServerError,
    TestWidgetTimeoutError,
)
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.base import parse_into
from jaicp_api_client.services.deploy import (
    parse_deploy_syntax_issues,
    parse_deploy_test_errors,
)
from jaicp_api_client.validation import (
    validate_path_segment,
    validate_test_widget_script_url,
)
from jaicp_api_client.web.account import AccountResolver
from jaicp_api_client.web.models import TestWidget, TestWidgetMessage

_PUBLISH_PATH = "/restapi/botconfig/testwidget/{segment}/publish"
_SCRIPT_SRC_RE = re.compile(r'<script[^>]*\ssrc="([^"]+)"[^>]*></script>')
_CHAT_CONTENT_TYPE = "application/json;charset=UTF-8"
_NON_MESSAGE_KEYS = frozenset({"state", "empty", "heartbeat", "history", "uploadError"})
_RECEIVE_PAUSE = 0.25

# Безопасные символы пути httpx: нормализованный токен совпадает с тем, что
# транспорт отправит в URL и увидит при маскировке в ошибках.
_WIDGET_PATH_SAFE = "".join(
    chr(code)
    for code in range(0x20, 0x7F)
    if code not in (0x20, 0x22, 0x23, 0x3C, 0x3E, 0x3F, 0x60, 0x7B, 0x7D)
)


def _validate_timeout(timeout: object) -> float:
    """Проверить общий таймаут ожидания ответа тестового виджета.

    Args:
        timeout: положительное конечное число секунд (`int` или `float`, не `bool`).

    Returns:
        Таймаут в секундах как `float`.

    Raises:
        ConfigurationError: значение не является положительным конечным числом.
    """
    if isinstance(timeout, bool) or not isinstance(timeout, int | float) or timeout <= 0:
        raise ConfigurationError("timeout: ожидается положительное конечное число")
    try:
        value = float(timeout)
    except OverflowError:
        raise ConfigurationError("timeout: ожидается положительное конечное число") from None
    if not math.isfinite(value):
        raise ConfigurationError("timeout: ожидается положительное конечное число")
    return value


def _parse_widget_script_url(widget: TestWidget | str) -> tuple[str, str]:
    """Разобрать виджет на базовый адрес чата и токен.

    Args:
        widget: модель `TestWidget` или строка URL скрипта виджета.

    Returns:
        Пара `(widget_base, token)`, где `widget_base` — схема, хост и префикс
        пути до `/chatwidget/{token}/justwidget.js` без завершающего `/`.

    Raises:
        ConfigurationError: передан не `TestWidget` и не строка либо URL недопустим.
    """
    if isinstance(widget, TestWidget):
        url = widget.script_url
    elif isinstance(widget, str):
        url = validate_test_widget_script_url(widget)
    else:
        raise ConfigurationError("widget: ожидается TestWidget или строка URL")
    parts = urlsplit(url)
    segments = parts.path.split("/")[1:]
    token = quote(segments[-2], safe=_WIDGET_PATH_SAFE)
    prefix = "/".join(segments[:-3])
    base_path = f"/{prefix}" if prefix else ""
    widget_base = f"{parts.scheme}://{parts.netloc}{base_path}"
    return widget_base, token


class TestWidgetService:
    """Публикация тестового виджета и открытие сессии тестового чата.

    Внимание: публикация запускает проверку проекта и может выполнять
    автотесты, не создавая основной публичный канал.
    """

    # Имя начинается с Test, но это сервис, а не тест pytest.
    __test__ = False

    def __init__(
        self,
        transport: HttpTransport,
        account: AccountResolver,
        *,
        chat_transport_factory: Callable[[str, Sequence[str]], HttpTransport] | None = None,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        # `asyncio.Timeout` входит в контекст со значением `Timeout`, поэтому
        # тип контекста — `[object]`, а не `[None]`.
        timeout: Callable[[float], AbstractAsyncContextManager[object]] = asyncio.timeout,
    ) -> None:
        """Создать сервис поверх транспорта веб-контура.

        Args:
            transport: транспорт контура `web`.
            account: резолвер `accountId` текущей сессии.
            chat_transport_factory: фабрика транспорта для хоста виджета;
                по умолчанию используется изолированный транспорт `derive`.
            monotonic: монотонные часы для контроля таймаута ожидания ответа.
            sleep: функция паузы между запросами (инжектируется в тестах).
            timeout: фабрика асинхронного таймаута (инжектируется в тестах).
        """
        self._transport = transport
        self._account = account
        self._chat_transport_factory = chat_transport_factory
        self._monotonic = monotonic
        self._sleep = sleep
        self._timeout = timeout

    async def publish(
        self,
        project_short_name: str,
        *,
        skip_tests: bool = False,
        force_deploy: bool = False,
    ) -> TestWidget:
        """Опубликовать проект в тестовом чат-виджете.

        Внимание: метод изменяет тестовый виджет и может запускать автотесты
        проекта; основной публичный канал не создаётся.

        Args:
            project_short_name: short name проекта.
            skip_tests: пропустить автотесты при публикации.
            force_deploy: принудительно выполнить публикацию.

        Returns:
            Ссылка на скрипт опубликованного тестового виджета.

        Raises:
            ConfigurationError: недопустимое имя проекта или не-`bool` флаги.
            ResponseDecodeError: ответ `200` не содержит тега скрипта с `src`.
            ModelDecodeError: найденный URL скрипта недопустим.
            DeployTestsFailedError: публикация завершилась провалом автотестов.
            DeploySyntaxError: публикация завершилась ошибкой синтаксиса.
            ApiError: иная ошибка платформы.
            TransportError: сетевая ошибка.
        """
        if not isinstance(project_short_name, str):
            raise ConfigurationError("project_short_name: ожидается строка")
        segment = validate_path_segment(project_short_name, "project_short_name")
        if not isinstance(skip_tests, bool):
            raise ConfigurationError("skip_tests: ожидается логическое значение")
        if not isinstance(force_deploy, bool):
            raise ConfigurationError("force_deploy: ожидается логическое значение")

        url = _PUBLISH_PATH.format(segment=segment)
        params = {
            "forceDeploy": "true" if force_deploy else "false",
            "skipTests": "true" if skip_tests else "false",
        }
        try:
            response = await self._transport.request("POST", url, params=params)
        except ServerError as exc:
            self._raise_publish_error(exc)

        match = _SCRIPT_SRC_RE.search(response.text)
        if match is None:
            raise ResponseDecodeError(
                "Ответ публикации тестового виджета не содержит URL скрипта",
                method="POST",
                url=url,
            )
        return parse_into(TestWidget, {"scriptUrl": match.group(1)})

    @asynccontextmanager
    async def open_chat(self, widget: TestWidget | str) -> AsyncIterator[TestWidgetChat]:
        """Открыть новую сессию тестового чата для виджета.

        Args:
            widget: модель `TestWidget` или строка URL скрипта виджета.

        Yields:
            Чат с новыми UUID `sid`/`uid`/`cid`; транспорт чата закрывается
            при выходе из контекста.

        Raises:
            ConfigurationError: недопустимый `widget`.
            ModelDecodeError: `check-authorized` не содержит `accountId`.
            ApiError: ошибка платформы.
            TransportError: сетевая ошибка.
        """
        widget_base, chat_token = _parse_widget_script_url(widget)
        account_id = await self._account.resolve()
        if self._chat_transport_factory is None:
            chat_transport = self._transport.derive(
                base_url=widget_base,
                auth=None,
                sensitive_url_values=(chat_token,),
            )
        else:
            chat_transport = self._chat_transport_factory(widget_base, (chat_token,))
        chat = TestWidgetChat(
            chat_transport,
            account_id=account_id,
            token=chat_token,
            sid=str(uuid.uuid4()),
            uid=str(uuid.uuid4()),
            cid=str(uuid.uuid4()),
            monotonic=self._monotonic,
            sleep=self._sleep,
            timeout=self._timeout,
        )
        try:
            yield chat
        finally:
            await chat.aclose()

    @staticmethod
    def _raise_publish_error(exc: ServerError) -> NoReturn:
        """Классифицировать `500` публикации по проверенным маркерам R4."""
        body = exc.body or ""
        if "Error in test-case '" in body or "FAILED." in body:
            raise DeployTestsFailedError(
                "Публикация тестового виджета завершилась провалом автотестов",
                output=exc.body,
                test_errors=parse_deploy_test_errors(body),
            ) from None
        if "DEPLOY FAILED!" in body:
            raise DeploySyntaxError(
                "Публикация тестового виджета завершилась ошибкой синтаксиса",
                output=exc.body,
                issues=parse_deploy_syntax_issues(body),
            ) from None
        raise exc


class TestWidgetChat:
    """Диалог с ботом через тестовый чат-виджет (`messaging-api`)."""

    # Имя начинается с Test, но это чат, а не тест pytest.
    __test__ = False

    def __init__(
        self,
        transport: HttpTransport,
        *,
        account_id: int,
        token: str,
        sid: str,
        uid: str,
        cid: str,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        # `asyncio.Timeout` входит в контекст со значением `Timeout`, поэтому
        # тип контекста — `[object]`, а не `[None]`.
        timeout: Callable[[float], AbstractAsyncContextManager[object]] = asyncio.timeout,
    ) -> None:
        """Создать чат поверх производного транспорта хоста виджета.

        Args:
            transport: транспорт чата (обычно создан изоляцией `derive`).
            account_id: идентификатор аккаунта текущей веб-сессии.
            token: токен виджета из URL скрипта.
            sid: идентификатор сессии диалога.
            uid: идентификатор пользователя.
            cid: идентификатор соединения.
            monotonic: монотонные часы для контроля таймаута ожидания ответа.
            sleep: функция паузы между запросами (инжектируется в тестах).
            timeout: фабрика асинхронного таймаута (инжектируется в тестах).
        """
        self._transport = transport
        self._path = f"/messaging-api/{account_id}/chatwidget/{token}/"
        self._sid = sid
        self._uid = uid
        self._cid = cid
        self._monotonic = monotonic
        self._sleep = sleep
        self._timeout = timeout
        self._closed = False

    async def start(self) -> None:
        """Отправить скрытое сообщение `/start` для инициализации сценария."""
        await self._request_message({"textRequest": {"text": "/start", "hiddenMessage": "true"}})

    async def send(self, text: str) -> None:
        """Отправить текстовое сообщение пользователя.

        Ответ `200` с пустым телом не разбирается.

        Args:
            text: непустой текст сообщения.

        Raises:
            ConfigurationError: текст не строка или пустой/пробельный.
            TransportError: сетевая ошибка.
            ApiError: ошибка платформы.
        """
        if not isinstance(text, str) or not text.strip():
            raise ConfigurationError("text: ожидается непустая строка")
        await self._request_message({"textRequest": {"text": text}})

    async def receive(self, *, timeout: float = 60.0) -> TestWidgetMessage:
        """Дождаться первого текстового ответа бота.

        Служебные конверты `state`, `empty`, `heartbeat`, `history` и
        `uploadError` пропускаются с короткой паузой до следующего запроса.

        Args:
            timeout: общий таймаут ожидания ответа, секунды (> 0, конечное число).

        Returns:
            Первое сообщение бота из конверта `text`.

        Raises:
            ConfigurationError: недопустимый `timeout`.
            TestWidgetTimeoutError: истёк общий таймаут ожидания ответа.
            ModelDecodeError: ответ не объект, неизвестный конверт или неверная
                форма `text`.
            ResponseDecodeError: тело ответа не является JSON.
            TransportError: сетевая ошибка.
            ApiError: ошибка платформы.
        """
        timeout_value = _validate_timeout(timeout)
        deadline = self._monotonic() + timeout_value
        while True:
            remaining = deadline - self._monotonic()
            if remaining <= 0:
                raise TestWidgetTimeoutError(
                    "Таймаут ожидания ответа тестового виджета",
                    timeout=timeout_value,
                )
            try:
                data = await self._receive_once(remaining)
            except TimeoutError:
                raise TestWidgetTimeoutError(
                    "Таймаут ожидания ответа тестового виджета",
                    timeout=timeout_value,
                ) from None
            message = self._parse_receive_response(data)
            if message is not None:
                return message
            remaining = deadline - self._monotonic()
            if remaining <= 0:
                raise TestWidgetTimeoutError(
                    "Таймаут ожидания ответа тестового виджета",
                    timeout=timeout_value,
                )
            await self._sleep(min(_RECEIVE_PAUSE, remaining))

    async def ask(self, text: str, *, timeout: float = 60.0) -> TestWidgetMessage:
        """Отправить сообщение и дождаться первого текстового ответа бота.

        Аргументы проверяются до отправки первого запроса.

        Args:
            text: непустой текст сообщения.
            timeout: общий таймаут ожидания ответа, секунды (> 0, конечное число).

        Returns:
            Первое сообщение бота из конверта `text`.

        Raises:
            ConfigurationError: текст не строка или пустой/пробельный либо
                недопустимый `timeout`.
            TestWidgetTimeoutError: истёк общий таймаут ожидания ответа.
            ModelDecodeError: ответ не объект, неизвестный конверт или неверная
                форма `text`.
            ResponseDecodeError: тело ответа не является JSON.
            TransportError: сетевая ошибка.
            ApiError: ошибка платформы.
        """
        if not isinstance(text, str) or not text.strip():
            raise ConfigurationError("text: ожидается непустая строка")
        timeout_value = _validate_timeout(timeout)
        await self.send(text)
        return await self.receive(timeout=timeout_value)

    async def _receive_once(self, remaining: float) -> object:
        """Отправить один `GET` long polling в рамках оставшегося таймаута."""
        async with self._timeout(remaining):
            return await self._transport.request_json(
                "GET",
                self._path,
                params=self._params(),
                headers={"Content-Type": _CHAT_CONTENT_TYPE},
                timeout=self._transport.timeout_with_read(remaining + 5.0),
            )

    @staticmethod
    def _parse_receive_response(data: object) -> TestWidgetMessage | None:
        """Разобрать конверт ответа: вернуть сообщение или `None` для служебного."""
        if not isinstance(data, dict):
            # Передаём значение в parse_into: ошибка не раскрывает содержимое.
            return parse_into(TestWidgetMessage, data)
        if "text" in data:
            return parse_into(TestWidgetMessage, data["text"])
        if any(key in data for key in _NON_MESSAGE_KEYS):
            return None
        raise ModelDecodeError(
            "Ответ тестового виджета не соответствует известному конверту",
            model="TestWidgetMessage",
        )

    def _params(self) -> dict[str, str | int]:
        """Собрать общие query-параметры запросов чата."""
        return {
            "sid": self._sid,
            "cid": self._cid,
            "uid": self._uid,
            "tms": int(time.time() * 1000),
        }

    async def _request_message(self, message: dict[str, object]) -> None:
        """Отправить `POST` с сообщением и общими параметрами виджета."""
        payload = {
            "message": message,
            "JustWidgetRawParams": {"resetSession": False},
        }
        await self._transport.request(
            "POST",
            self._path,
            params=self._params(),
            json=payload,
            headers={"Content-Type": _CHAT_CONTENT_TYPE},
        )

    async def aclose(self) -> None:
        """Идемпотентно закрыть транспорт чата."""
        if self._closed:
            return
        self._closed = True
        await self._transport.aclose()

    async def __aenter__(self) -> TestWidgetChat:
        """Войти в асинхронный контекст чата."""
        return self

    async def __aexit__(self, *exc: object) -> None:
        """Закрыть транспорт чата при выходе из контекста."""
        await self.aclose()
