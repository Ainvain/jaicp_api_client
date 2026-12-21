# NLP Direct: клиент и проект

### NlpDirectClient

Клиент NLP Direct API проекта JAICP.

Методы:

- `from_transport(transport: HttpTransport, *, token: Secret | str) -> NlpDirectClient` — Создать клиент поверх готового транспорта.
- `async aclose() -> None` — Закрыть транспорт, если клиент создал его сам.

### NlpProjectService

Экспорт и импорт NLU-данных проекта.

Методы:

- `async export() -> NluProjectData` — Экспортировать NLU-данные проекта.
- `async import_data(data: NluProjectData) -> NluProjectData` — Импортировать NLU-данные проекта.

### NluProjectData

Экспорт/импорт NLU-данных проекта (ProjectExportImportData).

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `project` | `NluProjectInfo` | да | проект |
| `settings` | `ProjectSettings` | да | настройки |
| `intents` | `list[Intent]` | нет | интенты |
| `entities` | `list[NamedEntityWithRecords]` | нет | сущности |
| `enabled_system_entities` | `list[str]` | нет | включённые системные сущности |
| `speller_dictionary` | `list[SpellerEntry] \| None` | нет | словарь опечаток |
| `system_entities` | `list[NluSystemEntity] \| None` | нет | системные сущности |
| `faq` | `list[Any] \| None` | нет | FAQ |
| `skills` | `list[Any] \| None` | нет | навыки |

### NluProjectInfo

Сведения о проекте в экспорте NLU-данных.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `id` | `str` | да | идентификатор |
| `name` | `str` | да | имя |
| `folder` | `str` | да | папка |
