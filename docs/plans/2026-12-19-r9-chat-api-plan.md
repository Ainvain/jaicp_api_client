# R9. Chat API — план

- Статус: done
- Дата: 2026-12-19
- Ревизия: 2 (по ревью плана: уточнены путь/маскирование токена, поведенческие
  тесты маскирования и from_transport, параметры деплоя E2E, null/edge-тесты,
  таймаут events, client_id в events, _require/403/get_state в unified E2E)
- Ревьювер: ревьювер планов (субагент)
- Ревью кода: approved (2026-12-19, отдельный финальный субагент)
- Вердикт: approved (2026-12-19, ревизия 2)
- Ветка: `feat/r9-chat-api` (правки на месте, в корне репозитория)
- Базовая ветка: `main`
- Дизайн: `docs/plans/2026-12-19-r9-chat-api-design.md`
- Команда тестов: `uv run pytest -m "not e2e" -q`

## Цель

Реализовать `ChatClient` для Chat API: синхронную/асинхронную отправку
(`send`, `send_async`), long-polling событий (`get_events`), историю
(`history`), состояние (`get_state`, `save_state`), оба режима авторизации
(channel-токен на `chat_base_url` и единый `MESSAGING_API` + `CHAT-API-TOKEN`
на `base_url`), типизированные модели/ошибки, безопасные `repr`/`str`,
unit/E2E-тесты и документацию. Вне рамок: GET-упрощённая отправка, статусы
сообщений, вебхуки, MCP (R10), новые зависимости; версия остаётся `0.0.1`.

## Архитектура (кратко)

- `errors.py` — `ChatError` и наследники.
- `models/chat.py` — модели ответов/запросов/событий/истории/состояния.
- `chat/client.py`, `chat/__init__.py` — `ChatClient` и режимы авторизации.
- `models/__init__.py`, корневой `__init__.py` — экспорты.
- `tests/unit/test_chat_*.py`, `tests/e2e/test_r9_e2e.py`, документация.

## Задачи

### T1. Ошибки Chat API

- Файлы: `src/jaicp_api_client/errors.py`, `tests/unit/test_chat_errors.py`
- Тест сначала (`test_chat_errors.py`):
  - `ChatError(JaicpError)` с `__init__(message, *, status_code=None,
    error_code=None, error_message=None)`; атрибуты доступны; `str` ==
    message; `repr` не содержит `status_code`/`error_code`/`error_message`;
  - наследники `ChatChannelNotFoundError`, `ChatStateNotFoundError`,
    `ChatValidationError`, `ChatPlatformError` наследуют `ChatError` без
    своего конструктора; `error_message="token=secret-text"` не попадает в
    `str`/`repr`;
  Run: `uv run pytest tests/unit/test_chat_errors.py -q` → FAIL `ImportError`.
- Реализация (`errors.py`, после `AccountSwitchError`): базовая иерархия;
  `super().__init__(message)`, поля только атрибутами.
- Run: `uv run pytest tests/unit/test_chat_errors.py -q` → PASS.
- Коммит: `feat(chat): add chat errors`

### T2. Модели ответа Chat API

- Файлы: `src/jaicp_api_client/models/chat.py`,
  `src/jaicp_api_client/models/__init__.py`,
  `tests/unit/test_chat_models.py`
