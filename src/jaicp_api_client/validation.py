"""Общие проверки аргументов, используемые сервисами публичного и веб-контуров."""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence
from urllib.parse import quote, urlsplit

from jaicp_api_client.errors import ConfigurationError
from jaicp_api_client.secrets import Secret

_LOG_STREAM_PATH_PREFIX = "/restapi/serverLogs/v2/"
_REPORT_FILE_URL_PREFIX = "/api/reporter/accounts/"


def validate_positive_id(value: int, field: str) -> None:
    """Проверить, что числовой идентификатор положителен.

    Args:
        value: проверяемое значение.
        field: имя параметра для сообщения об ошибке.

    Raises:
        ConfigurationError: значение не является целым положительным числом.
    """
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ConfigurationError(f"{field}: значение должно быть положительным")


def validate_positive_ids(values: int | Sequence[int], field: str) -> list[int]:
    """Проверить один идентификатор или непустой список положительных идентификаторов.

    Args:
        values: идентификатор или последовательность идентификаторов.
        field: имя параметра для сообщения об ошибке.

    Returns:
        Список идентификаторов.

    Raises:
        ConfigurationError: неверный тип, пустой список или неположительный id.
    """
    if isinstance(values, bool | str | bytes):
        raise ConfigurationError(f"{field}: ожидается идентификатор или список")
    if isinstance(values, int):
        validate_positive_id(values, field)
        return [values]
    if not isinstance(values, Sequence):
        raise ConfigurationError(f"{field}: ожидается идентификатор или список")
    result = list(values)
    if not result:
        raise ConfigurationError(f"{field}: список не может быть пустым")
    for value in result:
        validate_positive_id(value, field)
    return result


def validate_string_list(values: Sequence[str], field: str) -> list[str]:
    """Проверить непустой список непустых строк.

    Args:
        values: последовательность строк.
        field: имя параметра для сообщения об ошибке.

    Returns:
        Список строк в исходном порядке.

    Raises:
        ConfigurationError: передана строка/bytes, пустой список или пустой элемент.
    """
    if isinstance(values, str | bytes) or not isinstance(values, Sequence):
        raise ConfigurationError(f"{field}: ожидается список строк")
    result = list(values)
    if not result:
        raise ConfigurationError(f"{field}: список не может быть пустым")
    for value in result:
        if not isinstance(value, str) or not value.strip():
            raise ConfigurationError(f"{field}: элементы не могут быть пустыми")
    return result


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


def validate_file_path(value: str) -> str:
    """Проверить абсолютный путь файла проекта.

    Путь должен начинаться с `/`, не быть корнем, не содержать управляющих
    символов, обратного слэша и сегментов `.`/`..`/пустых. Значение
    возвращается без URL-кодирования: query кодирует httpx.

    Args:
        value: Путь файла от корня проекта.

    Returns:
        Исходный путь без изменений.

    Raises:
        ConfigurationError: путь пустой или содержит недопустимые части.
    """
    if not isinstance(value, str) or not value.strip():
        raise ConfigurationError("file_path: путь файла не может быть пустым")
    if not value.startswith("/") or value == "/":
        raise ConfigurationError("file_path: путь файла должен начинаться с /")
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ConfigurationError("file_path: управляющие символы запрещены")
    if "\\" in value:
        raise ConfigurationError("file_path: обратный слэш запрещён")
    for segment in value.split("/")[1:]:
        if segment in ("", ".", "..") or not segment.strip():
            raise ConfigurationError("file_path: недопустимый сегмент пути")
    return value


def validate_log_stream_path(value: str) -> str:
    """Проверить относительный путь потока серверных логов.

    Путь должен начинаться с `/restapi/serverLogs/v2/` и содержать ровно один
    сегмент `{accountId}:{streamId}`. Пробелы, управляющие символы, обратный
    слэш, `%`, query, fragment, лишние `/` и сегменты `.`/`..` запрещены.

    Args:
        value: Относительный путь потока логов.

    Returns:
        Исходный путь без изменений.

    Raises:
        ConfigurationError: путь пустой или содержит недопустимые части.
    """
    if (
        not isinstance(value, str)
        or not value.strip()
        or any(char.isspace() or unicodedata.category(char) == "Cc" for char in value)
        or any(char in value for char in "\\%?#")
        or not value.startswith(_LOG_STREAM_PATH_PREFIX)
    ):
        raise ConfigurationError("log_stream_url: недопустимый путь потока логов")

    segment = value.removeprefix(_LOG_STREAM_PATH_PREFIX)
    if "/" in segment or segment.count(":") != 1:
        raise ConfigurationError("log_stream_url: недопустимый сегмент пути потока логов")

    account_id, stream_id = segment.split(":", 1)
    if not account_id or not stream_id or account_id in (".", "..") or stream_id in (".", ".."):
        raise ConfigurationError("log_stream_url: недопустимый сегмент пути потока логов")
    return value


def _is_safe_report_task_id(value: object) -> bool:
    """Проверить, что идентификатор задачи пригоден для сегмента пути отчёта."""
    if not isinstance(value, str) or not value or value in (".", ".."):
        return False
    return not any(
        char.isspace() or unicodedata.category(char) == "Cc" or char in "/\\%?#" for char in value
    )


