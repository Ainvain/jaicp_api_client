"""Фасад NLP Direct API: интенты, сущности, обучение, разбор и проект."""

from __future__ import annotations

from urllib.parse import quote

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import ConfigurationError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.nlp.entities import EntitiesService
from jaicp_api_client.nlp.inference import InferenceService
from jaicp_api_client.nlp.intents import IntentsService
from jaicp_api_client.nlp.project import NlpProjectService
from jaicp_api_client.nlp.speller import SpellerService
from jaicp_api_client.nlp.training import TrainingService
from jaicp_api_client.secrets import Secret
from jaicp_api_client.validation import reveal_secret_value


def _validated_token(token: Secret | str) -> str:
    if not isinstance(token, Secret | str):
        raise ConfigurationError("token: ожидается Secret или строка")
    return reveal_secret_value(token, "token")


class NlpDirectClient:
    """Клиент NLP Direct API проекта JAICP.

    Токен передаётся в пути запроса (`/cailapub/api/caila/p/{token}/...`),
    поэтому отдельный объект авторизации не используется. Токен выпускается
    через веб-сессию (`WebClient.nlp_token`) либо задаётся вручную.
    """

    intents: IntentsService
    entities: EntitiesService
    training: TrainingService
    inference: InferenceService
    speller: SpellerService
    project: NlpProjectService

    def __init__(self, *, config: JaicpConfig, token: Secret | str) -> None:
        """Создать клиент и собственный транспорт NLP Direct.

        Args:
            config: конфигурация ядра; базовый URL берётся из `config.base_url`.
            token: непустой токен NLP Direct проекта.

        Raises:
            ConfigurationError: передан не `JaicpConfig` или токен пустой/неверного типа.
        """
        if not isinstance(config, JaicpConfig):
            raise ConfigurationError("NlpDirectClient требует JaicpConfig")
        raw = _validated_token(token)
        encoded = quote(raw, safe="")
        base_url = config.base_url.rstrip("/") + "/cailapub/api/caila/p/" + encoded
        self._token = Secret(raw)
        self._transport = HttpTransport(
            base_url=base_url,
            config=config,
            auth=None,
            sensitive_url_values=(encoded,),
        )
        self._owns_transport = True
        self._bind_services()

    @classmethod
    def from_transport(cls, transport: HttpTransport, *, token: Secret | str) -> NlpDirectClient:
        """Создать клиент поверх готового транспорта.

        Внешний транспорт клиент не закрывает; токен регистрируется для
        маскирования в логах и исключениях, включая нестандартный базовый URL.

        Args:
            transport: настроенный транспорт NLP Direct.
            token: непустой токен NLP Direct проекта.

        Returns:
            Клиент с сервисами поверх транспорта.
        """
        raw = _validated_token(token)
        instance = cls.__new__(cls)
        instance._token = Secret(raw)
        instance._transport = transport
        instance._owns_transport = False
        transport.add_sensitive_url_values((quote(raw, safe=""),))
        instance._bind_services()
        return instance

    def _bind_services(self) -> None:
        self.intents = IntentsService(self._transport)
        self.entities = EntitiesService(self._transport)
        self.training = TrainingService(self._transport)
        self.inference = InferenceService(self._transport)
        self.speller = SpellerService(self._transport)
        self.project = NlpProjectService(self._transport)

    async def aclose(self) -> None:
        """Закрыть транспорт, если клиент создал его сам."""
        if self._owns_transport:
            await self._transport.aclose()

    async def __aenter__(self) -> NlpDirectClient:
        """Войти в асинхронный контекст."""
        return self

    async def __aexit__(self, *exc: object) -> None:
        """Закрыть собственный транспорт при выходе из контекста."""
        await self.aclose()
