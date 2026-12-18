"""Сервис переменных среды проекта (недокументированные endpoints editorbe)."""

from __future__ import annotations

from jaicp_api_client.errors import NotFoundError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.base import parse_list_into
from jaicp_api_client.secrets import Secret
from jaicp_api_client.validation import (
    reveal_secret_value,
    validate_path_segment,
)
from jaicp_api_client.web.account import AccountResolver
from jaicp_api_client.web.models import EnvVar


class EnvVarsService:
    """Переменные среды проекта: черновик изменений и публикация через `apply`.

    Изменения переменных публикуются платформой только после `PUT .../envvars/apply`.
    По умолчанию сервис не применяет их автоматически (`auto_apply=False`).
    """

    def __init__(
        self,
        transport: HttpTransport,
        account: AccountResolver,
        *,
        auto_apply: bool = False,
    ) -> None:
        """Создать сервис поверх транспорта веб-контура.

        Args:
            transport: транспорт контура `web`.
            account: резолвер `accountId` текущей сессии.
            auto_apply: вызывать `apply` после каждой мутации по умолчанию.
        """
        self._transport = transport
        self._account = account
        self._auto_apply = auto_apply

    def _base(self, account_id: int, project_segment: str) -> str:
        return f"/api/editorbe/accounts/{account_id}/projects/{project_segment}/envvars"

    async def list(self, project_short_name: str) -> list[EnvVar]:
        """Получить список переменных среды проекта.

        Args:
            project_short_name: short name проекта.

        Returns:
            Переменные с замаскированным значением (`Secret`) и флагами.
        """
        project_segment = validate_path_segment(project_short_name, "project_short_name")
        account_id = await self._account.resolve()
        data = await self._transport.request_json("GET", self._base(account_id, project_segment))
        return parse_list_into(EnvVar, data)

    async def create(
        self,
        project_short_name: str,
        name: str,
        value: Secret | str,
        *,
        is_exported: bool = False,
        auto_apply: bool | None = None,
    ) -> None:
        """Создать переменную среды.

        Args:
            project_short_name: short name проекта.
            name: имя переменной.
            value: значение (`Secret` или строка).
            is_exported: включать переменную в архив при экспорте.
            auto_apply: переопределить автоприменение сервиса.

        Raises:
            ConfigurationError: пустые аргументы.
            ApiError: ошибка платформы (в том числе переменная уже существует).
        """
        project_segment = validate_path_segment(project_short_name, "project_short_name")
        name_segment = validate_path_segment(name, "name")
        secret_value = reveal_secret_value(value, "value")
        account_id = await self._account.resolve()
        base = self._base(account_id, project_segment)
        await self._transport.request_json(
            "POST",
            f"{base}/{name_segment}",
            json={"envVarValue": secret_value, "isExported": is_exported},
        )
        await self._maybe_apply(base, auto_apply)

    async def update(
        self,
        project_short_name: str,
        name: str,
        value: Secret | str,
        *,
        is_exported: bool | None = None,
        auto_apply: bool | None = None,
    ) -> None:
        """Изменить переменную среды.

        Платформа сбрасывает `isExported` в `false`, если поле не передано,
        поэтому при `is_exported=None` сервис читает текущий список и сохраняет
        прежний флаг.

        Args:
            project_short_name: short name проекта.
            name: имя переменной.
            value: новое значение.
            is_exported: новый флаг экспорта или `None` — сохранить текущий.
            auto_apply: переопределить автоприменение сервиса.

        Raises:
            ConfigurationError: пустые аргументы.
            NotFoundError: переменная не найдена при `is_exported=None`.
            ApiError: ошибка платформы.
        """
        project_segment = validate_path_segment(project_short_name, "project_short_name")
        name_segment = validate_path_segment(name, "name")
        secret_value = reveal_secret_value(value, "value")
        account_id = await self._account.resolve()
        base = self._base(account_id, project_segment)

        exported = is_exported
        if exported is None:
            items = await self._transport.request_json("GET", base)
            current = next(
                (item for item in parse_list_into(EnvVar, items) if item.env_var_name == name),
                None,
            )
            if current is None:
                raise NotFoundError(
                    f"Переменная среды не найдена: {name}",
                    status_code=404,
                    method="GET",
                    url=base,
                )
            exported = current.exported

        await self._transport.request_json(
            "PUT",
            f"{base}/{name_segment}",
            json={"envVarValue": secret_value, "isExported": exported},
        )
        await self._maybe_apply(base, auto_apply)

    async def delete(
        self,
        project_short_name: str,
        name: str,
        *,
        auto_apply: bool | None = None,
    ) -> None:
        """Пометить переменную среды к удалению.

        Из списка переменная исчезает после `apply`.

        Args:
            project_short_name: short name проекта.
            name: имя переменной.
            auto_apply: переопределить автоприменение сервиса.
        """
        project_segment = validate_path_segment(project_short_name, "project_short_name")
        name_segment = validate_path_segment(name, "name")
        account_id = await self._account.resolve()
        base = self._base(account_id, project_segment)
        await self._transport.request_json("DELETE", f"{base}/{name_segment}")
        await self._maybe_apply(base, auto_apply)

    async def apply(self, project_short_name: str) -> None:
        """Опубликовать накопленные изменения переменных среды.

        Args:
            project_short_name: short name проекта.
        """
        project_segment = validate_path_segment(project_short_name, "project_short_name")
        account_id = await self._account.resolve()
        await self._transport.request_json(
            "PUT", f"{self._base(account_id, project_segment)}/apply"
        )

    async def _maybe_apply(self, base: str, auto_apply: bool | None) -> None:
        should_apply = self._auto_apply if auto_apply is None else auto_apply
        if should_apply:
            await self._transport.request_json("PUT", f"{base}/apply")
