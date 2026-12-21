# Отчёты и аналитика

Reporter API v2 доступен через `PublicClient.reporter` по Bearer-токену:
справочники фильтров, выборки сессий, сообщений и клиентов, статистика, метки,
эксперименты и асинхронные отчёты. Готовый файл отчёта скачивается
веб-сессией через `WebClient.report_files`: для скачивания нужен cookie
веб-сессии, Bearer-токен получает `401`.

```python
import asyncio
import os
from datetime import UTC, datetime, timedelta
from jaicp_api_client import (
    BearerAuth,
    DateTimeRangeFilter,
    JaicpConfig,
    PublicClient,
    ReportGenerationError,
    ReportRequest,
    ReportSettings,
    WebClient,
    WebSessionAuth,
)

async def main() -> None:
    config = JaicpConfig.from_env()
    now = datetime.now(UTC)
    period = [
        DateTimeRangeFilter(key="MESSAGE_TIME", from_=now - timedelta(days=1), to=now)
    ]
    async with (
        PublicClient(
            config=config, auth=BearerAuth(os.environ["JAICP_TOKEN"])
        ) as public,
        WebClient(
            config=config,
            auth=WebSessionAuth(
                os.environ["JAICP_EMAIL"], os.environ["JAICP_PASSWORD"]
            ),
        ) as web,
    ):
        summary = await public.reporter.automation_report(
            now - timedelta(days=1), now, project_short_name="demo-project"
        )
        print("Сессий:", summary.total_sessions, "доля без перевода:", summary.share)

        handle = await public.reporter.create_sessions_report(
            ReportRequest(
                filters=period,
                settings=ReportSettings(file_type="XLSX", with_header=True),
            ),
            project_short_name="demo-project",
        )
        try:
            task = await public.reporter.wait_for_report(handle.request_id, timeout=120)
        except ReportGenerationError as exc:
            print("Отчёт не сформирован:", exc.status)
        else:
            report_file = await web.report_files.download(task)
            table = report_file.parse()
            # Строки отчёта содержат пользовательские данные — не логируйте их.
            print("Колонок:", len(table.headers), "строк:", len(table.rows))

asyncio.run(main())
```

## Асинхронные отчёты

- `create_sessions_report`, `create_messages_report`,
  `create_clients_report` и `create_daily_report` отвечают `200` с пустым
  телом и заголовком `Z-Request-id`; клиент возвращает `ReportHandle` с
  `request_id`.
- `wait_for_report(request_id, timeout=300.0, poll_interval=1.0)` опрашивает
  Async API через long polling, возвращает `ReportTask` при статусе
  `COMPLETED` и поднимает `ReportGenerationError` при `FAILED`, `STOPPED`
  или `DELETED`, `ReportPlatformError` при ошибке события или неизвестном
  статусе и `ReportTimeoutError` по таймауту.
- `list_tasks`, `get_task`, `delete_task` работают с задачами отчётов;
  `delete_completed_tasks` удаляет завершённые задачи всего аккаунта, а не
  только текущего клиента.
- `ReportSettings`: `file_type` — `XLSX` или `CSV` (обязателен),
  `with_header`, `delimiter` (один символ для CSV), `date_time_format`.
- `ReportFile.parse()` разбирает CSV и XLSX в `ReportTable` с `headers` и
  `rows`. Формат можно переопределить аргументами `parse()`.

## Выборки, статистика и фильтры

- Выборки: `sessions`, `messages`, `clients` возвращают типизированные
  страницы (`SessionsPage`, `MessagesPage`, `ClientsPage`) с `paging` и
  `filter_set_id`; `session_stats`, `message_stats`,
  `switched_sessions`, `unique_clients` — статистику.
- Фильтры: `DateTimeRangeFilter`, `TextFilter`, `CheckboxFilter`,
  `RadioFilter`, `TreeFilter`, `NumericRangeFilter`, `CompositeFilter`,
  `CustomFieldsInResponseFilter`. Даты сериализуются в
  `YYYY-MM-DDTHH:MM:SS.mmmZ`. Справочники: `list_filters`,
  `filter_options`, `interval_filter_options`.
- `automation_report` считает долю сессий без перевода на оператора двумя
  запросами `session_stats` с `TRANSFER_TO_OPERATOR` (`ANY` и
  `WITHOUT_TRANSFER`). Если сессий нет, `share` равен `None`. Разметка
  сценария `AUTOMATION_STATUS` (`YES`/`NO`/`UNDEFINED`) остаётся обычным
  фильтром.

## Метки и эксперименты

Метки сессий: `list_session_labels`, `create_session_label`,
`update_session_label`, `delete_session_label`. Метки сообщений:
`list_message_labels`, `get_message_label`, `create_message_label`,
`update_message_label`, `delete_message_label`. Эксперименты:
`list_experiments`, `create_experiment`, `stop_experiment`,
`delete_experiment`, `count_experiment_sessions`.

## Безопасность и совместимость

`ReportFile` и `ReportTable` скрывают содержимое в `repr`/`str`, но поля
`content`, `filename`, `headers` и `rows` его раскрывают. Файлы и строки
отчётов могут содержать персональные данные: не логируйте их и не печатайте
в вывод CI.

Reporter API проверен на облаке; на on-prem 2026.1 и 2026.2 набор методов и
форматы требуют проверки.
