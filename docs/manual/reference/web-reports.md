# Файлы отчётов

### ReportFilesService

Скачивание файлов отчётов через веб-сессию.

Методы:

- `async download(task: ReportTask | str, *, file_type: str | None = None, with_header: bool | None = None, delimiter: str | None = None) -> ReportFile` — Скачать готовый файл отчёта.

### ReportFile

Скачанный файл отчёта.

Методы:

- `parse(*, file_type: str | None = None, with_header: bool | None = None, delimiter: str | None = None) -> ReportTable` — Разобрать содержимое файла в таблицу.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `content` | `bytes` | да | содержимое файла |
| `content_type` | `str \| None` | нет | тип содержимого |
| `filename` | `str \| None` | нет | имя файла |
| `file_type` | `str \| None` | нет | тип файла |
| `with_header` | `bool` | нет | с заголовком (по умолчанию `True`) |
| `delimiter` | `str` | нет | разделитель (по умолчанию `,`) |
