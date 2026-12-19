"""Сервис сущностей и записей словарей NLP Direct API."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from jaicp_api_client.errors import ConfigurationError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.base import parse_into, parse_list_into, parse_string_list
from jaicp_api_client.nlp.models import (
    EntityRecord,
    EntityRecordInput,
    EntityRecordsPage,
    NamedEntity,
    NamedEntityCreate,
    NamedEntityUpdate,
    NamedEntityWithRecords,
)
from jaicp_api_client.validation import (
    validate_path_segment,
    validate_positive_id,
    validate_positive_ids,
    validate_string_list,
)

type _Entities = list[NamedEntity]
type _Records = list[EntityRecord]
type _Names = list[str]

_WRITABLE_ENTITY_FIELDS = (
    "name",
    "type",
    "enabled",
    "priority",
    "noSpelling",
    "noMorph",
    "phoneticSearch",
    "fuzzySearch",
    "client",
)


def _record_body(record: EntityRecordInput, *, client_id: str | None = None) -> dict[str, Any]:
    body: dict[str, Any] = {"data": record.model_dump(by_alias=True, exclude_unset=True)}
    if client_id is not None:
        body["clientId"] = client_id
    return body


def _records_body(
    records: Sequence[EntityRecordInput], *, client_id: str | None = None
) -> dict[str, Any]:
    if isinstance(records, str | bytes):
        raise ConfigurationError("records: ожидается список записей")
    body: dict[str, Any] = {
        "data": [record.model_dump(by_alias=True, exclude_unset=True) for record in records]
    }
    if client_id is not None:
        body["clientId"] = client_id
    return body


def _list_params(
    page: int,
    size: int,
    search_query: str | None,
    client_id: str | None,
) -> dict[str, str | int]:
    if page < 0:
        raise ConfigurationError("page: значение не может быть отрицательным")
    if size < 1:
        raise ConfigurationError("size: значение должно быть положительным")
    params: dict[str, str | int] = {"page": page, "size": size}
    if search_query is not None:
        params["searchQuery"] = search_query
    if client_id is not None:
        params["clientId"] = client_id
    return params


class EntitiesService:
    """Операции над сущностями и записями словарей NLP Direct API."""

    def __init__(self, transport: HttpTransport) -> None:
        """Создать сервис поверх транспорта NLP Direct API.

        Args:
            transport: Транспорт с базовым URL, содержащим токен.
        """
        self._transport = transport

    async def list(self, *, with_records_count: bool = False) -> _Entities:
        """Получить список сущностей проекта.

        Args:
            with_records_count: Добавить в ответ число записей словаря.

        Returns:
            Список сущностей.
        """
        data = await self._transport.request_json(
            "GET",
            "/entities",
            params={"withRecordsCount": "true" if with_records_count else "false"},
        )
        return parse_list_into(NamedEntity, data)

    async def get(self, entity_id: int) -> NamedEntity:
        """Получить сущность по идентификатору.

        Args:
            entity_id: Идентификатор сущности.

        Returns:
            Данные сущности.
        """
        validate_positive_id(entity_id, "entity_id")
        data = await self._transport.request_json("GET", f"/entities/{entity_id}")
        return parse_into(NamedEntity, data)

    async def get_by_name(self, name: str) -> NamedEntityWithRecords:
        """Получить сущность с записями по имени.

        Args:
            name: Имя сущности.

        Returns:
            Сущность вместе с записями словаря.
        """
        segment = validate_path_segment(name, "name")
        data = await self._transport.request_json("GET", f"/entities-by-name/{segment}")
        return parse_into(NamedEntityWithRecords, data)

    async def get_by_names(self, names: Sequence[str]) -> _Entities:
        """Получить сущности по именам.

        Args:
            names: Непустой список имён сущностей.

        Returns:
            Найденные сущности.
        """
        checked = validate_string_list(names, "names")
        data = await self._transport.request_json(
            "GET", "/entities/get-by-names", params={"names": checked}
        )
        return parse_list_into(NamedEntity, data)

    async def all_names(self) -> _Names:
        """Получить имена всех сущностей проекта.

        Returns:
            Список имён.
        """
        data = await self._transport.request_json("GET", "/entities/all-names")
        return parse_string_list(data)

    async def create(self, data: NamedEntityCreate) -> NamedEntity:
        """Создать сущность.

        Args:
            data: Поля новой сущности.

        Returns:
            Созданная сущность.
        """
        response = await self._transport.request_json(
            "POST",
            "/entities",
            json=data.model_dump(by_alias=True, exclude_unset=True),
        )
        return parse_into(NamedEntity, response)

    async def update(self, entity_id: int, data: NamedEntityUpdate) -> NamedEntity:
        """Обновить сущность (read-merge-write).

        Сначала читает текущую сущность, затем отправляет `PUT` со всеми
        writable-полями; read-only `shared`, `hidden`, `itemsCount` и
        неизвестные поля не отправляются.

        Args:
            entity_id: Идентификатор сущности.
            data: Изменяемые поля; отправляются только заданные.

        Returns:
            Обновлённая сущность.
        """
        validate_positive_id(entity_id, "entity_id")
        current = parse_into(
            NamedEntity,
            await self._transport.request_json("GET", f"/entities/{entity_id}"),
        )
        current_dump = current.model_dump(by_alias=True, exclude_none=True)
        body: dict[str, Any] = {"id": entity_id}
        for field in _WRITABLE_ENTITY_FIELDS:
            body[field] = current_dump.get(field)
        body.update(data.model_dump(by_alias=True, exclude_unset=True))
        response = await self._transport.request_json("PUT", f"/entities/{entity_id}", json=body)
        return parse_into(NamedEntity, response)

    async def delete(self, entity_ids: int | Sequence[int]) -> None:
        """Удалить одну или несколько сущностей.

        Args:
            entity_ids: Идентификатор или непустой список идентификаторов.
        """
        ids = validate_positive_ids(entity_ids, "entity_id")
        await self._transport.request("POST", "/entities/delete-multiple", json=ids)

    async def delete_by_names(self, names: Sequence[str]) -> None:
        """Удалить сущности по именам.

        Args:
            names: Непустой список имён сущностей.
        """
        checked = validate_string_list(names, "names")
        await self._transport.request("POST", "/entities/delete-multiple-by-name", json=checked)

    async def list_records(
        self,
        entity_id: int,
        *,
        page: int = 0,
        size: int = 20,
        search_query: str | None = None,
        client_id: str | None = None,
    ) -> EntityRecordsPage:
        """Получить страницу записей словаря по идентификатору сущности.

        Args:
            entity_id: Идентификатор сущности.
            page: Номер страницы, начиная с 0.
            size: Размер страницы, не меньше 1.
            search_query: Фильтр записей по тексту.
            client_id: Идентификатор клиента.

        Returns:
            Страница записей словаря.
        """
        validate_positive_id(entity_id, "entity_id")
        params = _list_params(page, size, search_query, client_id)
        data = await self._transport.request_json(
            "GET", f"/entities/{entity_id}/records", params=params
        )
        return parse_into(EntityRecordsPage, data)

    async def create_record(
        self,
        entity_id: int,
        record: EntityRecordInput,
        *,
        client_id: str | None = None,
    ) -> EntityRecord:
        """Создать запись словаря.

        Args:
            entity_id: Идентификатор сущности.
            record: Поля новой записи.
            client_id: Идентификатор клиента (передаётся в теле).

        Returns:
            Созданная запись.
        """
        validate_positive_id(entity_id, "entity_id")
        data = await self._transport.request_json(
            "POST",
            f"/entities/{entity_id}/records",
            json=_record_body(record, client_id=client_id),
        )
        return parse_into(EntityRecord, data)

    async def update_record(
        self,
        entity_id: int,
        record_id: int,
        record: EntityRecordInput,
        *,
        client_id: str | None = None,
    ) -> EntityRecord:
        """Изменить запись словаря.

        Args:
            entity_id: Идентификатор сущности.
            record_id: Идентификатор записи.
            record: Новые поля записи.
            client_id: Идентификатор клиента (передаётся в теле).

        Returns:
            Обновлённая запись.
        """
        validate_positive_id(entity_id, "entity_id")
        validate_positive_id(record_id, "record_id")
        data = await self._transport.request_json(
            "PUT",
            f"/entities/{entity_id}/records/{record_id}",
            json=_record_body(record, client_id=client_id),
        )
        return parse_into(EntityRecord, data)

    async def replace_records(
        self,
        entity_id: int,
        records: Sequence[EntityRecordInput],
        *,
        client_id: str | None = None,
    ) -> _Records:
        """Заменить все записи словаря.

        Внимание: пустой список очищает словарь сущности.

        Args:
            entity_id: Идентификатор сущности.
            records: Новые записи (пустой список разрешён).
            client_id: Идентификатор клиента (передаётся в теле).

        Returns:
            Новые записи словаря.
        """
        validate_positive_id(entity_id, "entity_id")
        data = await self._transport.request_json(
            "PUT",
            f"/entities/{entity_id}/records",
            json=_records_body(records, client_id=client_id),
        )
        return parse_list_into(EntityRecord, data)

    async def delete_records(
        self,
        entity_id: int,
        record_ids: int | Sequence[int],
        *,
        client_id: str | None = None,
    ) -> None:
        """Удалить одну или несколько записей словаря.

        Args:
            entity_id: Идентификатор сущности.
            record_ids: Идентификатор или непустой список идентификаторов.
            client_id: Идентификатор клиента (query-параметр).
        """
        validate_positive_id(entity_id, "entity_id")
        ids = validate_positive_ids(record_ids, "record_id")
        params = {"clientId": client_id} if client_id is not None else None
        await self._transport.request(
            "POST",
            f"/entities/{entity_id}/records/delete-multiple",
            params=params,
            json=ids,
        )

    async def upload_records_csv(
        self,
        entity_id: int,
        content: bytes,
        *,
        filename: str = "records.csv",
    ) -> _Records:
        """Загрузить записи словаря из CSV-файла.

        Внимание: загрузка может заменить или дополнить записи словаря.

        Args:
            entity_id: Идентификатор сущности.
            content: Содержимое CSV-файла.
            filename: Имя файла в multipart-форме.

        Returns:
            Записи словаря после загрузки.
        """
        validate_positive_id(entity_id, "entity_id")
        data = await self._transport.request_json(
            "POST",
            f"/entities/{entity_id}/records/upload",
            params={"type": "zb-csv"},
            files={"file": (filename, content, "text/csv")},
        )
        return parse_list_into(EntityRecord, data)

    async def list_records_by_name(
        self,
        name: str,
        *,
        page: int = 0,
        size: int = 20,
        search_query: str | None = None,
        client_id: str | None = None,
    ) -> EntityRecordsPage:
        """Получить страницу записей словаря по имени сущности.

        Args:
            name: Имя сущности.
            page: Номер страницы, начиная с 0.
            size: Размер страницы, не меньше 1.
            search_query: Фильтр записей по тексту.
            client_id: Идентификатор клиента.

        Returns:
            Страница записей словаря.
        """
        segment = validate_path_segment(name, "name")
        params = _list_params(page, size, search_query, client_id)
        data = await self._transport.request_json(
            "GET", f"/entities-by-names/{segment}/records", params=params
        )
        return parse_into(EntityRecordsPage, data)

    async def create_record_by_name(
        self,
        name: str,
        record: EntityRecordInput,
        *,
        client_id: str | None = None,
    ) -> EntityRecord:
        """Создать запись словаря по имени сущности.

        Args:
            name: Имя сущности.
            record: Поля новой записи.
            client_id: Идентификатор клиента (передаётся в теле).

        Returns:
            Созданная запись.
        """
        segment = validate_path_segment(name, "name")
        data = await self._transport.request_json(
            "POST",
            f"/entities-by-names/{segment}/records",
            json=_record_body(record, client_id=client_id),
        )
        return parse_into(EntityRecord, data)

    async def update_record_by_name(
        self,
        name: str,
        record_id: int,
        record: EntityRecordInput,
        *,
        client_id: str | None = None,
    ) -> EntityRecord:
        """Изменить запись словаря по имени сущности.

        Args:
            name: Имя сущности.
            record_id: Идентификатор записи.
            record: Новые поля записи.
            client_id: Идентификатор клиента (передаётся в теле).

        Returns:
            Обновлённая запись.
        """
        segment = validate_path_segment(name, "name")
        validate_positive_id(record_id, "record_id")
        data = await self._transport.request_json(
            "PUT",
            f"/entities-by-names/{segment}/records/{record_id}",
            json=_record_body(record, client_id=client_id),
        )
        return parse_into(EntityRecord, data)

    async def replace_records_by_name(
        self,
        name: str,
        records: Sequence[EntityRecordInput],
        *,
        client_id: str | None = None,
    ) -> _Records:
        """Заменить все записи словаря по имени сущности.

        Внимание: пустой список очищает словарь сущности. Путь замены
        использует singular-форму `entities-by-name` (plural даёт 405).

        Args:
            name: Имя сущности.
            records: Новые записи (пустой список разрешён).
            client_id: Идентификатор клиента (передаётся в теле).

        Returns:
            Новые записи словаря.
        """
        segment = validate_path_segment(name, "name")
        data = await self._transport.request_json(
            "PUT",
            f"/entities-by-name/{segment}/records",
            json=_records_body(records, client_id=client_id),
        )
        return parse_list_into(EntityRecord, data)

    async def delete_records_by_name(
        self,
        name: str,
        record_ids: int | Sequence[int],
        *,
        client_id: str | None = None,
    ) -> None:
        """Удалить одну или несколько записей словаря по имени сущности.

        Args:
            name: Имя сущности.
            record_ids: Идентификатор или непустой список идентификаторов.
            client_id: Идентификатор клиента (query-параметр).
        """
        segment = validate_path_segment(name, "name")
        ids = validate_positive_ids(record_ids, "record_id")
        params = {"clientId": client_id} if client_id is not None else None
        await self._transport.request(
            "POST",
            f"/entities-by-names/{segment}/records/delete-multiple",
            params=params,
            json=ids,
        )