- Тест сначала:
  - `ChatClientInfo` поля `first_name/last_name/user_pic`, `repr`/`str` ==
    `ChatClientInfo()`;
  - `ChatResponseData`: полный ответ бота со всеми наблюдаемыми полями
    (`nlpClass`, `confidence`, `answer`, `replies`, `newSessionStarted`,
    `transitionHistory`, `stateHistory`, `isNewClient`,
    `isNeedToSaveToReporter`, `endSession`, `messageTimestamp` epoch-мс →
    `datetime` UTC), кастомное `$response`-поле сохраняется в `model_extra`;
    `answer` обязателен; `confidence=True`/`messageTimestamp=True` →
    `ModelDecodeError`; `repr`/`str` == `ChatResponseData()`;
  - `ChatResponse`: поля `token` (Secret, скрыт), `client_id`, `question_id`,
    `data`, `timestamp` (naive и aware → UTC, `+03:00` приводится к UTC),
    `blockForm`, `status`, `endSession`; отсутствующие/`null` необязательные
    (`blockForm: null`, `status: null`, `transitionHistory: null`, `replies`
    по умолчанию `[]`) разбираются; `messageTimestamp` `0`/`None` → `None`,
    `True` → `ModelDecodeError`; `repr`/`str` ==
    `ChatResponse(timestamp=...)`, без текста/токена/данных;
  - `ChatQuestion`: непустой `question_id`; пустой/пробельный/не-строка →
    `ModelDecodeError`; `repr`/`str` == `ChatQuestion()`.
  Run: `uv run pytest tests/unit/test_chat_models.py -q` → FAIL `ImportError`.
- Реализация (`models/chat.py`): строгие хелперы `ChatInt`/`ChatFloat`/
  `ChatBool` (отказ `bool` для чисел, только `bool` для логических),
  `_parse_iso_utc` (naive → UTC, aware → `astimezone(UTC)`, ошибки →
  `ValueError`), `ChatResponseData`, `ChatResponse`, `ChatQuestion`,
  `ChatClientInfo`; реэкспорт в `models/__init__.py` (и `__all__`).
- Run: `uv run pytest tests/unit/test_chat_models.py -q` → PASS.
- Коммит: `feat(chat): add chat response models`

### T3. Модели запроса, событий, истории и состояния

- Файлы: `src/jaicp_api_client/models/chat.py`,
  `src/jaicp_api_client/models/__init__.py`,
  `tests/unit/test_chat_models.py`
- Тест сначала:
  - `ChatRequest`: поля `token`, `client_id`, `question_id`, `query`,
    `event`, `data`, `client_info`, `timestamp` (UTC), `status`, `cid`;
    `repr`/`str` == `ChatRequest(timestamp=...)` без query/токена;
  - `ChatEvent`: `timestamp` int (bool/строка → `ModelDecodeError`), `type`;
    `type="request"` → `event` — `ChatRequest`; `type="botResponse"` и
    `"humanResponse"` → `ChatResponse`; неизвестный `type` → `event` dict;
    `repr`/`str` == `ChatEvent(type=..., timestamp=...)`;
  - `ChatEventsPage`: `has_more` строго bool, `events`; `repr`/`str`
    `ChatEventsPage(has_more=..., events=<число>)`;
  - `ChatHistoryMessage`/`ChatHistoryPage`: разбор `botResponse`/`request`/
    `humanResponse` и неизвестного type → dict; `page_size`/`page_number`/
    `total` строгие int; `repr`/`str` без текста;
  - `ChatState` (`RootModel[dict[str, Any]]`): `.root`, `repr`/`str` ==
    `ChatState(key_count=<n>)`; `parse_chat_state(dict)` возвращает
    `ChatState`, не-dict → `ModelDecodeError`.
  Run: `uv run pytest tests/unit/test_chat_models.py -q` → FAIL.
- Реализация (`models/chat.py`): `ChatRequest`, `ChatEvent`,
  `ChatEventsPage`, `ChatHistoryMessage`, `ChatHistoryPage`, `ChatState`,
  `parse_chat_state`; `@model_validator(mode="before")` для выбора
  `ChatRequest`/`ChatResponse`/dict по `type`; реэкспорт в
  `models/__init__.py`.
- Run: `uv run pytest tests/unit/test_chat_models.py -q` → PASS.
- Коммит: `feat(chat): add chat event history state models`

### T4. `ChatClient`: режимы авторизации, `send` и перевод ошибок

- Файлы: `src/jaicp_api_client/chat/client.py`,
  `src/jaicp_api_client/chat/__init__.py`, `tests/unit/test_chat_client.py`
