"""Конфигурация MCP-сервера из переменных окружения."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

from jaicp_api_client import ConfigurationError, JaicpConfig, Secret


def _env_value(source: Mapping[str, str], name: str) -> str | None:
    value = source.get(name)
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def _env_secret(source: Mapping[str, str], name: str) -> Secret | None:
    value = _env_value(source, name)
    return Secret(value) if value is not None else None


def parse_chat_unified(value: str | None) -> bool:
    """Разобрать флаг JAICP_CHAT_UNIFIED; None означает обычный channel-режим."""
    if value is None:
        return False
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes"}:
        return True
    if normalized in {"0", "false", "no"}:
        return False
    raise ConfigurationError("JAICP_CHAT_UNIFIED: ожидается true/false, 1/0 или yes/no")


@dataclass(frozen=True, slots=True)
class MCPSettings:
    """Настройки MCP-сервера.

    Хранит сырые значения секретов и флагов; проверка пары NLP и разбор
    `JAICP_CHAT_UNIFIED` выполняются лениво при первом обращении к домену.
    """

    config: JaicpConfig
    public_token: Secret | None = None
    web_email: str | None = None
    web_password: Secret | None = None
    nlp_token: Secret | None = None
    nlp_project: str | None = None
    chat_token: Secret | None = None
    chat_unified: str | None = None

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> MCPSettings:
        """Собрать настройки из окружения; обязателен только JAICP_BASE_URL."""
        source = os.environ if env is None else env
        config = JaicpConfig.from_env(source)
        return cls(
            config=config,
            public_token=_env_secret(source, "JAICP_TOKEN"),
            web_email=_env_value(source, "JAICP_EMAIL"),
            web_password=_env_secret(source, "JAICP_PASSWORD"),
            nlp_token=_env_secret(source, "JAICP_NLP_TOKEN"),
            nlp_project=_env_value(source, "JAICP_NLP_PROJECT"),
            chat_token=_env_secret(source, "JAICP_CHAT_TOKEN"),
            chat_unified=_env_value(source, "JAICP_CHAT_UNIFIED"),
        )

    def sensitive_values(self) -> tuple[str, ...]:
        """Вернуть известные секретные значения для маскирования (не для логов)."""
        values: list[str] = []
        for secret in (self.public_token, self.web_password, self.nlp_token, self.chat_token):
            if secret is not None:
                raw = secret.reveal()
                if raw:
                    values.append(raw)
        return tuple(values)

    def __repr__(self) -> str:
        """Показать только флаги наличия секретов, без значений."""
        return (
            f"MCPSettings(base_url={self.config.base_url!r}, "
            f"public_token={self.public_token is not None}, "
            f"web_session={bool(self.web_email and self.web_password)}, "
            f"nlp_token={self.nlp_token is not None}, "
            f"nlp_project={self.nlp_project is not None}, "
            f"chat_token={self.chat_token is not None}, "
            f"chat_unified={self.chat_unified is not None})"
        )
