"""Сервис серверных логов проекта (недокументированные endpoints serverLogs)."""

from __future__ import annotations

import asyncio
import math
import time
from collections import deque
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager

from jaicp_api_client.errors import ConfigurationError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.base import parse_into
from jaicp_api_client.validation import validate_log_stream_path
from jaicp_api_client.web.models import ServerLogBatch, ServerLogEntry, ServerLogStream

_WATCH_PATH = "/restapi/serverLogs/watch"


class ServerLogsService:
    """Запуск потока серверных логов проекта через веб-контур.

    Endpoint `/restapi/serverLogs/*` недокументирован и может измениться.
    Серверного закрытия потока нет: клиент только прекращает опрос.
    """

    def __init__(
        self,
        transport: HttpTransport,
        *,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        # `asyncio.Timeout` входит в контекст со значением `Timeout`, поэтому
        # тип контекста — `[object]`, а не `[None]`.
        timeout: Callable[[float], AbstractAsyncContextManager[object]] = asyncio.timeout,
    ) -> None:
        """Создать сервис поверх транспорта веб-контура.

        Args:
            transport: транспорт контура `web`.
            monotonic: монотонные часы для контроля простоя итератора.
            sleep: функция паузы между опросами (инжектируется в тестах).
            timeout: фабрика асинхронного таймаута (инжектируется в тестах).
        """
        self._transport = transport
        self._monotonic = monotonic
        self._sleep = sleep
        self._timeout = timeout

    async def watch(self, project_short_name: str) -> ServerLogStream:
        """Запустить новый поток серверных логов проекта.

        Каждый вызов создаёт новый поток; первый опрос может вернуть уже
        накопленный сервером буфер записей.

        Args:
            project_short_name: short name проекта.

        Returns:
            Параметры потока с относительным путём `log_stream_url`.

        Raises:
            ConfigurationError: `project_short_name` не строка или пустой.
            ResponseDecodeError: ответ не является JSON.
            ModelDecodeError: ответ не соответствует модели `ServerLogStream`.
            ApiError: ошибка платформы.
        """
        if not isinstance(project_short_name, str) or not project_short_name.strip():
            raise ConfigurationError("project_short_name: значение не может быть пустым")
        data = await self._transport.request_json(
            "GET",
            _WATCH_PATH,
            params={"projectId": project_short_name},
        )
        return parse_into(ServerLogStream, data)

    def iter_logs(
        self,
        stream: ServerLogStream | str,
        *,
        idle_timeout: float = 60.0,
    ) -> ServerLogIterator:
        """Создать асинхронный итератор записей потока серверных логов.

        Аргументы проверяются синхронно до отправки запросов. Итератор
        продолжает чтение с серверного курсора потока и штатно завершается,
        если новых записей нет дольше `idle_timeout`.

        Args:
            stream: объект потока из `watch()` или сохранённый относительный
                путь `log_stream_url`.
            idle_timeout: допустимый простой без новых записей, секунды.

        Returns:
            Асинхронный итератор записей потока.

        Raises:
            ConfigurationError: недопустимый `stream` или `idle_timeout`.
        """
        if isinstance(stream, ServerLogStream):
            stream_url = validate_log_stream_path(stream.log_stream_url)
        elif isinstance(stream, str):
            stream_url = validate_log_stream_path(stream)
        else:
            raise ConfigurationError(
                "stream: ожидается ServerLogStream или относительный путь потока логов"
            )
        if (
            isinstance(idle_timeout, bool)
            or not isinstance(idle_timeout, int | float)
            or idle_timeout <= 0
        ):
            raise ConfigurationError("idle_timeout: ожидается положительное конечное число")
        try:
            idle_timeout_value = float(idle_timeout)
        except OverflowError:
            raise ConfigurationError(
                "idle_timeout: ожидается положительное конечное число"
            ) from None
        if not math.isfinite(idle_timeout_value):
            raise ConfigurationError("idle_timeout: ожидается положительное конечное число")
        return ServerLogIterator(
            transport=self._transport,
            stream_url=stream_url,
            idle_timeout=idle_timeout_value,
            monotonic=self._monotonic,
            sleep=self._sleep,
            timeout=self._timeout,
        )


