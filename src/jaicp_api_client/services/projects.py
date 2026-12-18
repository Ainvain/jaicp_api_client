"""Сервис Project API: проекты JAICP."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from jaicp_api_client.errors import ConfigurationError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.base import parse_into
from jaicp_api_client.models.enums import ProjectSortField
from jaicp_api_client.models.project import (
    Project,
    ProjectCreate,
    ProjectList,
    ProjectUpdate,
)
from jaicp_api_client.validation import validate_path_segment, validate_positive_id


def _sort_key(field: ProjectSortField) -> Any:
    def time_key(project: Project) -> datetime:
        value = project.last_modification_time
        if value is None:
            return datetime.min.replace(tzinfo=UTC)
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)

    if field is ProjectSortField.SHORT_NAME:
        return lambda project: project.short_name.casefold()
    if field is ProjectSortField.NAME:
        return lambda project: project.name.casefold()
    return time_key


class ProjectService:
    """Операции над проектами через публичный Project API."""

    def __init__(self, transport: HttpTransport) -> None:
        """Создать сервис поверх транспорта публичного контура.

        Args:
            transport: транспорт контура `public`.
        """
        self._transport = transport

    async def list(
        self,
        *,
        page: int = 0,
        size: int = 20,
        sort_by: ProjectSortField | None = None,
        descending: bool = False,
    ) -> ProjectList:
        """Получить страницу проектов.

        Сортировка выполняется на клиенте в пределах запрошенной страницы:
        платформа отвергает серверную сортировку. Строки сравниваются без
        учёта регистра, время — по моменту изменения.

        Args:
            page: номер страницы с нуля.
            size: размер страницы, не меньше 1.
            sort_by: поле сортировки или `None` — порядок платформы.
            descending: обратный порядок; допустим только с `sort_by`.

        Returns:
            Проекты страницы и параметры пагинации.

        Raises:
            ConfigurationError: неверная пагинация или `descending` без `sort_by`.
            ApiError: ошибка платформы.
        """
        if page < 0:
            raise ConfigurationError("page: значение не может быть отрицательным")
        if size < 1:
            raise ConfigurationError("size: значение должно быть положительным")
        if descending and sort_by is None:
            raise ConfigurationError("descending: требует указанного sort_by")
        field: ProjectSortField | None = None
        if sort_by is not None:
            try:
                field = ProjectSortField(sort_by)
            except ValueError:
                raise ConfigurationError(f"sort_by: неизвестное поле {sort_by!r}") from None
        data = await self._transport.request_json(
            "GET", "/api/v1/projects", params={"page": page, "size": size}
        )
        result = parse_into(ProjectList, data)
        if field is None:
            return result
        projects = sorted(result.projects, key=_sort_key(field), reverse=descending)
        return result.model_copy(update={"projects": projects})

    async def get(self, project_id: int) -> Project:
        """Получить проект по числовому id.

        Args:
            project_id: идентификатор проекта.

        Returns:
            Проект.
        """
        validate_positive_id(project_id, "project_id")
        data = await self._transport.request_json("GET", f"/api/v1/projects/{project_id}")
        return parse_into(Project, data)

    async def get_by_short_name(self, short_name: str) -> Project:
        """Получить проект по short name.

        Args:
            short_name: короткое имя проекта.

        Returns:
            Проект.

        Raises:
            ConfigurationError: недопустимое значение сегмента пути.
        """
        segment = validate_path_segment(short_name, "short_name")
        data = await self._transport.request_json(
            "GET", f"/api/v1/projects/{segment}/by-project-short-name"
        )
        return parse_into(Project, data)

    async def create(self, payload: ProjectCreate) -> Project:
        """Создать проект.

        Args:
            payload: поля нового проекта; обязателен только `name`.

        Returns:
            Созданный проект.
        """
        data = await self._transport.request_json(
            "POST",
            "/api/v1/projects",
            json=payload.model_dump(by_alias=True, exclude_unset=True),
        )
        return parse_into(Project, data)

    async def update(self, project_id: int, payload: ProjectUpdate) -> Project:
        """Изменить проект: отправляются только поля `ProjectUpdate`.

        Args:
            project_id: идентификатор проекта.
            payload: новые значения.

        Returns:
            Обновлённый проект.
        """
        validate_positive_id(project_id, "project_id")
        data = await self._transport.request_json(
            "PUT",
            f"/api/v1/projects/{project_id}",
            json=payload.model_dump(by_alias=True, exclude_unset=True),
        )
        return parse_into(Project, data)

    async def delete(self, project_id: int) -> Project:
        """Удалить проект.

        Args:
            project_id: идентификатор проекта.

        Returns:
            Удалённый проект.
        """
        validate_positive_id(project_id, "project_id")
        data = await self._transport.request_json("DELETE", f"/api/v1/projects/{project_id}")
        return parse_into(Project, data)

    async def clone(self, project_id: int, name: str) -> Project:
        """Клонировать проект.

        Args:
            project_id: идентификатор исходного проекта.
            name: имя копии.

        Returns:
            Новый проект.
        """
        validate_positive_id(project_id, "project_id")
        if not name.strip():
            raise ConfigurationError("name: имя копии не может быть пустым")
        data = await self._transport.request_json(
            "POST",
            f"/api/v1/projects/{project_id}/clone",
            params={"name": name},
        )
        return parse_into(Project, data)
