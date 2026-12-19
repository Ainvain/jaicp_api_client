"""Управление токеном NLP Direct через недокументированный веб-endpoint.

Выпуск, чтение и отзыв access key проекта выполняются в контуре веб-сессии
(`/cailapub/api/caila/accounts/{accountId}/projects/{shortName}/...`).
Эндпоинт проверен на облачном инстансе и может отличаться на on-prem.
"""

from __future__ import annotations

import re

from jaicp_api_client.errors import ResponseDecodeError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.secrets import Secret
from jaicp_api_client.validation import validate_path_segment
from jaicp_api_client.web.account import AccountResolver

_UUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-" r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)


def _decode_token(text: str, *, method: str, url: str) -> Secret:
    raw = text.strip()
    if raw.startswith('"') and raw.endswith('"') and len(raw) >= 2:
        raw = raw[1:-1]
    if not _UUID_RE.match(raw):
        raise ResponseDecodeError(
            "Ответ endpoint токена NLP не содержит UUID",
            method=method,
            url=url,
        )
    return Secret(raw)


class NlpTokenService:
    """Чтение, ротация и отзыв токена NLP Direct текущей веб-сессии.

    Внимание: `create` и `delete` отзывают действующий токен проекта, что
    ломает параллельные CI-пайплайны, использующие прежний токен.
    """

    def __init__(self, transport: HttpTransport, account: AccountResolver) -> None:
        """Создать сервис поверх транспорта веб-контура.

        Args:
            transport: транспорт контура `web`.
            account: резолвер `accountId` текущей сессии.
        """
        self._transport = transport
        self._account = account

    async def _base(self, project_short_name: str) -> str:
        segment = validate_path_segment(project_short_name, "project_short_name")
        account_id = await self._account.resolve()
        return f"/cailapub/api/caila/accounts/{account_id}/projects/{segment}"

    async def get(self, project_short_name: str) -> Secret:
        """Получить текущий токен NLP Direct (или выпустить, если его нет).

        Args:
            project_short_name: short name проекта.

        Returns:
            Токен NLP Direct.

        Raises:
            ConfigurationError: пустое или недопустимое имя проекта.
            ResponseDecodeError: ответ не содержит UUID.
        """
        base = await self._base(project_short_name)
        url = f"{base}/getAccessKey"
        response = await self._transport.request("GET", url, headers={"Accept": "application/json"})
        return _decode_token(response.text, method="GET", url=url)

    async def create(self, project_short_name: str) -> Secret:
        """Выпустить новый токен NLP Direct, отозвав прежний.

        Внимание: прежний токен перестаёт работать.

        Args:
            project_short_name: short name проекта.

        Returns:
            Новый токен NLP Direct.

        Raises:
            ConfigurationError: пустое или недопустимое имя проекта.
            ResponseDecodeError: ответ не содержит UUID.
        """
        base = await self._base(project_short_name)
        url = f"{base}/createAccessKey"
        response = await self._transport.request(
            "POST", url, headers={"Accept": "application/json"}
        )
        return _decode_token(response.text, method="POST", url=url)

    async def delete(self, project_short_name: str) -> None:
        """Отозвать действующий токен NLP Direct.

        Внимание: прежний токен перестаёт работать.

        Args:
            project_short_name: short name проекта.

        Raises:
            ConfigurationError: пустое или недопустимое имя проекта.
        """
        base = await self._base(project_short_name)
        await self._transport.request(
            "POST",
            f"{base}/deleteAccessKey",
            headers={"Accept": "application/json"},
        )
