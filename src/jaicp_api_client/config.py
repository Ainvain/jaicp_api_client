"""Конфигурация клиента JAICP."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from jaicp_api_client.errors import ConfigurationError


def validate_base_url(name: str, value: str) -> None:
    """Проверить базовый URL контура.

    Разрешение: абсолютный http(s)-URL без учётных данных, query и fragment.

    Args:
        name: Имя поля или параметра для сообщения об ошибке.
        value: Проверяемый URL.

    Raises:
        ConfigurationError: URL не соответствует требованиям.
    """
    parts = urlsplit(value)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise ConfigurationError(f"{name}: нужен абсолютный http(s)-URL")
    if "@" in parts.netloc:
        raise ConfigurationError(f"{name}: учётные данные в URL запрещены")
    if parts.query:
        raise ConfigurationError(f"{name}: query-параметры в базовом URL запрещены")
    if parts.fragment:
        raise ConfigurationError(f"{name}: fragment в базовом URL запрещён")


def _validate_positive(name: str, value: float) -> None:
    if not value > 0:
        raise ConfigurationError(f"{name}: значение должно быть положительным")


def _env_value(env: Mapping[str, str], name: str) -> str | None:
    """Прочитать переменную окружения без пробелов и `\\r` по краям."""
    value = env.get(name)
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


@dataclass(frozen=True, slots=True)
class JaicpConfig:
    """Неизменяемая конфигурация ядра клиента.

    Секреты (токен, email, пароль) в конфигурацию не входят: их получает
    объект авторизации. Параметра отключения проверки TLS нет — можно только
    добавить доверенный CA-бандл.
    """

    base_url: str
    web_base_url: str | None = None
    chat_base_url: str | None = None
    ca_bundle: Path | None = None
    # Прокси может содержать user:password, поэтому скрыт из repr.
    proxy: str | None = field(default=None, repr=False)
    connect_timeout: float = 10.0
    read_timeout: float = 30.0
    write_timeout: float = 10.0
    pool_timeout: float = 10.0
    max_retries: int = 2
    retry_backoff: float = 0.5

    def __post_init__(self) -> None:
        validate_base_url("base_url", self.base_url)
        if self.web_base_url is not None:
            validate_base_url("web_base_url", self.web_base_url)
        if self.chat_base_url is not None:
            validate_base_url("chat_base_url", self.chat_base_url)
        _validate_positive("connect_timeout", self.connect_timeout)
        _validate_positive("read_timeout", self.read_timeout)
        _validate_positive("write_timeout", self.write_timeout)
        _validate_positive("pool_timeout", self.pool_timeout)
        _validate_positive("retry_backoff", self.retry_backoff)
        if self.max_retries < 0:
            raise ConfigurationError("max_retries: значение не может быть отрицательным")
        if self.ca_bundle is not None and not self.ca_bundle.is_file():
            raise ConfigurationError("ca_bundle: файл не найден")

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> JaicpConfig:
        """Собрать конфигурацию из переменных окружения.

        Читает `JAICP_BASE_URL` (обязательна), `JAICP_WEB_BASE_URL`,
        `JAICP_CHAT_BASE_URL`, `JAICP_CA_BUNDLE`. Секреты сюда не читаются.

        Args:
            env: Источник переменных; по умолчанию `os.environ`.

        Returns:
            Сконфигурированный объект.

        Raises:
            ConfigurationError: не задан `JAICP_BASE_URL` или значения невалидны.
        """
        source = os.environ if env is None else env
        # Значения из env-файлов, сохранённых в Windows, приходят с `\r`;
        # пробельные значения считаются незаданными.
        base_url = _env_value(source, "JAICP_BASE_URL")
        if base_url is None:
            raise ConfigurationError("Не задана переменная окружения JAICP_BASE_URL")
        web_base_url = _env_value(source, "JAICP_WEB_BASE_URL")
        chat_base_url = _env_value(source, "JAICP_CHAT_BASE_URL")
        ca_bundle = _env_value(source, "JAICP_CA_BUNDLE")
        return cls(
            base_url=base_url,
            web_base_url=web_base_url,
            chat_base_url=chat_base_url,
            ca_bundle=Path(ca_bundle) if ca_bundle is not None else None,
        )
