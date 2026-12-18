"""Сервис секретов проекта (недокументированные endpoints integrationadapter)."""

from __future__ import annotations

from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.base import parse_list_into
from jaicp_api_client.secrets import Secret
from jaicp_api_client.validation import (
    reveal_secret_value,
    validate_path_segment,
)
from jaicp_api_client.web.account import AccountResolver
from jaicp_api_client.web.models import SecretMetadata


class SecretsService:
    """Секреты проекта: запись, ротация и удаление; чтение только метаданных.

    Значения секретов платформа не возвращает, методы раскрытия не
    предоставляются.
    """

    def __init__(self, transport: HttpTransport, account: AccountResolver) -> None:
        """Создать сервис поверх транспорта веб-контура.

        Args:
            transport: транспорт контура `web`.
            account: резолвер `accountId` текущей сессии.
        """
        self._transport = transport
        self._account = account

    def _base(self, account_id: int, project_segment: str) -> str:
        return (
            f"/api/integrationadapter/v1/accounts/{account_id}/projects/{project_segment}/secrets"
        )

    async def list(self, project_short_name: str) -> list[SecretMetadata]:
        """Получить имена и метаданные секретов проекта.

        Args:
            project_short_name: short name проекта.

        Returns:
            Список метаданных секретов.
        """
        project_segment = validate_path_segment(project_short_name, "project_short_name")
        account_id = await self._account.resolve()
        data = await self._transport.request_json("GET", self._base(account_id, project_segment))
        return parse_list_into(SecretMetadata, data)

    async def create(self, project_short_name: str, name: str, value: Secret | str) -> None:
        """Создать секрет.

        Args:
            project_short_name: short name проекта.
            name: имя секрета.
            value: значение (`Secret` или строка).

        Raises:
            ConfigurationError: пустые аргументы.
        """
        secret_value = reveal_secret_value(value, "value")
        path = await self._secret_path(project_short_name, name)
        await self._transport.request_json("POST", path, json={"secretValue": secret_value})

    async def update(self, project_short_name: str, name: str, value: Secret | str) -> None:
        """Изменить значение секрета (ротация).

        Args:
            project_short_name: short name проекта.
            name: имя секрета.
            value: новое значение.
        """
        secret_value = reveal_secret_value(value, "value")
        path = await self._secret_path(project_short_name, name)
        await self._transport.request_json("PUT", path, json={"secretValue": secret_value})

    async def delete(self, project_short_name: str, name: str) -> None:
        """Удалить секрет.

        Args:
            project_short_name: short name проекта.
            name: имя секрета.
        """
        path = await self._secret_path(project_short_name, name)
        await self._transport.request_json("DELETE", path)

    async def _secret_path(self, project_short_name: str, name: str) -> str:
        project_segment = validate_path_segment(project_short_name, "project_short_name")
        name_segment = validate_path_segment(name, "name")
        account_id = await self._account.resolve()
        return f"{self._base(account_id, project_segment)}/{name_segment}"
