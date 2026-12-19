"""Определение `accountId` текущей веб-сессии."""

from __future__ import annotations

import asyncio

from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.base import parse_into
from jaicp_api_client.validation import validate_positive_id
from jaicp_api_client.web.models import AuthorizedSession

CHECK_AUTHORIZED_PATH = "/api/accountsadmin/c/authorization/check-authorized"


class AccountResolver:
    """Лениво определяет `accountId` из `check-authorized` и кэширует его.

    Явно заданный `account_id` возвращается без запроса к платформе.
    """

    def __init__(self, transport: HttpTransport, *, account_id: int | None = None) -> None:
        """Создать резолвер поверх транспорта веб-контура.

        Args:
            transport: транспорт контура `web`.
            account_id: явный идентификатор аккаунта; перекрывает автоопределение.

        Raises:
            ConfigurationError: `account_id` не положителен.
        """
        if account_id is not None:
            validate_positive_id(account_id, "account_id")
        self._transport = transport
        self._explicit = account_id
        self._session_cache: AuthorizedSession | None = None
        self._cache_generation = 0
        self._lock = asyncio.Lock()

    @property
    def _is_explicit(self) -> bool:
        """Задан ли явный `account_id` при создании резолвера."""
        return self._explicit is not None

    def _invalidate(self) -> None:
        """Сбросить кэш сессии, чтобы следующий вызов перечитал платформу.

        Номер поколения не даёт уже начатому запросу записать устаревшую
        сессию после сброса кэша.
        """
        self._session_cache = None
        self._cache_generation += 1

    async def _session(self, *, force: bool = False) -> AuthorizedSession:
        """Вернуть разобранную сессию `check-authorized`, кэшируя её.

        Args:
            force: принудительно перечитать `check-authorized`, даже если кэш
                уже заполнен.

        Returns:
            Разобранная сессия с `userData.accountId` и `userData.accounts`.

        Raises:
            ModelDecodeError: ответ не соответствует `AuthorizedSession`.
            ApiError: ошибка платформы.
        """
        if not force and self._session_cache is not None:
            return self._session_cache
        async with self._lock:
            if not force and self._session_cache is not None:
                return self._session_cache
            generation = self._cache_generation
            data = await self._transport.request_json("GET", CHECK_AUTHORIZED_PATH)
            session = parse_into(AuthorizedSession, data)
            # Пока шёл запрос, кэш могли сбросить (например, при переключении
            # аккаунта): устаревшую сессию не сохраняем.
            if generation == self._cache_generation:
                self._session_cache = session
            return session

    async def resolve(self) -> int:
        """Вернуть идентификатор аккаунта текущей сессии.

        Параллельные вызовы ждут один запрос `check-authorized`; результат
        кэшируется, ошибка не кэшируется и может быть повторена.

        Returns:
            Идентификатор аккаунта.

        Raises:
            ModelDecodeError: ответ `check-authorized` не содержит `accountId`.
            ApiError: ошибка платформы.
        """
        if self._explicit is not None:
            return self._explicit
        session = await self._session()
        return session.user_data.account_id
