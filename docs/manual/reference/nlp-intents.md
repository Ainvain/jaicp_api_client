# NLP Direct: интенты

### IntentsService

Операции над интентами через NLP Direct API.

Методы:

- `async list() -> list[IntentSummary]` — Получить список интентов проекта.
- `async get(intent_id: int) -> Intent` — Получить интент по идентификатору.
- `async get_by_paths(paths: Sequence[str]) -> list[Intent]` — Получить интенты по путям.
- `async search(criteria: IntentSearchCriteria) -> list[IntentSummary]` — Найти интенты по подстрокам полей.
- `async create(data: IntentCreate) -> Intent` — Создать интент.
- `async update(intent_id: int, data: IntentUpdate) -> IntentRecursiveUpdateResult` — Обновить интент через `recursive-update` (полная замена).
- `async delete(intent_ids: int | Sequence[int]) -> None` — Удалить один или несколько интентов.
- `async delete_by_paths(paths: Sequence[str]) -> None` — Удалить интенты по путям.
- `async export_file() -> bytes` — Скачать все интенты проекта файлом.
- `async import_file(data: bytes | Sequence[IntentCreate | Intent], *, strategy: str = 'overwrite') -> list[IntentSummary]` — Импортировать интенты из файла.
