"""Общие проверки аргументов, используемые сервисами публичного и веб-контуров."""

from __future__ import annotations

from urllib.parse import quote

from jaicp_api_client.errors import ConfigurationError
from jaicp_api_client.secrets import Secret


def validate_positive_id(value: int, field: str) -> None:
    """Проверить, что числовой идентификатор положителен.

    Args:
        value: проверяемое значение.
        field: имя параметра для сообщения об ошибке.

    Raises:
        ConfigurationError: значение не больше нуля.
    """
    if value <= 0:
        raise ConfigurationError(f"{field}: значение должно быть положительным")


def validate_path_segment(value: str, field: str) -> str:
    """Проверить и закодировать сегмент пути.

    Пустая строка, строка из одних пробелов, `.`, `..` и символы `/` и `\\`
    запрещены: они меняют маршрут запроса. Внутренние пробелы и не-ASCII
    символы кодируются.

    Args:
        value: значение сегмента.
        field: имя параметра для сообщения об ошибке.

    Returns:
        Значение, пригодное для подстановки в путь URL.

    Raises:
        ConfigurationError: недопустимое значение сегмента.
    """
    if not value.strip() or value in (".", "..") or "/" in value or "\\" in value:
        raise ConfigurationError(f"{field}: недопустимое значение сегмента пути")
    return quote(value, safe="")


def reveal_secret_value(value: Secret | str, field: str) -> str:
    """Раскрыть секретное значение для тела запроса и проверить, что оно не пустое.

    Args:
        value: `Secret` или обычная строка.
        field: имя параметра для сообщения об ошибке.

    Returns:
        Раскрытая строка.

    Raises:
        ConfigurationError: значение пустое.
    """
    result = value.reveal() if isinstance(value, Secret) else value
    if not result:
        raise ConfigurationError(f"{field}: значение не может быть пустым")
    return result
