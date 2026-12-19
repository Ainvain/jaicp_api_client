"""Сервис экспорта и импорта NLU-данных проекта NLP Direct API."""

from __future__ import annotations

from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.base import parse_into
from jaicp_api_client.nlp.models import NluProjectData


class NlpProjectService:
    """Экспорт и импорт NLU-данных проекта."""

    def __init__(self, transport: HttpTransport) -> None:
        """Создать сервис поверх транспорта NLP Direct API.

        Args:
            transport: Транспорт с базовым URL, содержащим токен.
        """
        self._transport = transport

    async def export(self) -> NluProjectData:
        """Экспортировать NLU-данные проекта.

        Returns:
            Интенты, сущности, настройки и прочие NLU-данные проекта.
        """
        data = await self._transport.request_json("POST", "/export")
        return parse_into(NluProjectData, data)

    async def import_data(self, data: NluProjectData) -> NluProjectData:
        """Импортировать NLU-данные проекта.

        Внимание: импорт заменяет NLU-данные проекта (интенты, сущности,
        настройки, словарь и другие переданные данные).

        Args:
            data: Полные NLU-данные, например результат `export`.

        Returns:
            NLU-данные проекта после импорта.
        """
        response = await self._transport.request_json(
            "POST", "/import", json=data.model_dump(by_alias=True)
        )
        return parse_into(NluProjectData, response)
