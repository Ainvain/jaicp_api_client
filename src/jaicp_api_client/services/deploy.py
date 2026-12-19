"""Сервис публикации бота в канал через Channel API и Async API."""

from __future__ import annotations

import asyncio
import math
import re
import time
from collections.abc import Awaitable, Callable

from jaicp_api_client.errors import (
    ConfigurationError,
    DeployPlatformError,
    DeploySyntaxError,
    DeployTestsFailedError,
    DeployTimeoutError,
    ResponseDecodeError,
)
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.base import parse_into
from jaicp_api_client.models.deploy import (
    AsyncEvent,
    DeployHandle,
    DeploymentResult,
    DeployRequest,
    DeploySyntaxIssue,
    DeployTestError,
)
from jaicp_api_client.services.async_events import AsyncEventService

_DEPLOY_PATH = "/api/v1/async/bot-channels/deploy"
_REQUEST_ID_HEADER = "Z-Request-id"
_SYNTAX_LINE_RE = re.compile(r"^(?P<file>.+?):(?P<line>\d+):(?P<column>\d+)\s+(?P<message>.+)$")
_TEST_CASE_RE = re.compile(
    r"^\s*Error in test-case '(?P<test_case>.*?)' at line (?P<line>\d+):\s*(?P<message>.*)$"
)


