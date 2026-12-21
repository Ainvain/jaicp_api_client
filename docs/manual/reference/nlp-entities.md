# NLP Direct: сущности и словарь опечаток

### EntitiesService

Операции над сущностями и записями словарей NLP Direct API.

Методы:

- `async list(*, with_records_count: bool = False) -> list[NamedEntity]` — Получить список сущностей проекта.
- `async get(entity_id: int) -> NamedEntity` — Получить сущность по идентификатору.
- `async get_by_name(name: str) -> NamedEntityWithRecords` — Получить сущность с записями по имени.
- `async get_by_names(names: Sequence[str]) -> list[NamedEntity]` — Получить сущности по именам.
- `async all_names() -> list[str]` — Получить имена всех сущностей проекта.
- `async create(data: NamedEntityCreate) -> NamedEntity` — Создать сущность.
- `async update(entity_id: int, data: NamedEntityUpdate) -> NamedEntity` — Обновить сущность (read-merge-write).
- `async delete(entity_ids: int | Sequence[int]) -> None` — Удалить одну или несколько сущностей.
- `async delete_by_names(names: Sequence[str]) -> None` — Удалить сущности по именам.
- `async list_records(entity_id: int, *, page: int = 0, size: int = 20, search_query: str | None = None, client_id: str | None = None) -> EntityRecordsPage` — Получить страницу записей словаря по идентификатору сущности.
- `async create_record(entity_id: int, record: EntityRecordInput, *, client_id: str | None = None) -> EntityRecord` — Создать запись словаря.
- `async update_record(entity_id: int, record_id: int, record: EntityRecordInput, *, client_id: str | None = None) -> EntityRecord` — Изменить запись словаря.
- `async replace_records(entity_id: int, records: Sequence[EntityRecordInput], *, client_id: str | None = None) -> list[EntityRecord]` — Заменить все записи словаря.
- `async delete_records(entity_id: int, record_ids: int | Sequence[int], *, client_id: str | None = None) -> None` — Удалить одну или несколько записей словаря.
- `async upload_records_csv(entity_id: int, content: bytes, *, filename: str = 'records.csv') -> list[EntityRecord]` — Загрузить записи словаря из CSV-файла.
- `async list_records_by_name(name: str, *, page: int = 0, size: int = 20, search_query: str | None = None, client_id: str | None = None) -> EntityRecordsPage` — Получить страницу записей словаря по имени сущности.
- `async create_record_by_name(name: str, record: EntityRecordInput, *, client_id: str | None = None) -> EntityRecord` — Создать запись словаря по имени сущности.
- `async update_record_by_name(name: str, record_id: int, record: EntityRecordInput, *, client_id: str | None = None) -> EntityRecord` — Изменить запись словаря по имени сущности.
- `async replace_records_by_name(name: str, records: Sequence[EntityRecordInput], *, client_id: str | None = None) -> list[EntityRecord]` — Заменить все записи словаря по имени сущности.
- `async delete_records_by_name(name: str, record_ids: int | Sequence[int], *, client_id: str | None = None) -> None` — Удалить одну или несколько записей словаря по имени сущности.

### SpellerService

Чтение и загрузка словаря исправления опечаток.

Методы:

- `async get() -> list[SpellerEntry]` — Получить текущий словарь исправления опечаток.
- `async upload(entries: Sequence[SpellerEntry] | str) -> list[SpellerEntry]` — Загрузить словарь исправления опечаток.