def validate_report_file_url(value: str) -> str:
    """Проверить относительный путь файла отчёта.

    Путь должен иметь вид
    `/api/reporter/accounts/{accountId}/reports/tasks/{taskId}/download`,
    где `accountId` — положительное целое из цифр, а `taskId` — непустой
    сегмент без `.`/`..`, `/`, `\\`, `%`, пробелов и управляющих символов.
    Схема/host, query, fragment, `\\`, `%`, пробелы и управляющие символы
    запрещены во всём значении.

    Args:
        value: Относительный путь файла отчёта.

    Returns:
        Исходный путь без изменений.

    Raises:
        ConfigurationError: путь пустой или содержит недопустимые части.
    """
    if (
        not isinstance(value, str)
        or not value.strip()
        or any(char.isspace() or unicodedata.category(char) == "Cc" for char in value)
        or any(char in value for char in "\\%?#")
        or not value.startswith(_REPORT_FILE_URL_PREFIX)
    ):
        raise ConfigurationError("report_file_url: недопустимый путь файла отчёта")

    parts = value.split("/")
    if (
        len(parts) != 9
        or parts[:4] != ["", "api", "reporter", "accounts"]
        or parts[5:7] != ["reports", "tasks"]
        or parts[8] != "download"
    ):
        raise ConfigurationError("report_file_url: недопустимый путь файла отчёта")

    account_id = parts[4]
    if not account_id.isascii() or not account_id.isdigit():
        raise ConfigurationError("report_file_url: недопустимый идентификатор аккаунта")
    try:
        account_number = int(account_id)
    except ValueError as exc:
        raise ConfigurationError("report_file_url: недопустимый идентификатор аккаунта") from exc
    if account_number <= 0:
        raise ConfigurationError("report_file_url: недопустимый идентификатор аккаунта")

    if not _is_safe_report_task_id(parts[7]):
        raise ConfigurationError("report_file_url: недопустимый идентификатор задачи")
    return value


def build_report_file_url(account_id: int, task_id: str) -> str:
    """Собрать относительный путь файла отчёта.

    Args:
        account_id: Положительный идентификатор аккаунта.
        task_id: Безопасный идентификатор задачи.

    Returns:
        Относительный путь файла отчёта.

    Raises:
        ConfigurationError: недопустимый идентификатор аккаунта или задачи.
    """
    validate_positive_id(account_id, "account_id")
    if not _is_safe_report_task_id(task_id):
        raise ConfigurationError("report_file_url: недопустимый идентификатор задачи")
    return f"{_REPORT_FILE_URL_PREFIX}{account_id}/reports/tasks/{task_id}/download"


def validate_test_widget_script_url(value: str) -> str:
    """Проверить URL скрипта тестового виджета.

    URL должен быть абсолютным `http`/`https` без userinfo, query, fragment,
    пробелов, управляющих символов, обратного слэша и `%`. Путь начинается с
    `/` и заканчивается на `/chatwidget/{token}/justwidget.js`; токен непустой
    и не равен `.`/`..`, а в префиксе нет пустых сегментов и `.`/`..`.

    Args:
        value: URL скрипта виджета.

    Returns:
        Исходный URL без изменений.

    Raises:
        ConfigurationError: URL пустой или содержит недопустимые части.
    """
    if (
        not isinstance(value, str)
        or not value.strip()
        or any(char.isspace() or unicodedata.category(char) == "Cc" for char in value)
        or any(char in value for char in "\\%?#")
    ):
        raise ConfigurationError("test_widget_script_url: недопустимый URL скрипта виджета")
    try:
        parts = urlsplit(value)
        hostname = parts.hostname
        port = parts.port
    except ValueError as exc:
        raise ConfigurationError(
            "test_widget_script_url: недопустимый URL скрипта виджета"
        ) from exc
    if (
        parts.scheme not in {"http", "https"}
        or not parts.netloc
        or not hostname
        or (port is not None and not 0 <= port <= 65535)
        or "@" in parts.netloc
        or parts.query
        or parts.fragment
        or not parts.path.startswith("/")
    ):
        raise ConfigurationError("test_widget_script_url: недопустимый URL скрипта виджета")

    segments = parts.path.split("/")[1:]
    if (
        len(segments) < 3
        or segments[-1] != "justwidget.js"
        or segments[-3] != "chatwidget"
        or segments[-2] in ("", ".", "..")
    ):
        raise ConfigurationError("test_widget_script_url: недопустимый путь скрипта виджета")
    if any(segment in ("", ".", "..") for segment in segments[:-3]):
        raise ConfigurationError("test_widget_script_url: недопустимый путь скрипта виджета")
    return value


def validate_intent_path(value: str) -> str:
    """Проверить путь интента.

    Путь интента в NLP Direct API должен быть непустым и начинаться с `/`.

    Args:
        value: Проверяемый путь интента.

    Returns:
        Исходный путь без изменений.

    Raises:
        ConfigurationError: путь пустой или не начинается с `/`.
    """
    if not value or not value.startswith("/"):
        raise ConfigurationError("path: путь интента должен начинаться с /")
    return value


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