- Тест сначала:
  - конструктор channel-режима (`auth=None`) требует `chat_base_url`,
    строит путь `/chatapi/{quote(raw, safe=":")}`: для токена `abcd:efgh`
    путь `/chatapi/abcd:efgh` (`:` не кодируется), для не-ASCII/спецсимволов
    токен кодируется; чувствительные значения — `raw` и `encoded`; без
    `Authorization`; токен с точкой внутри допустим, `.`/`..` целиком
    отвергаются;
  - unified-режим (`auth=BearerAuth("unified-token")`) использует `base_url`,
    путь `/api/v1/messaging/chatapi`, отправляет `Authorization: Bearer` и
    `CHAT-API-TOKEN: <channel-token>`;
  - валидация до запроса: не-`JaicpConfig`, неверный `auth`
    (`WebSessionAuth(...)`), `token=123`/`Secret("")`/пустой/с пробелами/
    `/`/`\`/`?`/`#`/`%`/`.`/`..` → `ConfigurationError`; `__repr__` ==
    `ChatClient()`;
  - `send(client_id, query=...)`: payload `{"clientId", "query"}`; `send` с
    `event`, `data` (dict с строковыми ключами), `client_info`, `timestamp`
    (datetime/строка), `cid`; ответ разбирается в `ChatResponse`; `query` и
    `event` одновременно/ни одного/пустые, неверный `client_id`/`data`
    (не-Mapping, нестроковый ключ, `object()`)/`client_info`/`cid`/
    `timestamp` → `ConfigurationError` без запроса;
  - перевод ошибок: `404 {"error":"chatadapter.validation.token_not_found"}`
    → `ChatChannelNotFoundError`; `400 ...parameter_must_be_filled` →
    `ChatValidationError`; `500 chatadapter.common.internal_error` →
    `ChatPlatformError`; `403` без `chatadapter` → `AuthenticationError`;
    `error_message` не в `str`/`repr`;
  - маскирование токена поведенчески: channel-запрос через `MockTransport`
    с `httpx.ConnectError` даёт `TransportError`, у которого `.url` и
    `str(exc)` не содержат `raw`/`encoded`; ответ `404 token_not_found` даёт
    `ChatChannelNotFoundError` без токена в `str`/`repr`; `from_transport`
    в path-режиме регистрирует те же чувствительные значения (ошибка
    внешнего транспорта не содержит токен в `.url`/`str`);
  - `from_transport` не закрывает внешний транспорт, `aclose`/контекст
    закрывает собственный, `from_transport(unified=True)` шлёт
    `CHAT-API-TOKEN`.
  Run: `uv run pytest tests/unit/test_chat_client.py -q` → FAIL `ImportError`.
- Реализация (`chat/client.py`): константы путей/заголовка, валидаторы
  токена/`client_id`/`cid`/`timestamp`/JSON-объекта (по дизайну),
  `ChatClient.__init__`/`from_transport`/`__repr__`/`aclose`/контекст,
  `_request_json` с переводом `ApiError` по `chatadapter.*`, `send`;
  `chat/__init__.py` экспортирует `ChatClient`.
- Run: `uv run pytest tests/unit/test_chat_client.py -q` → PASS.
- Коммит: `feat(chat): add chat client and sync send`

### T5. `ChatClient.send_async`

- Файлы: `src/jaicp_api_client/chat/client.py`,
  `tests/unit/test_chat_client.py`
- Тест сначала:
  - `send_async` шлёт те же payload-поля на `.../async` и возвращает
    `ChatQuestion` (questionId);
  - unified-режим: пустое тело `200` → `ResponseDecodeError` (URL без токена
    канала, так как его нет в пути); channel-режим: неожиданное пустое тело
    `200` → `ResponseDecodeError` с маскированным `.url` и `str(exc)` без
    `raw`/`encoded`; невалидный JSON → `ResponseDecodeError`; JSON без
    `questionId` → `ModelDecodeError`;
  - валидация аргументов как у `send` до запроса.
  Run: `uv run pytest tests/unit/test_chat_client.py -q` → FAIL.
