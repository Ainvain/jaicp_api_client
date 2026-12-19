"""Модели недокументированных веб-эндпоинтов JAICP (envvars, secrets, сессия)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic import Field, field_validator, model_validator

from jaicp_api_client.errors import ConfigurationError
from jaicp_api_client.models.base import ApiModel, epoch_ms_to_datetime
from jaicp_api_client.secrets import Secret
from jaicp_api_client.validation import (
    validate_log_stream_path,
    validate_test_widget_script_url,
)


class EnvVar(ApiModel):
    """Переменная среды проекта из editorbe."""

    account_id: int
    project_id: str
    env_var_name: str
    env_var_value: Secret
    creation_date: datetime
    update_date: datetime
    last_user_id: str
    exported: bool
    published: bool
    to_delete: bool

    @field_validator("creation_date", "update_date", mode="before")
    @classmethod
    def _parse_ms_date(cls, value: object) -> datetime:
        """Перевести epoch-мс платформы в `datetime` UTC."""
        if isinstance(value, datetime):
            return value
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise ValueError("дата должна быть числом миллисекунд")
        return datetime.fromtimestamp(value / 1000, tz=UTC)


class SecretMetadata(ApiModel):
    """Метаданные секрета проекта; значения платформа не возвращает."""

    account_id: int
    project_id: str
    secret_name: str
    creation_date: datetime
    update_date: datetime
    last_user_id: str

    @field_validator("creation_date", "update_date")
    @classmethod
    def _ensure_utc(cls, value: datetime) -> datetime:
        """Достроить UTC для даты без смещения и привести к UTC."""
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


class Account(ApiModel):
    """Доступный пользователю аккаунт из `check-authorized`.

    Поля с правами и именами могут быть чувствительными, поэтому в
    `repr`/`str` показывается только клиентская отметка `is_current`.
    """

    account_id: int
    account_short_name: str | None = None
    account_owner: bool | None = None
    account_verification_status: str | None = None
    country_iso_code: str | None = None
    permissions: list[str] = Field(default_factory=list)
    features: list[str] = Field(default_factory=list)
    # Any: форма элементов groups в разведке не проверена, сохраняем как есть.
    groups: list[Any] = Field(default_factory=list)
    # Клиентская отметка активного аккаунта веб-сессии, не поле платформы.
    is_current: bool = False

    @field_validator("account_id", mode="before")
    @classmethod
    def _require_positive_account_id(cls, value: object) -> int:
        """Принимать только положительный int, не `bool` и не строку."""
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError("account_id: ожидается положительное целое")
        return value

    @field_validator("account_owner", mode="before")
    @classmethod
    def _require_bool_owner(cls, value: object) -> bool | None:
        """Принимать для `accountOwner` только `bool` или `None`."""
        if value is None:
            return None
        if not isinstance(value, bool):
            raise ValueError("account_owner: ожидается логическое значение")
        return value

    @field_validator("permissions", "features", mode="before")
    @classmethod
    def _normalize_string_lists(cls, value: object) -> object:
        """Нормализовать `null` к пустому списку строк и проверить элементы."""
        if value is None:
            return []
        if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
            raise ValueError("ожидается список строк")
        return value

    @field_validator("groups", mode="before")
    @classmethod
    def _normalize_groups(cls, value: object) -> object:
        """Нормализовать `null` к пустому списку; элементы не проверяются."""
        if value is None:
            return []
        if not isinstance(value, list):
            raise ValueError("groups: ожидается список")
        return value

    @model_validator(mode="before")
    @classmethod
    def _strip_incoming_current_flags(cls, data: object) -> object:
        """Отбросить `isCurrent`/`is_current`, чтобы платформа не задала отметку."""
        if isinstance(data, dict):
            return {
                key: value for key, value in data.items() if key not in ("isCurrent", "is_current")
            }
        return data

    def __repr__(self) -> str:
        """Показать только безопасную клиентскую отметку."""
        return f"Account(is_current={self.is_current})"

    def __str__(self) -> str:
        """Строковое представление без идентификаторов и прав."""
        return self.__repr__()


# Совместимый алиас прежнего имени модели.
AccountRef = Account


class UserData(ApiModel):
    """Данные авторизованного пользователя из `check-authorized`."""

    account_id: int
    accounts: list[Account] = Field(default_factory=list)

    @field_validator("account_id", mode="before")
    @classmethod
    def _require_positive_account_id(cls, value: object) -> int:
        """Принимать только положительный int, не `bool` и не строку."""
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError("account_id: ожидается положительное целое")
        return value

    @field_validator("accounts", mode="before")
    @classmethod
    def _normalize_accounts(cls, value: object) -> object:
        """Нормализовать `null` к пустому списку аккаунтов."""
        if value is None:
            return []
        if not isinstance(value, list):
            raise ValueError("accounts: ожидается список")
        return value


class AuthorizedSession(ApiModel):
    """Частичная модель ответа `check-authorized`."""

    user_data: UserData


def _parse_content_date(value: object) -> datetime | None:
    """Перевести epoch-мс платформы в `datetime` UTC для content-моделей."""
    return epoch_ms_to_datetime(value)


class ContentFileInfo(ApiModel):
    """Краткие сведения о файле проекта из `content/tree`."""

    name: str
    last_modified: datetime | None = None
    has_local_changes: bool | None = None

    @field_validator("last_modified", mode="before")
    @classmethod
    def _parse_last_modified(cls, value: object) -> datetime | None:
        return _parse_content_date(value)


class ContentTree(ApiModel):
    """Дерево файлов проекта из `GET .../content/tree`."""

    main_file: str | None = None
    files: list[ContentFileInfo] = Field(default_factory=list)
    dependencies: list[ContentFileInfo] = Field(default_factory=list)
    system_dependencies: list[ContentFileInfo] = Field(default_factory=list)


class ContentFile(ApiModel):
    """Содержимое файла проекта из `content/file`."""

    name: str
    last_modified: datetime | None = None
    content: str

    @field_validator("last_modified", mode="before")
    @classmethod
    def _parse_last_modified(cls, value: object) -> datetime | None:
        return _parse_content_date(value)


class ServerLogEntry(ApiModel):
    """Запись серверного лога из потока `serverLogs`.

    Сообщение может содержать токены и персональные данные, поэтому не
    выводится в `repr`/`str`.
    """

    timestamp: datetime
    message: str

    @field_validator("timestamp", mode="before")
    @classmethod
    def _parse_timestamp(cls, value: object) -> datetime:
        """Принять ISO-строку или `datetime` и привести время к UTC."""
        if isinstance(value, datetime):
            parsed = value
        elif isinstance(value, str):
            try:
                parsed = datetime.fromisoformat(value)
            except ValueError:
                raise ValueError("timestamp должен быть строкой ISO или datetime") from None
        else:
            raise ValueError("timestamp должен быть строкой ISO или datetime")
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=UTC)
        try:
            return parsed.astimezone(UTC)
        except OverflowError:
            raise ValueError("timestamp выходит за допустимый диапазон") from None

    def __repr__(self) -> str:
        """Показать только время записи, скрывая сообщение и лишние поля."""
        return f"ServerLogEntry(timestamp={self.timestamp.isoformat()})"

    def __str__(self) -> str:
        """Строковое представление без сообщения и лишних полей."""
        return self.__repr__()


class ServerLogStream(ApiModel):
    """Параметры потока серверных логов из `serverLogs/watch`.

    Путь потока и идентификатор клиента не выводятся в `repr`/`str`.
    """

    log_stream_url: str
    bot_id: str | None = None
    client_id: str | None = None
    empty_client: bool = False

    @field_validator("log_stream_url", mode="before")
    @classmethod
    def _validate_log_stream_url(cls, value: object) -> str:
        """Проверить относительный путь потока логов без раскрытия значения."""
        if not isinstance(value, str):
            raise ValueError("log_stream_url: ожидается строка")
        try:
            return validate_log_stream_path(value)
        except ConfigurationError:
            raise ValueError("log_stream_url: недопустимый путь потока логов") from None

    @field_validator("empty_client", mode="before")
    @classmethod
    def _require_bool_empty_client(cls, value: object) -> bool:
        """Принимать для `emptyClient` только логическое значение."""
        if not isinstance(value, bool):
            raise ValueError("empty_client: ожидается логическое значение")
        return value

    def __repr__(self) -> str:
        """Показать только `bot_id` и `empty_client`."""
        return f"ServerLogStream(bot_id={self.bot_id!r}, empty_client={self.empty_client})"

    def __str__(self) -> str:
        """Строковое представление без пути потока и идентификатора клиента."""
        return self.__repr__()


class ServerLogBatch(ApiModel):
    """Пачка записей из ответа потока `serverLogs/v2`.

    Внутренняя модель разбора: сообщения не выводятся в `repr`/`str`.
    """

    common_logs: list[ServerLogEntry] = Field(default_factory=list)
    new_runtime_logs: list[ServerLogEntry] = Field(default_factory=list)

    def __repr__(self) -> str:
        """Показать только размеры списков записей."""
        return (
            f"ServerLogBatch(common_logs={len(self.common_logs)}, "
            f"new_runtime_logs={len(self.new_runtime_logs)})"
        )

    def __str__(self) -> str:
        """Строковое представление без сообщений записей."""
        return self.__repr__()


class TestWidget(ApiModel):
    """Ссылка на скрипт опубликованного тестового чат-виджета.

    URL скрипта содержит токен и не выводится в `repr`/`str`.
    """

    # Имя начинается с Test, но это модель, а не тест pytest.
    __test__ = False

    script_url: str

    @field_validator("script_url", mode="before")
    @classmethod
    def _validate_script_url(cls, value: object) -> str:
        """Проверить URL скрипта виджета без раскрытия значения."""
        if not isinstance(value, str):
            raise ValueError("script_url: ожидается строка")
        try:
            return validate_test_widget_script_url(value)
        except ConfigurationError:
            raise ValueError("script_url: недопустимый URL скрипта виджета") from None

    def __repr__(self) -> str:
        """Не показывать URL скрипта и токен виджета."""
        return "TestWidget()"

    def __str__(self) -> str:
        """Строковое представление без URL скрипта и токена."""
        return self.__repr__()


class TestWidgetMessage(ApiModel):
    """Сообщение бота из тестового чат-виджета.

    Текст, трассировка и лишние поля могут содержать пользовательские данные,
    поэтому не выводятся в `repr`/`str`.
    """

    # Имя начинается с Test, но это модель, а не тест pytest.
    __test__ = False

    text: str
    timestamp: datetime | None = None
    markup: str | None = None
    hidden_message: bool = False
    error_stacktrace: str | None = None

    @field_validator("timestamp", mode="before")
    @classmethod
    def _parse_timestamp(cls, value: object) -> datetime | None:
        """Перевести epoch-мс платформы в `datetime` UTC."""
        return epoch_ms_to_datetime(value)

    @field_validator("hidden_message", mode="before")
    @classmethod
    def _require_bool_hidden_message(cls, value: object) -> bool:
        """Принимать для `hiddenMessage` только логическое значение."""
        if not isinstance(value, bool):
            raise ValueError("hidden_message: ожидается логическое значение")
        return value

    def __repr__(self) -> str:
        """Показать только время сообщения, скрывая текст и лишние поля."""
        timestamp = self.timestamp.isoformat() if self.timestamp is not None else None
        return f"TestWidgetMessage(timestamp={timestamp!r})"

    def __str__(self) -> str:
        """Строковое представление без текста и лишних полей."""
        return self.__repr__()
