"""Сервис списка и переключения аккаунтов веб-сессии JAICP."""

from __future__ import annotations

import asyncio
import unicodedata

from jaicp_api_client.errors import (
    AccountSwitchError,
    ConfigurationError,
    ServerError,
    TransportError,
)
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.validation import validate_positive_id
from jaicp_api_client.web.account import AccountResolver
from jaicp_api_client.web.models import Account, AuthorizedSession

_SELECT_ACCOUNT_PATH = "/api/accountsadmin/c/authorization/select-account"


def _validate_product(product: object) -> str:
    """Проверить значение `product` для `select-account`."""
    if (
        not isinstance(product, str)
        or not product
        or any(char.isspace() or unicodedata.category(char) == "Cc" for char in product)
    ):
        raise ConfigurationError(
            "product: ожидается непустая строка без пробельных и управляющих символов"
        )
    return product


def _accounts_from_session(session: AuthorizedSession) -> list[Account]:
    """Отметить активный аккаунт сессии и при отсутствии синтезировать его."""
    active_id = session.user_data.account_id
    accounts = [
        account.model_copy(update={"is_current": account.account_id == active_id})
        for account in session.user_data.accounts
    ]
    if not any(account.is_current for account in accounts):
        accounts.append(Account(account_id=active_id).model_copy(update={"is_current": True}))
    return accounts


class AccountService:
    """Список доступных аккаунтов и явное переключение активного аккаунта.

    Сервис не переключает аккаунт автоматически. Замок сериализует только
    вызовы `list()`/`switch()` этого сервиса и не блокирует другие сервисы
    `WebClient`: не запускайте переключение параллельно с операциями, которые
    должны выполняться на прежнем аккаунте.
    """

    def __init__(
        self,
        transport: HttpTransport,
        resolver: AccountResolver,
        *,
        product: str = "jaicp",
    ) -> None:
        """Создать сервис поверх веб-транспорта и резолвера аккаунта.

        Args:
            transport: транспорт контура `web`.
            resolver: резолвер, хранящий кэш `check-authorized`.
            product: значение `product` для `select-account`; по умолчанию
                `"jaicp"` (проверено на облаке).

        Raises:
            ConfigurationError: `product` не является допустимой строкой.
        """
        self._transport = transport
        self._resolver = resolver
        self._product = _validate_product(product)
        self._lock = asyncio.Lock()

    async def list(self) -> list[Account]:
        """Вернуть аккаунты, доступные пользователю, в порядке платформы.

        Читает свежий `check-authorized` и обновляет кэш резолвера.
        Активный аккаунт веб-сессии помечается `is_current=True`; если его
        нет в `userData.accounts`, в конец добавляется синтезированная запись.

        Returns:
            Список доступных аккаунтов.

        Raises:
            ModelDecodeError: ответ `check-authorized` не соответствует модели.
            ApiError: ошибка платформы.
        """
        async with self._lock:
            session = await self._resolver._session(force=True)
            return _accounts_from_session(session)

    async def switch(
        self,
        account_id: int,
        *,
        product: str | None = None,
    ) -> Account:
        """Переключить активный аккаунт веб-сессии.

        Args:
            account_id: положительный идентификатор целевого аккаунта.
            product: необязательное переопределение `product` для запроса.

        Returns:
            Активный аккаунт после переключения с `is_current=True`.

        Raises:
            ConfigurationError: недопустимый `account_id`/`product` или
                `WebClient` создан с явным `account_id`.
            AccountSwitchError: после успешного запроса активным стал другой
                аккаунт.
            ApiError: ошибка платформы.
            TransportError: сетевая ошибка.
        """
        async with self._lock:
            validate_positive_id(account_id, "account_id")
            product_value = self._product if product is None else _validate_product(product)
            if self._resolver._is_explicit:
                raise ConfigurationError(
                    "Нельзя переключить аккаунт: WebClient создан с явным account_id"
                )
            try:
                await self._transport.request(
                    "POST",
                    _SELECT_ACCOUNT_PATH,
                    json={"accountId": account_id, "product": product_value},
                )
            except (ServerError, TransportError, asyncio.CancelledError):
                # Исход неопределён: сервер мог применить переключение,
                # в том числе если корутину отменили во время запроса.
                self._resolver._invalidate()
                raise
            self._resolver._invalidate()
            session = await self._resolver._session(force=True)
            if session.user_data.account_id != account_id:
                raise AccountSwitchError(
                    "Активный аккаунт после переключения не совпал с запрошенным",
                    requested_account_id=account_id,
                    actual_account_id=session.user_data.account_id,
                )
            accounts = _accounts_from_session(session)
            return next(account for account in accounts if account.is_current)
