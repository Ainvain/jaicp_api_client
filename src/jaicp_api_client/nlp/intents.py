"""Сервис интентов NLP Direct API."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

from jaicp_api_client.errors import ConfigurationError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.base import parse_into, parse_list_into
from jaicp_api_client.nlp.models import (
    Intent,
    IntentCreate,
    IntentRecursiveUpdateResult,
    IntentSearchCriteria,
    IntentSummary,
    IntentUpdate,
)
from jaicp_api_client.validation import (
    validate_intent_path,
    validate_positive_id,
    validate_positive_ids,
    validate_string_list,
)

type _IntentSummaries = list[IntentSummary]
type _Intents = list[Intent]

_WRITABLE_INTENT_FIELDS = (
    "path",
    "description",
    "answer",
    "customData",
    "enabled",
    "phrases",
    "patterns",
    "slots",
)


def _intent_paths(paths: Sequence[str]) -> list[str]:
    values = validate_string_list(paths, "paths")
    return [validate_intent_path(path) for path in values]


class IntentsService:
    """Операции над интентами через NLP Direct API."""

    def __init__(self, transport: HttpTransport) -> None:
        """Создать сервис поверх транспорта NLP Direct API.

        Args:
            transport: Транспорт с базовым URL, содержащим токен.
        """
        self._transport = transport

    async def list(self) -> _IntentSummaries:
        """Получить список интентов проекта.

        Returns:
            Краткие записи интентов.
        """
        data = await self._transport.request_json("GET", "/intents")
        return parse_list_into(IntentSummary, data)

    async def get(self, intent_id: int) -> Intent:
        """Получить интент по идентификатору.

        Args:
            intent_id: Идентификатор интента.

        Returns:
            Данные интента.
        """
        validate_positive_id(intent_id, "intent_id")
        data = await self._transport.request_json("GET", f"/intents/{intent_id}")
        return parse_into(Intent, data)

    async def get_by_paths(self, paths: Sequence[str]) -> _Intents:
        """Получить интенты по путям.

        Args:
            paths: Пути интентов, начинающиеся с `/`.

        Returns:
            Найденные интенты.
        """
        checked_paths = _intent_paths(paths)
        data = await self._transport.request_json(
            "GET",
            "/intents/get-by-paths",
            params={"paths": checked_paths},
        )
        return parse_list_into(Intent, data)

    async def search(self, criteria: IntentSearchCriteria) -> _IntentSummaries:
        """Найти интенты по подстрокам полей.

        Args:
            criteria: Критерии поиска; отправляются только заданные поля.

        Returns:
            Найденные интенты.
        """
        data = await self._transport.request_json(
            "POST",
            "/intents/search",
            json=criteria.model_dump(by_alias=True, exclude_unset=True),
        )
        return parse_list_into(IntentSummary, data)

    async def create(self, data: IntentCreate) -> Intent:
        """Создать интент.

        Args:
            data: Поля нового интента; `path` обязателен и начинается с `/`.

        Returns:
            Созданный интент.
        """
        validate_intent_path(data.path)
        payload = await self._transport.request_json(
            "POST",
            "/intents",
            json=data.model_dump(by_alias=True, exclude_unset=True),
        )
        return parse_into(Intent, payload)

    async def update(self, intent_id: int, data: IntentUpdate) -> IntentRecursiveUpdateResult:
        """Обновить интент через `recursive-update` (полная замена).

        Сначала читает текущий интент, затем отправляет все writable-поля с
        наложенными изменениями. Read-only `shared`, неизвестные поля ответа и
        отсутствующие в ответе `priority`/`classificationRules` не отправляются.

        Args:
            intent_id: Идентификатор интента.
            data: Изменяемые поля; отправляются только заданные.

        Returns:
            Результат каскадного обновления.
        """
        validate_positive_id(intent_id, "intent_id")
        updates = data.model_dump(by_alias=True, exclude_unset=True)
        if "path" in updates:
            path = updates["path"]
            if not isinstance(path, str):
                raise ConfigurationError("path: путь интента должен быть строкой")
            validate_intent_path(path)
        current = parse_into(
            Intent,
            await self._transport.request_json("GET", f"/intents/{intent_id}"),
        )
        current_dump = current.model_dump(by_alias=True, exclude_none=True)
        body: dict[str, Any] = {"id": intent_id}
        for field in _WRITABLE_INTENT_FIELDS:
            body[field] = current_dump.get(field)
        if current.priority is not None:
            body["priority"] = current.priority
        if current.classification_rules is not None:
            body["classificationRules"] = current_dump.get("classificationRules")
        body.update(updates)
        response = await self._transport.request_json(
            "POST",
            f"/intents/{intent_id}/recursive-update",
            json=body,
        )
        return parse_into(IntentRecursiveUpdateResult, response)

    async def delete(self, intent_ids: int | Sequence[int]) -> None:
        """Удалить один или несколько интентов.

        Args:
            intent_ids: Идентификатор или непустой список идентификаторов.
        """
        ids = validate_positive_ids(intent_ids, "intent_id")
        await self._transport.request(
            "POST",
            "/intents/delete-multiple",
            json=ids,
        )

    async def delete_by_paths(self, paths: Sequence[str]) -> None:
        """Удалить интенты по путям.

        Args:
            paths: Непустой список путей интентов.
        """
        checked_paths = _intent_paths(paths)
        await self._transport.request(
            "POST",
            "/intents/delete-multiple-by-paths",
            json=checked_paths,
        )

    async def export_file(self) -> bytes:
        """Скачать все интенты проекта файлом.

        Returns:
            Содержимое файла экспорта (JSON-массив интентов).
        """
        response = await self._transport.request(
            "GET",
            "/intents/export-file",
            headers={"Accept": "application/octet-stream"},
        )
        return response.content

    async def import_file(
        self,
        data: bytes | Sequence[IntentCreate | Intent],
        *,
        strategy: str = "overwrite",
    ) -> _IntentSummaries:
        """Импортировать интенты из файла.

        Внимание: стратегии импорта могут изменять или удалять существующие
        интенты проекта.

        Args:
            data: Готовые байты файла экспорта или последовательность моделей
                интентов (сериализуется в JSON-массив).
            strategy: Стратегия разрешения конфликтов.

        Returns:
            Краткие записи импортированных интентов.
        """
        if isinstance(data, bytes):
            payload = data
        else:
            items = [item.model_dump(by_alias=True, exclude_unset=True) for item in data]
            payload = json.dumps(items, ensure_ascii=False).encode("utf-8")
        response = await self._transport.request_json(
            "POST",
            "/intents/import",
            params={"strategy": strategy},
            files={"file": ("intents.json", payload, "application/json")},
        )
        return parse_list_into(IntentSummary, response)
