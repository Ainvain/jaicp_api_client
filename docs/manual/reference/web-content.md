# Содержимое проекта и токен NLP

### ProjectContentService

Файлы проекта локального контура: дерево, чтение, запись, удаление, push.

Методы:

- `async tree(project_short_name: str) -> ContentTree` — Получить дерево файлов проекта.
- `async read_file(project_short_name: str, file_path: str) -> ContentFile` — Прочитать файл проекта.
- `async write_file(project_short_name: str, file_path: str, content: str, *, force: bool = False) -> ContentFile` — Записать файл в проект.
- `async delete_file(project_short_name: str, file_path: str) -> None` — Удалить файл из проекта.
- `async push(project_short_name: str, message: str) -> None` — Зафиксировать изменения файлов проекта коммитом.

### NlpTokenService

Чтение, ротация и отзыв токена NLP Direct текущей веб-сессии.

Методы:

- `async get(project_short_name: str) -> Secret` — Получить текущий токен NLP Direct (или выпустить, если его нет).
- `async create(project_short_name: str) -> Secret` — Выпустить новый токен NLP Direct, отозвав прежний.
- `async delete(project_short_name: str) -> None` — Отозвать действующий токен NLP Direct.

### ContentFile

Содержимое файла проекта из `content/file`.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `name` | `str` | да | имя |
| `last_modified` | `datetime \| None` | нет | время последнего изменения |
| `content` | `str` | да | содержимое файла |

### ContentFileInfo

Краткие сведения о файле проекта из `content/tree`.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `name` | `str` | да | имя |
| `last_modified` | `datetime \| None` | нет | время последнего изменения |
| `has_local_changes` | `bool \| None` | нет | есть локальные изменения |

### ContentTree

Дерево файлов проекта из `GET .../content/tree`.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `main_file` | `str \| None` | нет | главный файл |
| `files` | `list[ContentFileInfo]` | нет | файлы |
| `dependencies` | `list[ContentFileInfo]` | нет | зависимости |
| `system_dependencies` | `list[ContentFileInfo]` | нет | системные зависимости |
