# Переменные среды, секреты и резервная копия

### EnvVarsService

Переменные среды проекта: черновик изменений и публикация через `apply`.

Методы:

- `async list(project_short_name: str) -> list[EnvVar]` — Получить список переменных среды проекта.
- `async create(project_short_name: str, name: str, value: Secret | str, *, is_exported: bool = False, auto_apply: bool | None = None) -> None` — Создать переменную среды.
- `async update(project_short_name: str, name: str, value: Secret | str, *, is_exported: bool | None = None, auto_apply: bool | None = None) -> None` — Изменить переменную среды.
- `async delete(project_short_name: str, name: str, *, auto_apply: bool | None = None) -> None` — Пометить переменную среды к удалению.
- `async apply(project_short_name: str) -> None` — Опубликовать накопленные изменения переменных среды.

### SecretsService

Секреты проекта: запись, ротация и удаление; чтение только метаданных.

Методы:

- `async list(project_short_name: str) -> list[SecretMetadata]` — Получить имена и метаданные секретов проекта.
- `async create(project_short_name: str, name: str, value: Secret | str) -> None` — Создать секрет.
- `async update(project_short_name: str, name: str, value: Secret | str) -> None` — Изменить значение секрета (ротация).
- `async delete(project_short_name: str, name: str) -> None` — Удалить секрет.

### ProjectBackupService

Резервная копия проекта: экспорт zip и импорт архива.

Методы:

- `async export_project(project_short_name: str) -> bytes` — Скачать архив проекта.
- `async export_to_file(project_short_name: str, path: Path) -> Path` — Скачать архив проекта в файл.
- `async import_project(project_short_name: str, archive: bytes | Path, *, commit: bool = False) -> None` — Импортировать архив в проект; содержимое проекта заменяется.

### EnvVar

Переменная среды проекта из editorbe.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `account_id` | `int` | да | идентификатор аккаунта |
| `project_id` | `str` | да | идентификатор проекта |
| `env_var_name` | `str` | да | имя переменной среды |
| `env_var_value` | `Secret` | да | значение переменной среды |
| `creation_date` | `datetime` | да | дата создания |
| `update_date` | `datetime` | да | дата обновления |
| `last_user_id` | `str` | да | идентификатор последнего пользователя |
| `exported` | `bool` | да | экспортируется |
| `published` | `bool` | да | опубликовано |
| `to_delete` | `bool` | да | помечено к удалению |

Поля типа `Secret` маскируются в `repr`/`str`; `model_dump()` и `model_dump_json()` раскрывают значения.

### SecretMetadata

Метаданные секрета проекта; значения платформа не возвращает.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `account_id` | `int` | да | идентификатор аккаунта |
| `project_id` | `str` | да | идентификатор проекта |
| `secret_name` | `str` | да | имя секрета |
| `creation_date` | `datetime` | да | дата создания |
| `update_date` | `datetime` | да | дата обновления |
| `last_user_id` | `str` | да | идентификатор последнего пользователя |
