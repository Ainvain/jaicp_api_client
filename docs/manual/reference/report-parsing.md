# Разбор файлов отчётов

### parse_report

`parse_report(content: bytes, *, file_type: str | None = None, delimiter: str = ',', with_header: bool = True) -> ReportTable` — Разобрать содержимое CSV- или XLSX-отчёта.

### ReportTable

Таблица отчёта.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `headers` | `tuple[str, ...]` | да | заголовки колонок |
| `rows` | `tuple[tuple[str, ...], ...]` | да | строки отчёта |
