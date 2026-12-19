"""Сервис файлов проекта через недокументированный веб-API editorbe.

Эндпоинты `content/tree`, `content/file`, `content/push` не входят в публичную
документацию и могут меняться между сборками.
"""

from __future__ import annotations

from jaicp_api_client.errors import ConfigurationError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.base import parse_into
from jaicp_api_client.validation import validate_file_path, validate_path_segment
from jaicp_api_client.web.account import AccountResolver
from jaicp_api_client.web.models import ContentFile, ContentTree


class ProjectContentService:
    """Файлы проекта локального контура: дерево, чтение, запись, удаление, push."""

    def __init__(self, transport: HttpTransport, account: AccountResolver) -> None:
        """Создать сервис поверх транспорта веб-контура.

        Args:
            transport: транспорт контура `web`.
            account: резолвер `accountId` текущей сессии.
        """
        self._transport = transport
        self._account = account

    async def _content_base(self, project_short_name: str) -> str:
        segment = validate_path_segment(project_short_name, "project_short_name")
        account_id = await self._account.resolve()
        return f"/api/editorbe/accounts/{account_id}/projects/{segment}/content"

    async def tree(self, project_short_name: str) -> ContentTree:
        """Получить дерево файлов проекта.

        Args:
            project_short_name: short name проекта.

        Returns:
            Дерево файлов проекта.

        Raises:
            ConfigurationError: недопустимое имя проекта.
            ModelDecodeError: ответ не соответствует модели `ContentTree`.
        """
        base = await self._content_base(project_short_name)
        data = await self._transport.request_json("GET", f"{base}/tree")
        return parse_into(ContentTree, data)

    async def read_file(self, project_short_name: str, file_path: str) -> ContentFile:
        """Прочитать файл проекта.

        Args:
            project_short_name: short name проекта.
            file_path: Абсолютный путь файла в проекте, начинающийся с `/`.

        Returns:
            Имя, время изменения и содержимое файла.

        Raises:
            ConfigurationError: недопустимое имя проекта или путь файла.
            ModelDecodeError: ответ не соответствует модели `ContentFile`.
        """
        checked_path = validate_file_path(file_path)
        base = await self._content_base(project_short_name)
        data = await self._transport.request_json(
            "GET", f"{base}/file", params={"file": checked_path}
        )
        return parse_into(ContentFile, data)

    async def write_file(
        self,
        project_short_name: str,
        file_path: str,
        content: str,
        *,
        force: bool = False,
    ) -> ContentFile:
        """Записать файл в проект.

        Внимание: метод изменяет файлы проекта; для фиксации изменений в
        истории выполните `push` и затем публикацию в канал.

        Args:
            project_short_name: short name проекта.
            file_path: Абсолютный путь файла в проекте, начинающийся с `/`.
            content: Содержимое файла (может быть пустым).
            force: Принудительно перезаписать файл.

        Returns:
            Записанный файл из ответа платформы.

        Raises:
            ConfigurationError: недопустимый путь/имя проекта или тип аргументов.
            ModelDecodeError: ответ не соответствует модели `ContentFile`.
        """
        checked_path = validate_file_path(file_path)
        if not isinstance(content, str):
            raise ConfigurationError("content: ожидается строка")
        if not isinstance(force, bool):
            raise ConfigurationError("force: ожидается логическое значение")
        base = await self._content_base(project_short_name)
        data = await self._transport.request_json(
            "POST",
            f"{base}/file",
            params={"file": checked_path, "force": "true" if force else "false"},
            json={"name": checked_path, "content": content},
        )
        return parse_into(ContentFile, data)

    async def delete_file(self, project_short_name: str, file_path: str) -> None:
        """Удалить файл из проекта.

        Внимание: метод изменяет проект; для фиксации изменений выполните
        `push`.

        Args:
            project_short_name: short name проекта.
            file_path: Абсолютный путь файла в проекте, начинающийся с `/`.

        Raises:
            ConfigurationError: недопустимое имя проекта или путь файла.
        """
        checked_path = validate_file_path(file_path)
        base = await self._content_base(project_short_name)
        await self._transport.request_json("DELETE", f"{base}/file", params={"file": checked_path})

    async def push(self, project_short_name: str, message: str) -> None:
        """Зафиксировать изменения файлов проекта коммитом.

        Внимание: метод изменяет проект (создаёт коммит `commitMessage`).

        Args:
            project_short_name: short name проекта.
            message: Непустое сообщение коммита.

        Raises:
            ConfigurationError: недопустимое имя проекта или пустое сообщение.
        """
        if not isinstance(message, str) or not message.strip():
            raise ConfigurationError("message: значение не может быть пустым")
        base = await self._content_base(project_short_name)
        await self._transport.request_json("POST", f"{base}/push", json={"commitMessage": message})