def _require_non_empty(value: str, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigurationError(f"{field}: значение не может быть пустым")
    return value


class DeployService:
    """Запуск публикации бота в канал и ожидание результата."""

    def __init__(
        self,
        transport: HttpTransport,
        *,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        """Создать сервис поверх транспорта публичного контура.

        Args:
            transport: транспорт контура `public`.
            sleep: Функция задержки между опросами (инжектируется в тестах).
            monotonic: Монотонные часы для контроля таймаута.
        """
        self._transport = transport
        self._events = AsyncEventService(transport)
        self._sleep = sleep
        self._monotonic = monotonic

    async def deploy(self, request: DeployRequest) -> DeployHandle:
        """Запустить асинхронную публикацию в канал.

        Args:
            request: Параметры публикации; обязательны `project_short_name` и
                `bot_id`.

        Returns:
            Идентификатор асинхронного запроса для `wait_for_deploy`.

        Raises:
            ConfigurationError: пустые `project_short_name` или `bot_id`.
            ResponseDecodeError: в ответе нет заголовка `Z-Request-id`.
            ApiError: ошибка платформы.
        """
        _require_non_empty(request.project_short_name, "project_short_name")
        _require_non_empty(request.bot_id, "bot_id")
        response = await self._transport.request(
            "POST",
            _DEPLOY_PATH,
            json=request.model_dump(by_alias=True),
        )
        request_id = response.headers.get(_REQUEST_ID_HEADER, "").strip()
        if not request_id:
            raise ResponseDecodeError(
                "Ответ запуска публикации не содержит Z-Request-id",
                method="POST",
                url=_DEPLOY_PATH,
            )
        return DeployHandle(request_id=request_id)

    async def wait_for_deploy(
        self,
        request_id: str,
        *,
        timeout: float = 300.0,
        poll_interval: float = 1.0,
    ) -> DeploymentResult:
        """Дождаться завершения публикации опросом Async API.

        Использует long polling `GET /api/v1/async/events` (`timeout >= 1`,
        так как `timeout=0` не отдаёт события) с инжектируемыми `sleep`/`monotonic`.

        Args:
            request_id: Идентификатор запроса из `deploy`.
            timeout: Максимальное время ожидания в секундах, больше 0.
            poll_interval: Пауза между опросами в секундах, больше 0.

        Returns:
            Результат успешной публикации (`status == "ok"`).

        Raises:
            ConfigurationError: неверный `request_id` или таймауты.
            DeploySyntaxError: синтаксическая ошибка публикации.
            DeployTestsFailedError: провал автотестов.
            DeployPlatformError: ошибка платформы или неизвестный статус.
            DeployTimeoutError: истёк `timeout`.
            ModelDecodeError: payload не соответствует модели результата.
        """
        _require_non_empty(request_id, "request_id")
        _validate_positive_seconds(timeout, "timeout")
        _validate_positive_seconds(poll_interval, "poll_interval")
        deadline = self._monotonic() + float(timeout)
        while True:
            remaining = deadline - self._monotonic()
            long_poll = max(1, math.ceil(min(poll_interval, max(remaining, 0.0))))
            started = self._monotonic()
            events = await self._events.get_events(request_id=request_id, timeout=long_poll)
            event = next((item for item in events if item.request_id == request_id), None)
            if event is not None:
                return self._classify_event(request_id, event)
            now = self._monotonic()
            remaining = deadline - now
            if remaining <= 0:
                raise DeployTimeoutError(
                    "Не дождались завершения публикации за отведённое время",
                    request_id=request_id,
                    timeout=timeout,
                )
            pause = min(max(0.0, poll_interval - (now - started)), remaining)
            if pause > 0:
                await self._sleep(pause)

    def _classify_event(self, request_id: str, event: AsyncEvent) -> DeploymentResult:
        if not event.is_ok or event.error is not None:
            error_code, error_message = _error_fields(event.error)
            raise DeployPlatformError(
                "Платформа вернула ошибку асинхронной публикации",
                request_id=request_id,
                error_code=error_code,
                error_message=error_message,
            )
        if not isinstance(event.payload, dict):
            raise DeployPlatformError(
                "Асинхронный ответ публикации не содержит payload",
                request_id=request_id,
            )
        result = parse_into(DeploymentResult, event.payload)
        if result.status == "ok":
            return result
        if result.status == "deployFailed":
            raise DeploySyntaxError(
                "Публикация завершилась ошибкой синтаксиса",
                request_id=request_id,
                task_id=result.task_id,
                output=result.output,
                issues=parse_deploy_syntax_issues(result.output or ""),
            )
        if result.status == "testFailed":
            raise DeployTestsFailedError(
                "Публикация завершилась провалом автотестов",
                request_id=request_id,
                task_id=result.task_id,
                output=result.output,
                test_errors=parse_deploy_test_errors(result.output or ""),
            )
        raise DeployPlatformError(
            "Неизвестный статус публикации",
            request_id=request_id,
            task_id=result.task_id,
            status=result.status,
            output=result.output,
        )


def _validate_positive_seconds(value: float, field: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int | float) or not value > 0:
        raise ConfigurationError(f"{field}: значение должно быть положительным")


def _error_fields(error: dict[str, object] | str | None) -> tuple[str | None, str | None]:
    if isinstance(error, dict):
        code = error.get("error")
        message = error.get("message")
        return (
            code if isinstance(code, str) else None,
            message if isinstance(message, str) else None,
        )
    if isinstance(error, str):
        return None, error or None
    return None, None


def parse_deploy_syntax_issues(output: str) -> list[DeploySyntaxIssue]:
    """Разобрать строки `file:line:column message` из `output` публикации."""
    issues: list[DeploySyntaxIssue] = []
    seen: set[tuple[str, int, int, str]] = set()
    for line in output.splitlines():
        match = _SYNTAX_LINE_RE.match(line.strip())
        if match is None:
            continue
        key = (
            match.group("file"),
            int(match.group("line")),
            int(match.group("column")),
            match.group("message"),
        )
        if key in seen:
            continue
        seen.add(key)
        issues.append(
            DeploySyntaxIssue(
                file=key[0],
                line=key[1],
                column=key[2],
                message=key[3],
            )
        )
    return issues


def parse_deploy_test_errors(output: str) -> list[DeployTestError]:
    """Разобрать ошибки автотестов из `output` публикации."""
    errors: list[DeployTestError] = []
    seen: set[tuple[str | None, str, int | None, str]] = set()
    current_file: str | None = None
    for line in output.splitlines():
        match = _TEST_CASE_RE.match(line)
        if match is not None:
            key = (
                current_file,
                match.group("test_case"),
                int(match.group("line")),
                match.group("message").strip(),
            )
            if key not in seen:
                seen.add(key)
                errors.append(
                    DeployTestError(
                        file=key[0],
                        test_case=key[1],
                        line=key[2],
                        message=key[3],
                    )
                )
            continue
        stripped = line.strip()
        if stripped.endswith("->"):
            file_name = stripped[:-2].strip()
            current_file = file_name or None
    return errors
