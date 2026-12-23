# MCP-сервер

Пакет `mcp_server` — тонкий адаптер над публичным API `jaicp_api_client` для
MCP-клиентов (IDE, AI-агентов). Он регистрирует инструменты проектов,
каналов, переменных и секретов, NLP Direct, публикации, логов, отчётов и
Chat API. Ядро библиотеки от MCP не зависит.

## Установка и запуск

Нужны Python 3.12+ и extra `mcp`:

```bash
pip install "jaicp-api-client[mcp] @ git+https://github.com/Ainvain/jaicp_api_client"
```

Основной режим — stdio:

```bash
jaicp-mcp
```

Также доступен `python -m mcp_server`. Для удалённых или веб-клиентов есть
streamable HTTP:

```bash
jaicp-mcp --transport streamable-http --host 127.0.0.1 --port 8000
```

У HTTP-транспорта нет встроенной аутентификации: по умолчанию он слушает
`127.0.0.1`. Не открывайте порт наружу без сетевой изоляции.

Пример конфигурации MCP-клиента:

```json
{
  "mcpServers": {
    "jaicp": {
      "command": "jaicp-mcp",
      "env": {
        "JAICP_BASE_URL": "https://<host>",
        "JAICP_TOKEN": "<token>",
        "JAICP_EMAIL": "<email>",
        "JAICP_PASSWORD": "<password>"
      }
    }
  }
}
```

Если extra `mcp` не установлен, команда завершается с кодом 2 и подсказывает
команду установки.

## Переменные окружения

| Переменная | Назначение |
|---|---|
| `JAICP_BASE_URL` | базовый URL публичного и веб-API, обязательна |
| `JAICP_WEB_BASE_URL` | отдельный URL веб-контура |
| `JAICP_CHAT_BASE_URL` | отдельный хост Chat API для channel-режима |
| `JAICP_CA_BUNDLE` | PEM-файл корпоративного CA |
| `JAICP_TOKEN` | Bearer публичного API и unified Chat API |
| `JAICP_EMAIL`, `JAICP_PASSWORD` | веб-сессия |
| `JAICP_NLP_TOKEN` + `JAICP_NLP_PROJECT` | токен NLP Direct для одного проекта |
| `JAICP_CHAT_TOKEN` | токен канала Chat API |
| `JAICP_CHAT_UNIFIED` | `true`/`false`, `1`/`0`, `yes`/`no` — unified Chat API |

`JAICP_NLP_TOKEN` и `JAICP_NLP_PROJECT` задаются только вместе. Если пара не
задана, токен NLP Direct получается через веб-сессию для каждого проекта.
Токены проверяются лениво при первом вызове соответствующего домена.

## Инструменты

- **Проекты:** `projects_list`, `projects_get`,
  `projects_get_by_short_name`, `projects_create`, `projects_update`,
  `projects_clone`, `projects_delete`.
- **Каналы:** `channels_list`, `channels_get`, `channels_get_by_bot_id`,
  `channels_create`, `channels_update`, `channels_delete`.
- **Настройки:** `envvars_list`, `envvars_create`, `envvars_update`,
  `envvars_delete`, `envvars_apply`, `secrets_list`, `secrets_create`,
  `secrets_update`, `secrets_delete`.
- **NLP Direct:** `intents_list`, `intents_get`, `intents_create`,
  `intents_update`, `intents_delete`, `intents_search`, `entities_list`,
  `entities_get`, `entities_create`, `entities_update`, `entities_delete`,
  `entity_records_list`, `entity_records_replace`, `training_status`,
  `training_start`, `inference_simple`, `inference_run`,
  `inference_analyze`, `entities_lookup`.
- **Публикация:** `deploy_start` возвращает `request_id`; `deploy_status`
  коротко опрашивает статус (до 1 секунды) и возвращает `pending`,
  безопасные поля результата или типизированную ошибку с `issues` /
  `test_errors`.
- **Логи:** `logs_watch` открывает поток и возвращает непрозрачный
  `stream_id`; `logs_read` читает записи (`idle_timeout` до 25 секунд).
  URL потока наружу не отдаётся, известные секреты в сообщениях маскируются.
- **Отчёты:** `reports_automation`, `reports_start`, `reports_status`,
  `reports_download`, `reports_list_tasks`. `reports_start(kind=...)`:
  `sessions`, `messages`, `clients`, `daily` (для `daily` нужен
  `report_date`); скачивание возвращает заголовки и строки таблицы.
- **Chat API:** `chat_send`, `chat_send_async`, `chat_events`, `chat_history`,
  `chat_get_state`, `chat_save_state`.

Словари-аргументы (`payload`, `records`, `filters`, `state`, `data`) следуют
моделям из [справочника](reference/README.md). Значения секретов передаются
строками: JSON-подобные строки (например, `value='{"a": 1}'` или JSON
сервисного аккаунта) сохраняются как строки.

## Безопасность и таймауты

- Секреты из окружения, а также значения, созданные через
  `envvars_create`/`envvars_update`/`secrets_create`/`secrets_update` и
  `access_token` каналов, маскируются в логах и не возвращаются в ответах.
- `ApiError.body`, `DeployError.output`, `ChatError.error_message`,
  `ReportPlatformError.error_message` и сырые `payload`/`error` не попадают
  в ответы и stderr-логи. Логи сервера пишутся только в stderr.
- Сообщения логов, строки отчётов и текст диалогов могут содержать
  пользовательские данные — не пересылайте их в недоверенные места.
- Инструменты чтения помечены `readOnlyHint`, удаления — `destructiveHint`.
  `deploy_start`, `training_start` и `reports_start` не ждут завершения.
- `logs_read` при отсутствии записей может ждать до `idle_timeout`
  (по умолчанию 15, максимум 25 секунд); `chat_events` — long polling до
  `read_timeout` (обычно 30 секунд). Задайте таймаут вызова MCP-клиента с
  запасом. Отмена `logs_read` во время long-poll может привести к потере
  пачки (см. `docs/knowledge/logs.md`).