- Реализация: общий `_build_send_payload`, `send_async` с проверкой
  пустого ответа и `secrets=(raw, encoded)`; разбор `ChatQuestion`.
- Run: `uv run pytest tests/unit/test_chat_client.py -q` → PASS.
- Коммит: `feat(chat): add async chat send`

### T6. `ChatClient.get_events`

- Файлы: `src/jaicp_api_client/chat/client.py`,
  `tests/unit/test_chat_client.py`
- Тест сначала:
  - `get_events(client_id, all=True, cid=..., ts=...)` шлёт `GET .../events`
    с query `clientId`, `all=true/false` (всегда строкой), `cid`, `ts`;
    `ts=0` передаётся; `ts` int/datetime (naive/aware → UTC)/строка
    `YYYY-MM-DDTHH:MM:SS.mmm`; неверные `ts`, `all` не-bool, пустой/
    пробельный/с пробелами по краям/управляющими символами `client_id`,
    пустой `cid` → `ConfigurationError` без запроса;
  - разбирает `ChatEventsPage` с `request`/`botResponse`/`humanResponse` и
    неизвестным типом; ошибки `chatadapter.*` переводятся;
  - long polling: `MockTransport` бросает `httpx.ReadTimeout` →
    `TransportError` с замаскированным URL (токен не в `.url`/`str`);
    `all` по умолчанию `True`; проверяется один запрос и query.
  Run: `uv run pytest tests/unit/test_chat_client.py -q` → FAIL.
- Реализация: `get_events` с валидацией и `parse_into(ChatEventsPage, data)`;
  query-сериализация `all` как `"true"`/`"false"`, `ts` через
  `_format_ts`/`str(int)`.
- Run: `uv run pytest tests/unit/test_chat_client.py -q` → PASS.
- Коммит: `feat(chat): add chat events polling`

### T7. `ChatClient.history`

- Файлы: `src/jaicp_api_client/chat/client.py`,
  `tests/unit/test_chat_client.py`
