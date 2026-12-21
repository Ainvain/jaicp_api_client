# Серверные логи

Логи проекта читаются через веб-сессию: `WebClient.logs.watch` открывает
поток, а `iter_logs` отдаёт записи асинхронным итератором.

```python
import asyncio
import os
from jaicp_api_client import JaicpConfig, WebClient, WebSessionAuth

async def main() -> None:
    config = JaicpConfig.from_env()
    web_auth = WebSessionAuth(
        os.environ["JAICP_EMAIL"], os.environ["JAICP_PASSWORD"]
    )
    async with WebClient(config=config, auth=web_auth) as web:
        stream = await web.logs.watch("demo-project")
        # URL потока можно сохранить и передать в следующий запуск:
        # курсор хранится на сервере, повторное чтение отдаст новые записи.
        saved_url = stream.log_stream_url
        async with web.logs.iter_logs(saved_url, idle_timeout=60.0) as logs:
            async for entry in logs:
                # entry.message может содержать токены и персональные данные.
                print(entry.timestamp.isoformat())

asyncio.run(main())
```

`iter_logs` принимает как `ServerLogStream`, так и строку
`log_stream_url`. Повторный вызов с сохранённым URL (в том числе после
повторного входа) продолжает чтение с серверного курсора без повторов.
Новый `watch` создаёт новый поток, первый опрос которого может повторить
накопленный сервером буфер старых записей.

## Long polling и завершение

- Поток работает как long polling: если новых записей нет, сервер держит
  запрос около 30 секунд и отвечает `200` с пустыми списками
  `{"commonLogs":[],"newRuntimeLogs":[]}`.
- `idle_timeout` (по умолчанию 60 секунд) — сколько допустимо ждать без
  новых записей. По истечении итератор штатно завершается без исключения,
  поэтому цикл `async for` заканчивается сам.
- `aclose()` или выход из `async with` закрывают итератор на стороне
  клиента: активный запрос отменяется, новые запросы не отправляются. API
  закрытия потока на сервере нет.
- Останавливайтесь между пачками, а не во время ожидания. При `aclose` или
  `idle_timeout` во время long-poll соединение клиента закрывается, но
  сервер может ещё удерживать запрос до своего окна (~30 секунд). Следующая
  пачка может уйти в отменённый запрос и сдвинуть курсор, тогда повторный
  `GET` по сохранённому URL её уже не вернёт.
- Если остановиться внутри уже полученной пачки, необработанные записи этой
  пачки теряются: курсор на сервере сдвинут при выдаче пачки.

## Безопасность

- Сообщения логов могут содержать токены и персональные данные.
  `ServerLogEntry` скрывает `message` из `repr`/`str`, но `model_dump()` и
  `model_dump_json()` его раскрывают — не логируйте дампы.
- `ServerLogStream` скрывает `log_stream_url` и `client_id` из `repr`/`str`.
- `log_stream_url` содержит идентификаторы аккаунта и потока: он попадает в
  debug-лог транспорта и в `ApiError.url`/`str(ApiError)`.
- Доступна только веб-сессия: Bearer-токен публичного API на
  `/restapi/serverLogs/*` получает `401`.
- Endpoints логов недокументированы и могут меняться между сборками; на
  on-prem их наличие и формат не проверялись.
