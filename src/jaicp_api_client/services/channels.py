"""Сервис Channel API: каналы проектов JAICP."""

from __future__ import annotations

from typing import Any

from jaicp_api_client.errors import ConfigurationError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.base import parse_into
from jaicp_api_client.models.channel import (
    Channel,
    ChannelCreate,
    ChannelList,
    ChannelUpdate,
)
from jaicp_api_client.secrets import Secret
from jaicp_api_client.services.projects import _validate_id, _validate_segment


def _reveal(value: Secret | str) -> str:
    return value.reveal() or "" if isinstance(value, Secret) else value


class ChannelService:
    """Операции над каналами через публичный Channel API."""

    def __init__(self, transport: HttpTransport) -> None:
        """Создать сервис поверх транспорта публичного контура.

        Args:
            transport: транспорт контура `public`.
        """
        self._transport = transport

    async def list(self, project_id: int) -> list[Channel]:
        """Получить неудалённые каналы проекта.

        Args:
            project_id: идентификатор проекта.

        Returns:
            Список каналов.

        Raises:
            ConfigurationError: неположительный `project_id`.
            ModelDecodeError: ответ не соответствует конверту `ChannelList`.
        """
        _validate_id(project_id, "project_id")
        data = await self._transport.request_json(
            "GET", "/api/v1/bot-channels", params={"projectId": project_id}
        )
        channel_list = parse_into(ChannelList, data)
        return list(channel_list.items)

    async def get(self, channel_id: int) -> Channel:
        """Получить канал по числовому id.

        Args:
            channel_id: идентификатор канала.

        Returns:
            Канал.
        """
        _validate_id(channel_id, "channel_id")
        data = await self._transport.request_json("GET", f"/api/v1/bot-channels/{channel_id}")
        return parse_into(Channel, data)

    async def get_by_bot_id(self, bot_id: str) -> Channel:
        """Получить канал по строковому `botId`.

        Args:
            bot_id: идентификатор бота канала (`<projectShortName>-<channelId>`).

        Returns:
            Канал.

        Raises:
            ConfigurationError: недопустимое значение сегмента пути.
        """
        segment = _validate_segment(bot_id, "bot_id")
        data = await self._transport.request_json(
            "GET", f"/api/v1/bot-channels/{segment}/by-bot-id"
        )
        return parse_into(Channel, data)

    async def create(self, project_id: int, payload: ChannelCreate) -> Channel:
        """Создать канал в проекте.

        Args:
            project_id: идентификатор проекта.
            payload: параметры канала; обязателен `channel_type`.

        Returns:
            Созданный канал.
        """
        _validate_id(project_id, "project_id")
        if not payload.channel_type.strip():
            raise ConfigurationError("channel_type: значение не может быть пустым")
        data = await self._transport.request_json(
            "POST",
            "/api/v1/bot-channels",
            params={"projectId": project_id},
            json=payload.model_dump(by_alias=True, exclude_unset=True),
        )
        return parse_into(Channel, data)

    async def update(self, channel_id: int, payload: ChannelUpdate) -> Channel:
        """Изменить канал.

        Платформа требует в `PUT` поля `accessToken` и `channelName`, поэтому
        сервис читает текущий канал, подставляет их и отправляет только
        изменяемые поля: остальные (включая недокументированные) платформа
        сохраняет. `None` в `channel_name` и `access_token` значит «не менять».

        Args:
            channel_id: идентификатор канала.
            payload: изменяемые поля.

        Returns:
            Обновлённый канал.
        """
        _validate_id(channel_id, "channel_id")
        if payload.channel_name is not None and not payload.channel_name.strip():
            raise ConfigurationError("channel_name: значение не может быть пустым")
        new_token: str | None = None
        if payload.access_token is not None:
            new_token = _reveal(payload.access_token)
            if not new_token:
                raise ConfigurationError("access_token: значение не может быть пустым")
        current_data = await self._transport.request_json(
            "GET", f"/api/v1/bot-channels/{channel_id}"
        )
        current = parse_into(Channel, current_data)

        body: dict[str, Any] = payload.model_dump(by_alias=True, exclude_unset=True)
        body.pop("channelName", None)
        body.pop("accessToken", None)

        token = new_token
        if token is None and current.access_token is not None:
            token = _reveal(current.access_token) or None
        if not token:
            raise ConfigurationError(
                "access_token: у текущего канала нет токена, передайте access_token явно"
            )
        name = payload.channel_name if payload.channel_name is not None else current.channel_name
        body["accessToken"] = token
        body["channelName"] = name

        data = await self._transport.request_json(
            "PUT", f"/api/v1/bot-channels/{channel_id}", json=body
        )
        return parse_into(Channel, data)

    async def delete(self, channel_id: int) -> Channel:
        """Удалить канал.

        Args:
            channel_id: идентификатор канала.

        Returns:
            Удалённый канал с `is_removed=True`.
        """
        _validate_id(channel_id, "channel_id")
        data = await self._transport.request_json("DELETE", f"/api/v1/bot-channels/{channel_id}")
        return parse_into(Channel, data)
