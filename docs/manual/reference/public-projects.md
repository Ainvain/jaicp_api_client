# Публичный клиент и проекты

### PublicClient

Клиент публичного API JAICP: проекты, каналы, публикация и Async API.

Методы:

- `from_transport(transport: HttpTransport) -> PublicClient` — Создать клиент поверх готового транспорта.
- `async aclose() -> None` — Закрыть транспорт, если клиент создал его сам.

### ProjectService

Операции над проектами через публичный Project API.

Методы:

- `async list(*, page: int = 0, size: int = 20, sort_by: ProjectSortField | None = None, descending: bool = False) -> ProjectList` — Получить страницу проектов.
- `async get(project_id: int) -> Project` — Получить проект по числовому id.
- `async get_by_short_name(short_name: str) -> Project` — Получить проект по short name.
- `async create(payload: ProjectCreate) -> Project` — Создать проект.
- `async update(project_id: int, payload: ProjectUpdate) -> Project` — Изменить проект: отправляются только поля `ProjectUpdate`.
- `async delete(project_id: int) -> Project` — Удалить проект.
- `async clone(project_id: int, name: str) -> Project` — Клонировать проект.