- Тест сначала:
  - `history(client_id, date_from=..., date_to=..., page_size=2,
    page_num=1)` шлёт `GET .../client/{encoded-id}/history` с query
    `dateFrom`/`dateTo`/`pageSize`/`pageNum` (заданные date только);
    клиент с пробелом/unicode кодируется; `/`, `\`, `.`, `..`, пробелы по
    краям → `ConfigurationError`; `date_from` bool/отрицательный/не-int,
    `page_size <= 0`, `page_num < 0` → `ConfigurationError`;
  - разбирает `ChatHistoryPage` (`botResponse`, `request`, `humanResponse`,
    неизвестный type → dict), пагинацию; ошибки переводятся.
  Run: `uv run pytest tests/unit/test_chat_client.py -q` → FAIL.
- Реализация: `_validate_path_segment` + строгие int-проверки, `GET`,
  `parse_into(ChatHistoryPage, data)`.
- Run: `uv run pytest tests/unit/test_chat_client.py -q` → PASS.
- Коммит: `feat(chat): add chat history`

### T8. `ChatClient.get_state` и `save_state`

- Файлы: `src/jaicp_api_client/chat/client.py`,
  `tests/unit/test_chat_client.py`
- Тест сначала:
  - `get_state(client_id)` шлёт `GET .../client/{id}/state`, возвращает
    `ChatState`; не-dict → `ModelDecodeError`; `404
    chatadapter.validation.chat_state_not_found` →
    `ChatStateNotFoundError`; невалидный client_id → `ConfigurationError`;
  - `save_state(client_id, mapping)` и `ChatState` шлют `POST .../state` JSON
    объектом (без токена в теле), ответ 200 с пустым телом; не-Mapping/
    `ChatState`, нестроковый ключ, `object()`-значение/`float("nan")` →
    `ConfigurationError` без запроса (включая `ChatState` с
    несериализуемым `.root`);
  - `state` скрыт в `repr`/`str`.
  Run: `uv run pytest tests/unit/test_chat_client.py -q` → FAIL.
- Реализация: `get_state`/`save_state` по дизайну; `_validate_json_object`
  для `ChatState.root` и Mapping.
- Run: `uv run pytest tests/unit/test_chat_client.py -q` → PASS.
- Коммит: `feat(chat): add chat state operations`

### T9. Экспорты публичного API

- Файлы: `src/jaicp_api_client/__init__.py`, `tests/unit/test_package.py`
- Тест сначала: `test_r9_public_api_is_exported`: `ChatClient`, ошибки
  `ChatError`, `ChatChannelNotFoundError`, `ChatStateNotFoundError`,
  `ChatValidationError`, `ChatPlatformError`, модели `ChatClientInfo`,
  `ChatResponse`, `ChatResponseData`, `ChatRequest`, `ChatQuestion`,
  `ChatEvent`, `ChatEventsPage`, `ChatHistoryMessage`, `ChatHistoryPage`,
  `ChatState` есть в корневом `__all__`/атрибутах; модели есть в
  `pkg.models.__all__`, `ChatClient` — в `pkg.chat.__all__`.
  Run: `uv run pytest tests/unit/test_package.py -q` → FAIL.
- Реализация: импорты/`__all__` в корневом `__init__.py` (модели из
  `jaicp_api_client.models`, `ChatClient` из `jaicp_api_client.chat`, ошибки
  из `errors`); `models/__init__.py` уже обновлён в T2/T3.
- Run: `uv run pytest tests/unit/test_package.py -q` → PASS.
- Коммит: `feat(chat): export chat public api`

### T10. E2E-сценарий R9

- Файлы: `tests/e2e/test_r9_e2e.py`
- Маркер `e2e`; `_require("JAICP_BASE_URL", "JAICP_TOKEN", "JAICP_EMAIL",
  "JAICP_PASSWORD", "JAICP_CHAT_BASE_URL")` вызывается внутри каждой
  e2e-функции (без переменных — skip).
- Сценарий `test_chat_api_channel_and_unified_e2e`:
  - временный проект `e2e-r9-*` (uuid суффикс), `WebClient` с внешним
    `HttpTransport` (`Product: botadmin`, logout в `finally`), запись
    `/src/main.sc` (`/start` → `start-ok`, `hello` → `hello-ok`),
    `content.push`, создание канала `ChannelCreate(channel_type="CHAT_API",
    channel_name=...)`; проверить `channel.access_token is not None`, затем
    `token = channel.access_token.reveal()`;
  - деплой: `handle = await public.deploy.deploy(DeployRequest(
    project_short_name=short, bot_id=channel.bot_id, skip_tests=True,
    force_deploy=True, skip_notifications=True))`,
    `result = await public.deploy.wait_for_deploy(handle.request_id,
    timeout=120.0, poll_interval=1.0)`, проверить `result.status == "ok"`;
    ошибки публикации/канала не глотать; проект удаляется в `finally`;
  - channel-режим (`ChatClient(config=config, token=token)`):
    `send(client_id, query="hello")` → `answer == "hello-ok"`;
    `get_state` до сохранения → `ChatStateNotFoundError`; `save_state` и
    `get_state` → `.root` равен сохранённому; `history` → сообщения с
    `botResponse` и ответом `hello-ok`; `send_async` →
    `ChatQuestion`; `get_events(client_id, all=True, ts=0)` в цикле до
    появления `botResponse` (таймаут ~20 с, пауза 0.5 с) → ответ
    `hello-ok`;
  - unified-режим (`ChatClient(config=config, token=token,
    auth=BearerAuth(os.environ["JAICP_TOKEN"]))`): `send` другого
    client_id → `hello-ok`; `history` работает; `save_state` с новым
    client_id, затем `get_state` → сохранённый объект; если `send` поднял
    `AuthenticationError` со `status_code == 403` и телом `Forbidden`
    (нет скоупа `MESSAGING_API`) — `pytest.skip` с пояснением; иные ошибки
    (401/404/5xx) не подавляются; `send_async` в unified не вызывается;
  - никакие токены/идентификаторы/тексты/сырые ответы не печатаются;
    сравнения id — без вывода значений (хелпер `_expect`/bool); внешние
    клиенты закрываются, проект удаляется.
- `test_no_e2e_r9_projects_left_e2e`: пагинация `public.projects.list` и
  проверка отсутствия проектов с именем `e2e-r9-`.
- Проверка: при заданных `JAICP_*` (включая `JAICP_CHAT_BASE_URL`) —
  `uv run pytest tests/e2e/test_r9_e2e.py -m e2e -q` → PASS; без них —
  skipped.
- Коммит: `test(chat): add chat api e2e`

### T11. База знаний Chat API

- Файлы: `docs/knowledge/chat.md`, `docs/knowledge/README.md`,
  `docs/knowledge/public-api.md`
- Изменения: создать `chat.md` (≤150 строк) с проверенными фактами R9:
  channel-токен в пути/`chat_base_url`, unified Bearer+`CHAT-API-TOKEN` и
  пустой async-ответ, sync/async отправка, события (`all`, `ts`, типы),
  история (`type botResponse/request`, пагинация), состояние (404/200),
  ошибки `chatadapter.*`, long polling, маскирование токена/текста, статусы
  «проверено»/«требует проверки» (on-prem, humanResponse, send timestamp);
  в `knowledge/README.md` добавить строку `chat.md`; в `public-api.md`
  обновить раздел Chat API с фактами и ссылкой на `chat.md`.
- Проверка: `wc -l docs/knowledge/chat.md` (≤150);
  `uv run pre-commit run --all-files`.
- Коммит: `docs(knowledge): add chat api facts`

### T12. Карта платформы и roadmap

- Файлы: `docs/knowledge/platform.md`, `docs/plans/roadmap.md`
- Изменения: в `platform.md` раздел «Чат» дополнить проверенными фактами
  Chat API (отдельный хост/chat_base_url, channel/unified авторизация,
  `CHAT-API-TOKEN`, unified async quirk, обязательная ссылка на `chat.md`); в
  `roadmap.md` отметить R9 «готов (с оговорками: on-prem, humanResponse,
  unified async)» и обновить дату; убедиться, что `docs/knowledge/README.md`
  уже содержит `chat.md` (T11) и ссылка на него есть в `platform.md`.
- Проверка: `uv run pre-commit run --all-files`.
- Коммит: `docs(plans): mark chat api stage done`

### T13. README и CHANGELOG

- Файлы: `README.md`, `CHANGELOG.md`
- Изменения: в README добавить раздел «Chat API» (примеры channel/unified,
  `chat_base_url`, предупреждение про `httpx`/токен/текст/дампы,
  ограничение unified async, отличие от тестового виджета R6); в
  `[Unreleased]` CHANGELOG добавить пункты R9.
- Проверка: `uv run pre-commit run --all-files`.
- Коммит: `docs(chat): document chat api in readme`

### T14. Финальная проверка и статусы

- Файлы: `docs/plans/2026-12-19-r9-chat-api-plan.md`,
  `docs/plans/2026-12-19-r9-chat-api-design.md`
- Шаги: `uv run ruff format --check . && uv run ruff check . && uv run mypy &&
  uv run pytest -m "not e2e" -q && uv run pre-commit run --all-files`; полный
  E2E на облаке `uv run pytest tests/e2e -m e2e -q` при заданных в окружении
  `JAICP_*` (включая `JAICP_CHAT_BASE_URL`, без вывода секретов). После
  аппрува финального ревью обновить статусы плана/дизайна (`done`/`approved`)
  и вердикт ревью кода.
- Ожидается: `All checks passed!`, `Success: no issues found`, тесты
  `passed`, все хуки `Passed`; рабочее дерево чистое.
- Коммит: `docs(plans): mark chat api plan done`
