"""Экспорт и импорт архива проекта (недокументированные endpoints editorbe)."""

from __future__ import annotations

from pathlib import Path

from jaicp_api_client.errors import ConfigurationError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.validation import validate_path_segment
from jaicp_api_client.web.account import AccountResolver


class ProjectBackupService:
    """Резервная копия проекта: экспорт zip и импорт архива.

    Внимание: импорт заменяет содержимое проекта архивом. Архив не шифруется и
    может содержать значения переменных среды с `isExported: true` — храните
    его как секрет.
    """

    def __init__(self, transport: HttpTransport, account: AccountResolver) -> None:
        """Создать сервис поверх транспорта веб-контура.

        Args:
            transport: транспорт контура `web`.
            account: резолвер `accountId` текущей сессии.
        """
        self._transport = transport
        self._account = account

    def _base(self, account_id: int, project_segment: str) -> str:
        return f"/api/editorbe/accounts/{account_id}/projects/{project_segment}/content"

    async def export_project(self, project_short_name: str) -> bytes:
        """Скачать архив проекта.

        Args:
            project_short_name: short name проекта.

        Returns:
            Байты zip-архива.
        """
        project_segment = validate_path_segment(project_short_name, "project_short_name")
        account_id = await self._account.resolve()
        response = await self._transport.request(
            "GET",
            f"{self._base(account_id, project_segment)}/export",
            headers={"Accept": "application/octet-stream"},
        )
        return response.content

    async def export_to_file(self, project_short_name: str, path: Path) -> Path:
        """Скачать архив проекта в файл.

        Args:
            project_short_name: short name проекта.
            path: путь для записи; ошибки файловой системы (`OSError`)
                пробрасываются как есть.

        Returns:
            Путь записанного файла.
        """
        data = await self.export_project(project_short_name)
        path.write_bytes(data)
        return path

    async def import_project(
        self,
        project_short_name: str,
        archive: bytes | Path,
        *,
        commit: bool = False,
    ) -> None:
        """Импортировать архив в проект; содержимое проекта заменяется.

        Args:
            project_short_name: short name проекта.
            archive: байты архива или путь к файлу.
            commit: передать платформе признак коммита изменений.

        Raises:
            ConfigurationError: пустой short name или отсутствующий файл архива.
        """
        project_segment = validate_path_segment(project_short_name, "project_short_name")
        if isinstance(archive, Path):
            if not archive.is_file():
                raise ConfigurationError("archive: файл архива не найден")
            data = archive.read_bytes()
            filename = archive.name
        else:
            data = archive
            filename = "project.zip"
        account_id = await self._account.resolve()
        await self._transport.request_json(
            "POST",
            f"{self._base(account_id, project_segment)}/import",
            params={"commit": "true" if commit else "false"},
            files={"file": (filename, data, "application/zip")},
        )
