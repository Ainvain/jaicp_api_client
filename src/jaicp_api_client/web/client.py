"""Фасад веб-контура: переменные среды, секреты, резервная копия и серверные логи."""

from __future__ import annotations

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import ConfigurationError
from jaicp_api_client.http.auth import WebSessionAuth
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.web.account import AccountResolver
from jaicp_api_client.web.accounts import AccountService
from jaicp_api_client.web.backup import ProjectBackupService
from jaicp_api_client.web.content import ProjectContentService
from jaicp_api_client.web.envvars import EnvVarsService
from jaicp_api_client.web.logs import ServerLogsService
from jaicp_api_client.web.nlp_token import NlpTokenService
from jaicp_api_client.web.reports import ReportFilesService
from jaicp_api_client.web.secrets import SecretsService
from jaicp_api_client.web.test_widget import TestWidgetService


class WebClient:
    """Клиент недокументированного веб-API JAICP (`editorbe`, `integrationadapter`).

    Ведёт веб-сессию, добавляет заголовок `Product: botadmin` и определяет
    `accountId` из текущей сессии. Эндпоинты могут меняться между сборками.
    """

    accounts: AccountService
    envvars: EnvVarsService
    secrets: SecretsService
    backup: ProjectBackupService
    nlp_token: NlpTokenService
    content: ProjectContentService
    logs: ServerLogsService
    test_widget: TestWidgetService
    report_files: ReportFilesService

    def __init__(
        self,
        *,
        config: JaicpConfig,
        auth: WebSessionAuth,
        account_id: int | None = None,
        auto_apply_envvars: bool = False,
    ) -> None:
        """Создать клиент и собственный транспорт веб-контура.

        Args:
            config: конфигурация ядра клиента.
            auth: веб-сессия.
            account_id: явный идентификатор аккаунта; иначе определяется из сессии.
            auto_apply_envvars: вызывать `apply` после мутаций переменных среды.

        Raises:
            ConfigurationError: передан не `JaicpConfig` или не `WebSessionAuth`,
                либо `account_id <= 0`.
        """
        if not isinstance(config, JaicpConfig):
            raise ConfigurationError("WebClient требует JaicpConfig")
        if not isinstance(auth, WebSessionAuth):
            raise ConfigurationError("WebClient требует WebSessionAuth")
        self._transport = HttpTransport.from_config(
            config,
            contour="web",
            auth=auth,
            default_headers={"Product": "botadmin"},
        )
        self._owns_transport = True
        self._account = AccountResolver(self._transport, account_id=account_id)
        self._auto_apply_envvars = auto_apply_envvars
        self._bind_services()

    @classmethod
    def from_transport(
        cls,
        transport: HttpTransport,
        *,
        account_id: int | None = None,
        auto_apply_envvars: bool = False,
    ) -> WebClient:
        """Создать клиент поверх готового транспорта.

        Внешний транспорт клиент не закрывает; заголовки и авторизацию
        настраивает вызывающий код.

        Args:
            transport: настроенный транспорт контура `web`.
            account_id: явный идентификатор аккаунта; иначе определяется из сессии.
            auto_apply_envvars: вызывать `apply` после мутаций переменных среды.

        Returns:
            Клиент с сервисами поверх транспорта.
        """
        instance = cls.__new__(cls)
        instance._transport = transport
        instance._owns_transport = False
        instance._account = AccountResolver(transport, account_id=account_id)
        instance._auto_apply_envvars = auto_apply_envvars
        instance._bind_services()
        return instance

    def _bind_services(self) -> None:
        self.accounts = AccountService(self._transport, self._account)
        self.envvars = EnvVarsService(
            self._transport, self._account, auto_apply=self._auto_apply_envvars
        )
        self.secrets = SecretsService(self._transport, self._account)
        self.backup = ProjectBackupService(self._transport, self._account)
        self.nlp_token = NlpTokenService(self._transport, self._account)
        self.content = ProjectContentService(self._transport, self._account)
        self.logs = ServerLogsService(self._transport)
        self.test_widget = TestWidgetService(self._transport, self._account)
        self.report_files = ReportFilesService(self._transport, self._account)

    async def account_id(self) -> int:
        """Вернуть `accountId` текущей сессии (явный или из `check-authorized`)."""
        return await self._account.resolve()

    async def aclose(self) -> None:
        """Закрыть транспорт, если клиент создал его сам."""
        if self._owns_transport:
            await self._transport.aclose()

    async def __aenter__(self) -> WebClient:
        """Войти в асинхронный контекст."""
        return self

    async def __aexit__(self, *exc: object) -> None:
        """Закрыть собственный транспорт при выходе из контекста."""
        await self.aclose()