class ServerLogIterator:
    """Асинхронный итератор записей серверного потока логов.

    Опрашивает путь потока, отдаёт записи в порядке сервера и штатно
    завершается после простоя `idle_timeout` без новых записей.
    """

    def __init__(
        self,
        *,
        transport: HttpTransport,
        stream_url: str,
        idle_timeout: float,
        monotonic: Callable[[], float],
        sleep: Callable[[float], Awaitable[None]],
        timeout: Callable[[float], AbstractAsyncContextManager[object]],
    ) -> None:
        """Создать итератор для проверенного пути потока логов."""
        self._transport = transport
        self._stream_url = stream_url
        self._idle_timeout = idle_timeout
        self._monotonic = monotonic
        self._sleep = sleep
        self._timeout = timeout
        self._buffer: deque[ServerLogEntry] = deque()
        self._deadline: float | None = None
        self._closed = False
        self._pending: asyncio.Task[object] | None = None

    def __aiter__(self) -> ServerLogIterator:
        """Вернуть сам итератор."""
        return self

    async def __aenter__(self) -> ServerLogIterator:
        """Войти в асинхронный контекстный менеджер и вернуть итератор."""
        return self

    async def __aexit__(self, *exc: object) -> None:
        """Закрыть итератор при выходе из `async with`, в том числе по ошибке."""
        await self.aclose()

    async def aclose(self) -> None:
        """Закрыть итератор, очистить буфер и отменить активный запрос.

        Идемпотентно; новых запросов не отправляет. Серверного закрытия потока
        нет, поэтому незаписанные в буфере записи теряются: серверный курсор уже
        сдвинут на всю полученную пачку.
        """
        self._closed = True
        self._buffer.clear()
        task = self._pending
        if task is None:
            return
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        if self._pending is task:
            self._pending = None

    async def _request(self, remaining: float) -> object:
        """Выполнить один long-poll запрос потока в рамках таймаута простоя."""
        async with self._timeout(remaining):
            return await self._transport.request_json(
                "GET",
                self._stream_url,
                timeout=self._transport.timeout_with_read(remaining + 5.0),
            )

    async def _fetch(self, remaining: float) -> object:
        """Выполнить запрос во внутренней задаче и дождаться её результата.

        Внутренняя задача позволяет `aclose()` из другой задачи отменить только
        запрос, не отменяя задачу вызывающего кода. При закрытии итератора
        отмена запроса превращается в `StopAsyncIteration`; внешняя отмена
        задачи вызывающего кода пробрасывается как `CancelledError`.
        """
        task = asyncio.create_task(self._request(remaining))
        self._pending = task
        try:
            data = await task
        except asyncio.CancelledError:
            if self._closed:
                raise StopAsyncIteration from None
            raise
        except Exception:
            if self._closed:
                raise StopAsyncIteration from None
            raise
        finally:
            if self._pending is task:
                self._pending = None
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        return data

    async def __anext__(self) -> ServerLogEntry:
        """Вернуть следующую запись потока или завершить итерацию по простою.

        Raises:
            StopAsyncIteration: итератор завершён по простою или закрыт.
            ModelDecodeError: ответ потока не соответствует `ServerLogBatch`.
            TransportError: сетевая ошибка при опросе.
            ApiError: HTTP-ошибка платформы.
        """
        if self._closed:
            raise StopAsyncIteration
        if self._buffer:
            return self._buffer.popleft()

        while True:
            if self._closed:
                raise StopAsyncIteration
            if self._deadline is None:
                self._deadline = self._monotonic() + self._idle_timeout
            remaining = self._deadline - self._monotonic()
            if remaining <= 0:
                await self.aclose()
                raise StopAsyncIteration
            try:
                data = await self._fetch(remaining)
            except TimeoutError:
                await self.aclose()
                raise StopAsyncIteration from None
            if self._closed:
                raise StopAsyncIteration

            batch = parse_into(ServerLogBatch, data)
            entries = [*batch.common_logs, *batch.new_runtime_logs]
            if entries:
                self._buffer.extend(entries)
                self._deadline = None
                return self._buffer.popleft()

            remaining = self._deadline - self._monotonic()
            if remaining <= 0:
                await self.aclose()
                raise StopAsyncIteration
            await self._sleep(min(1.0, remaining))
