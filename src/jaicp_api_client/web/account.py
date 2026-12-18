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
        self._cached: int | None = None
        self._lock = asyncio.Lock()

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
        if self._cached is not None:
            return self._cached
        async with self._lock:
            if self._cached is not None:
                return self._cached
            data = await self._transport.request_json("GET", CHECK_AUTHORIZED_PATH)
            session = parse_into(AuthorizedSession, data)
            self._cached = session.user_data.account_id
            return self._cached
