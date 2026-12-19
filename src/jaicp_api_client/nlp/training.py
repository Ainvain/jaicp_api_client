"""Сервис обучения классификатора NLP Direct API."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable

from jaicp_api_client.errors import ConfigurationError, NlpTrainingError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.base import parse_into
from jaicp_api_client.nlp.models import TrainingStatus


class TrainingService:
    """Запуск обучения, статус и ожидание готовности модели."""

    def __init__(
        self,
        transport: HttpTransport,
        *,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        """Создать сервис поверх транспорта NLP Direct API.

        Args:
            transport: Транспорт с базовым URL, содержащим токен.
            sleep: Функция задержки между опросами (инжектируется в тестах).
            monotonic: Монотонные часы для контроля таймаута.
        """
        self._transport = transport
        self._sleep = sleep
        self._monotonic = monotonic

    async def train(self, *, incremental: bool = True) -> None:
        """Запустить обучение модели.

        Метод только запускает обучение и не ждёт результата; для ожидания
        используйте `wait_for_training`.

        Args:
            incremental: Дообучить модель на изменениях.
        """
        await self._transport.request_json(
            "POST",
            "/nlu/train",
            params={"incremental": "true" if incremental else "false"},
        )

    async def status(self) -> TrainingStatus:
        """Получить текущий статус обучения.

        Returns:
            Статус обучения с временами в UTC.
        """
        data = await self._transport.request_json("GET", "/nlu/status")
        return parse_into(TrainingStatus, data)

    async def wait_for_training(
        self,
        *,
        timeout: float = 60.0,
        poll_interval: float = 1.0,
    ) -> TrainingStatus:
        """Дождаться завершения обучения опросом статуса.

        Первый опрос выполняется сразу. Статусы `READY` и `NONE` завершают
        ожидание, `FAILED` поднимает `NlpTrainingError` с `timed_out=False`.
        По истечении `timeout` поднимается `NlpTrainingError` с `timed_out=True`.

        Args:
            timeout: Максимальное время ожидания в секундах, больше 0.
            poll_interval: Пауза между опросами в секундах, больше 0.

        Returns:
            Терминальный статус обучения (`READY` или `NONE`).

        Raises:
            ConfigurationError: `timeout` или `poll_interval` не положительны.
            NlpTrainingError: статус `FAILED` или истёк `timeout`.
        """
        if timeout <= 0:
            raise ConfigurationError("timeout: значение должно быть положительным")
        if poll_interval <= 0:
            raise ConfigurationError("poll_interval: значение должно быть положительным")
        deadline = self._monotonic() + timeout
        while True:
            current = await self.status()
            if current.training_status in ("READY", "NONE"):
                return current
            if current.training_status == "FAILED":
                raise NlpTrainingError(
                    "Обучение NLU завершилось с ошибкой",
                    status=current,
                    timed_out=False,
                    last_error=current.last_error,
                )
            remaining = deadline - self._monotonic()
            if remaining <= 0:
                raise NlpTrainingError(
                    "Не дождались обучения NLU за отведённое время",
                    status=current,
                    timed_out=True,
                    last_error=current.last_error,
                )
            await self._sleep(min(poll_interval, remaining))
