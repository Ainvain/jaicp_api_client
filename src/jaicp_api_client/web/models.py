"""Модели недокументированных веб-эндпоинтов JAICP (envvars, secrets, сессия)."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import Field, field_validator

from jaicp_api_client.models.base import ApiModel, epoch_ms_to_datetime
from jaicp_api_client.secrets import Secret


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


class AccountRef(ApiModel):
    """Ссылка на доступный пользователю аккаунт."""

    account_id: int


class UserData(ApiModel):
    """Данные авторизованного пользователя из `check-authorized`."""

    account_id: int
    accounts: list[AccountRef] = Field(default_factory=list)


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
