"""Фасад публичного контура: проекты и каналы в одном клиенте."""

from __future__ import annotations

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import ConfigurationError
from jaicp_api_client.http.auth import BearerAuth
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.services.async_events import AsyncEventService
from jaicp_api_client.services.channels import ChannelService
from jaicp_api_client.services.deploy import DeployService
from jaicp_api_client.services.projects import ProjectService
from jaicp_api_client.services.reporter import ReporterService


class PublicClient:
    """Клиент публичного API JAICP: проекты, каналы, публикация и Async API.

    Собирает транспорт контура `public` с Bearer-авторизацией. Для тестов
    и нестандартного HTTP-клиента используйте `from_transport`.
    """

    projects: ProjectService
    channels: ChannelService
    async_events: AsyncEventService
    deploy: DeployService
    reporter: ReporterService

    def __init__(self, *, config: JaicpConfig, auth: BearerAuth) -> None:
        """Создать клиент и собственный transport публичного контура.

        Args:
            config: конфигурация ядра клиента.
            auth: Bearer-авторизация единым токеном.

        Raises:
            ConfigurationError: передан не `BearerAuth` (веб-сессия на
                публичном контуре не работает).
        """
        if not isinstance(auth, BearerAuth):
            raise ConfigurationError(
                "PublicClient требует BearerAuth: веб-сессия работает только на веб-контуре"
            )
        self._transport = HttpTransport.from_config(config, contour="public", auth=auth)
        self._owns_transport = True
        self._bind_services()

    @classmethod
    def from_transport(cls, transport: HttpTransport) -> PublicClient:
        """Создать клиент поверх готового транспорта.

        Внешний транспорт клиент не закрывает: им управляет вызывающий код.

        Args:
            transport: настроенный транспорт публичного контура.

        Returns:
            Клиент с сервисами поверх транспорта.
        """
        instance = cls.__new__(cls)
        instance._transport = transport
        instance._owns_transport = False
        instance._bind_services()
        return instance

    def _bind_services(self) -> None:
        self.projects = ProjectService(self._transport)
        self.channels = ChannelService(self._transport)
        self.async_events = AsyncEventService(self._transport)
        self.deploy = DeployService(self._transport)
        self.reporter = ReporterService(self._transport)

    async def aclose(self) -> None:
        """Закрыть транспорт, если клиент создал его сам."""
        if self._owns_transport:
            await self._transport.aclose()

    async def __aenter__(self) -> PublicClient:
        """Войти в асинхронный контекст."""
        return self

    async def __aexit__(self, *exc: object) -> None:
        """Закрыть собственный транспорт при выходе из контекста."""
        await self.aclose()
