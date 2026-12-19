# R9. Chat API — дизайн

- Статус: approved
- Дата: 2026-12-19
- Ревизия: 3 (по ревью плана: уточнены типы/сериализация timestamp/ts/cid,
  типы полей и неизвестные типы событий, единая валидация client_id,
  JSON-валидация data/state, детали E2E и деплоя, мелкие уточнения; разведены
  ошибки пустого/невалидного JSON и unified/channel async, ChatState
  валидируется через .root, добавлена календарная проверка timestamp)
- Ревьювер: ревьювер планов (субагент)
- Вердикт: approved (2026-12-19, ревизия 3)
- Ветка: `feat/r9-chat-api` (правки на месте, в корне репозитория)
- Базовая ветка: `main`

## Цель

Дать клиенту работу с Chat API JAICP: отправку запроса клиента синхронно
(`send`) и асинхронно (`send_async`), получение асинхронных событий
(`get_events`, long polling), истории переписки (`history`) и сохранение/
загрузку состояния чат-приложения (`get_state`/`save_state`). Поддержать оба
способа авторизации: токен канала Chat API в пути на отдельном
`chat_base_url` и единый токен с доступом `MESSAGING_API` + токен канала в
заголовке `CHAT-API-TOKEN` на `base_url`. Текст запросов, токены и
содержимое состояния не должны попадать в `repr`/`str` моделей, логи
библиотеки и тексты ошибок.

## Границы (что не входит)

- Упрощённый `GET /chatapi/{token}` (query `clientId`/`query`/`event`):
  дублирует POST и выносит текст запроса в query-строку/URL; не реализуется.
- Управление статусами сообщений (`message/{questionId}/status`,
  `message-statuses`, `message-not-read-count`): не требуется для диалога,
  событий, истории и состояния.
- Поле `status` запроса в `send`/`send_async` не принимается (YAGNI): статусы
  сообщений вне этапа.
- Вебхук-уведомления, Operator API, мессенджеры и прямой протокол тестового
  виджета (R6), MCP-сервер (R10), новые runtime-зависимости; версия остаётся
  `0.0.1`, записи — в `[Unreleased]` `CHANGELOG.md`.
- Гарантия доступности Chat API на on-prem 2026.1/2026.2 и форматы
  `humanResponse` без оператора — требуют проверки, но модели строятся по
  спецификации и наблюдаемым полям.

## Влияние на публичный API

Аддитивные экспорты `jaicp_api_client`:

- `ChatClient` (`jaicp_api_client.chat`) с методами `send`, `send_async`,
  `get_events`, `history`, `get_state`, `save_state`, `aclose` и async
  context manager; `from_transport(transport, *, token, unified=False)`.
- Модели `ChatClientInfo`, `ChatResponse`, `ChatResponseData`, `ChatRequest`,
  `ChatQuestion`, `ChatEvent`, `ChatEventsPage`, `ChatHistoryMessage`,
  `ChatHistoryPage`, `ChatState` (экспорт в `jaicp_api_client.models`).
- Ошибки `ChatError`, `ChatChannelNotFoundError`, `ChatStateNotFoundError`,
  `ChatValidationError`, `ChatPlatformError`.

`JaicpConfig.chat_base_url` уже существует и используется channel-режимом;
`HttpTransport`, `BearerAuth`, `Secret`, `parse_into` переиспользуются без
изменения контрактов. R0–R8 не переписываются.

## Проверенные факты

Проверено на облачном тестовом инстансе 2026-12-19 на временных проектах с
каналом `CHAT_API` и опубликованным ботом; сырые ответы с токенами и
идентификаторами остались вне репозитория. Статусы: `проверено`,
`требует проверки`.

### Режимы авторизации и адреса

- Токен канала работает в пути `/chatapi/{token}` на хосте чата (в облаке
  отдельный хост, не равный `base_url`). Токен содержит `:`; платформа
  одинаково принимает `:` в пути в исходном и percent-encoded виде. Тело
  ошибки `token_not_found` содержит запрошенный токен, поэтому его нельзя
  логировать. — проверено
- Единый токен `MESSAGING_API` работает на `base_url` по пути
  `/api/v1/messaging/chatapi/...` только вместе с заголовком
  `CHAT-API-TOKEN: <токен канала>` и `Authorization: Bearer <единый токен>`:
  без `CHAT-API-TOKEN` платформа отвечает `403`/`405`/`404`, без Bearer —
  `403 apigateway.common.missing_access_token`. С обоими заголовками
  работают события, история, состояние и синхронная отправка. — проверено
- В unified-режиме `POST /api/v1/messaging/chatapi/async` возвращает `200` с
  пустым телом (и `Z-request-id`, не равным `questionId`), тогда как
  channel-режим `POST /chatapi/{token}/async` возвращает
  `{"questionId": "<uuid>"}`. — проверено
- `POST /chatapi/{token}` (синхронная отправка) принимает JSON запроса
  (`query` или `event`, `clientId`, опционально `data`, `clientInfo`,
  `timestamp`, `cid`) и отвечает `200 application/json` объектом ответа
  бота/оператора. — проверено (бот)
- События: `GET /chatapi/{token}/events` (long polling) с `clientId` и
  `ts` (в разведке `ts=0` или ISO-строка; без `ts` запрос тоже принимается
  и ждёт событие). Ответ: `{"hasMore": bool, "events": [{"timestamp": int,
  "type": "request"|"botResponse"|"humanResponse", "event": {...}}]}`.
  `all` = `true` или отсутствие параметра возвращает события запроса и
  ответа бота; `all=false` без ответов оператора ждёт long polling (в пробе
  дольше 8 с). — проверено (бот; humanResponse — по спецификации)
- `botResponse` содержит `token`, `clientId`, `questionId`, `data`, `timestamp`,
  `blockForm`, (`status` в событиях); `data`: `nlpClass`, `confidence`,
  `replies`, `answer`, `newSessionStarted`, `transitionHistory`,
  `stateHistory`, `isNewClient`, `isNeedToSaveToReporter`, `endSession`,
  `messageTimestamp` (epoch-мс); возможны дополнительные поля `$response`. —
  проверено
- `GET /chatapi/{token}/client/{clientId}/history` принимает `dateFrom`,
  `dateTo` (epoch-мс), `pageSize` (по умолчанию 10), `pageNum` (по умолчанию 0)
  и отвечает `{"pageSize", "pageNumber", "total", "messages": [{"type",
  "message": {...}}]}`. В разведке история содержала `type: "botResponse"` и
  `type: "request"`; `humanResponse` — по спецификации. — проверено (бот)
- `GET /chatapi/{token}/client/{clientId}/state` для неизвестного клиента
  отвечает `404 chatadapter.validation.chat_state_not_found`; `POST` с
  произвольным JSON-объектом сохраняет состояние (200 с пустым телом), после
  чего `GET` возвращает его без изменений. — проверено
- Ошибка неизвестного токена — `404 chatadapter.validation.token_not_found`;
  пустой `query`/`clientId` — `400 chatadapter.validation.parameter_must_be_filled`;
  отсутствие `clientId` в events даёт `400` без `chatadapter`-кода. — проверено
- `timestamp` в ответах — строка вида `YYYY-MM-DDTHH:MM:SS.mmm` без
  часового пояса (UTC); `messageTimestamp` — epoch-мс. — проверено (облако)
- Формат `timestamp` в запросе `send` (`YYYY-MM-DDTHH:MM:SS.mmm`, UTC) —
  по спецификации Chat API; в разведке явный `timestamp` в запросе не
  передавался. — требует проверки
- Часть полей `humanResponse` (ответ оператора) — по спецификации, на облаке
  без операторского канала не проверялась. — требует проверки
- On-prem 2026.1/2026.2: хосты, пути, формат `chat_base_url` и заголовок
  `CHAT-API-TOKEN` — требует проверки.

## Варианты и выбор

1. **Фасад.** Вариант A — один `ChatClient` с методами `send`,
   `send_async`, `get_events`, `history`, `get_state`, `save_state` (выбран):
   у всех методов общие авторизация, базовый путь и маскирование токена.
   Вариант B — отдельные сервисы `requests`/`events`/`history`/`state`:
   избыточно для шести методов и общего пути. Вариант C — низкоуровневый
   HTTP-конверт: не даёт типизированных моделей и ошибок.
2. **Режимы авторизации.** Вариант A — `ChatClient(config=..., token=...,
   auth=None | BearerAuth(...))` (выбран): `token` — всегда токен канала
   Chat API; `auth=None` — channel-режим на `chat_base_url` с токеном в пути;
   `auth=BearerAuth` — unified-режим на `base_url` с двумя заголовками.
   Вариант B — два разных класса: дублирует методы и модели. Вариант C —
   только channel-токен: не закрывает требование единого токена
   `MESSAGING_API`. Значение `chat_base_url` обязательно в channel-режиме;
   unified-режим берёт `base_url`.
3. **Объём методов.** Выбраны POST-отправка (sync/async), события, история,
   состояние (A). Отклонены GET-упрощённая отправка (текст в URL) и статусы
   сообщений (вне критерия R9, YAGNI).
4. **Состояние.** Вариант A — `ChatState(RootModel[dict[str, Any]])` с
   безопасным `repr`/`str` (выбран): сохраняет произвольный JSON-объект без
   потери ключей и не печатает содержимое. Вариант B — возвращать `dict`:
   содержимое может попасть в логи. Вариант C — типизировать поля состояния:
   платформа его не интерпретирует, поля произвольны.
5. **Ошибки.** Вариант A — переводить JSON-коды `chatadapter.*` из
   `ApiError` в типизированную иерархию `ChatError` (выбран). Вариант B —
   оставить сырой `ApiError`: не выполняет требование типизированных ошибок
   канала. Ошибки шлюза без `chatadapter`-кода (например, `403` unified)
   остаются существующими `AuthenticationError`/`ApiError`.

## Архитектура и интерфейсы

### Модели (`models/chat.py`)

- `ChatClientInfo(first_name: str | None = None, last_name: str | None = None,
  user_pic: str | None = None)` — данные клиента для запроса; `repr`/`str` —
  `ChatClientInfo()` (имена/ссылка не раскрываются).
- `ChatResponseData`:
  - `nlp_class: str | None = None`;
  - `confidence: float | None = None` (строгое число, `bool` отвергается);
  - `answer: str` — обязательное текстовое поле ответа;
  - `replies: list[dict[str, Any]] = Field(default_factory=list)`;
  - `new_session_started: bool | None = None`;
  - `transition_history: list[str] | None = None`;
  - `state_history: list[str] | None = None`;
  - `is_new_client: bool | None = None`;
  - `is_need_to_save_to_reporter: bool | None = None`;
  - `end_session: bool | None = None`;
  - `message_timestamp: datetime | None = None` — epoch-мс через
    `epoch_ms_to_datetime` (UTC; `0`/`None` → `None`; `bool`/нечисло →
    `ModelDecodeError`);
  - `extra="allow"` — пользовательские поля `$response`;
  - `repr`/`str` — `ChatResponseData()`.
- `ChatResponse`: `token: Secret | None = None`, `client_id: str`,
  `question_id: str`, `data: ChatResponseData`, `timestamp: datetime`
  (naive → UTC через `replace(tzinfo=UTC)`, aware → `astimezone(UTC)`),
  `block_form: bool | None = None`, `status: str | None = None`,
  `end_session: bool | None = None`; строгие bool-валидаторы; `repr`/`str` —
  `ChatResponse(timestamp=...)`.
- `ChatRequest`: `token: Secret | None = None`, `client_id: str`,
  `question_id: str | None = None`, `query: str | None = None`,
  `event: str | None = None`, `data: dict[str, Any] | None = None`,
  `client_info: ChatClientInfo | None = None`, `timestamp: datetime`
  (правила как у `ChatResponse`), `status: str | None = None`,
  `cid: str | None = None`; `repr`/`str` — `ChatRequest(timestamp=...)`.
  Поле `status` только для разбора входящих событий, не для `send`.
- `ChatQuestion(question_id: str)` — непустой id из async-ответа;
  `repr`/`str` — `ChatQuestion()` (id не раскрывается).
- `ChatEvent`: `timestamp: int = 0` (строгое целое, не `bool`), `type: str`,
  `event: ChatRequest | ChatResponse | dict[str, Any]`:
  - `before`-валидатор: `type == "request"` → `ChatRequest`; `type in
    ("botResponse", "humanResponse")` → `ChatResponse`; неизвестный `type` —
    `event` сохраняется как исходный `dict[str, Any]` (новые типы событий не
    ломают разбор);
  - `repr`/`str` — `ChatEvent(type=..., timestamp=...)`.
- `ChatEventsPage`: `has_more: bool` (строго из `bool`), `events:
  list[ChatEvent]`; `repr`/`str` — `ChatEventsPage(has_more=..., events=<число>)`.
- `ChatHistoryMessage`: `type: str`, `message: ChatRequest | ChatResponse |
  dict[str, Any]` с тем же разбором по `type`; `repr`/`str` —
  `ChatHistoryMessage(type=...)`.
- `ChatHistoryPage`: `page_size: int`, `page_number: int`, `total: int`
  (строгие целые, не `bool`), `messages: list[ChatHistoryMessage]`;
  `repr`/`str` — размеры и число сообщений.
- `ChatState(RootModel[dict[str, Any]])`; `repr`/`str` —
  `ChatState(key_count=<число>)`.
- `parse_chat_state(data)` — проверяет JSON-объект (dict), иначе
  `ModelDecodeError` без значения.
- Общее правило: `model_dump()`/`model_dump_json()` раскрывают токен, текст и
  данные — дампы моделей не логировать; `repr`/`str` безопасны.

### Клиент (`chat/client.py`)

- `ChatClient(*, config: JaicpConfig, token: Secret | str, auth: BearerAuth |
  None = None)`:
  - проверяет `config` (иначе `ConfigurationError`), `token` (Secret или
    строка; после `reveal_secret_value` — непустая строка без пробельных/
    управляющих символов, `/`, `\\`, `?`, `#`, `%`; `.`/`..` запрещены только
    как значение целиком, точка внутри допустима; обёртка `Secret`),
    `auth` (только `None`/`BearerAuth`);
  - `auth is None`: транспорт `HttpTransport.from_config(config, contour="chat",
    auth=None, sensitive_url_values=(raw, encoded))`, префикс
    `/chatapi/{quote(raw, safe=":")}`;
  - `auth is BearerAuth`: транспорт `HttpTransport.from_config(config,
    contour="public", auth=auth)`, префикс `/api/v1/messaging/chatapi`,
    каждый запрос получает заголовок `CHAT-API-TOKEN: <raw>`;
  - `from_transport(cls, transport, *, token, unified=False)`: проверяет токен,
    не закрывает внешний транспорт; path-режим добавляет чувствительные
    значения токена в транспорт; unified-режим добавляет заголовок
    `CHAT-API-TOKEN`; при unified внешний транспорт должен уже иметь
    Bearer-авторизацию (docstring);
  - `__repr__` — `ChatClient()`.
- Общие проверки до запроса:
  - `_validate_client_id(value)`: `str`, непустая, не из одних пробелов, без
    управляющих символов, без пробелов по краям (`value == value.strip()`);
    для путей (`history`/`get_state`/`save_state`) дополнительно
    `validate_path_segment` (запрещает `/`, `\\`, `.`, `..`, кодирует
    пробелы/не-ASCII); для `send`/`send_async`/`get_events` передаётся исходная
    строка в JSON/query;
  - `_validate_optional_cid(value)`: `None` или непустая строка без
    управляющих символов и пробелов по краям;
  - `_format_chat_timestamp(value, field)`: `datetime` (naive → UTC
    `replace(tzinfo=UTC)`, aware → `astimezone(UTC)`; ошибки диапазона →
    `ConfigurationError`) или строка строго
    `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}$`, дополнительно
    проверяемая календарно (`datetime.strptime` с `%Y-%m-%dT%H:%M:%S.%f`;
    неверная дата/время → `ConfigurationError`); результат — строка
    `YYYY-MM-DDTHH:MM:SS.mmm`;
  - `_validate_json_object(value, field)`: `Mapping` (не str/bytes), все
    ключи верхнего уровня — `str`, значение сериализуется `json.dumps(...,
    allow_nan=False)`; ошибка/несерializable → `ConfigurationError` без
    значения; возвращает `dict[str, Any]`.
- `send(client_id, *, query=None, event=None, data=None, client_info=None,
  timestamp=None, cid=None) -> ChatResponse`:
  - типы: `client_id: str`; `query/event: str | None`; `data: Mapping[str,
    Any] | None`; `client_info: ChatClientInfo | None`; `timestamp: datetime |
    str | None`; `cid: str | None`;
  - ровно одно из `query`/`event` (непустая строка, не пробельная); иначе
    `ConfigurationError`;
  - `POST` в корень префикса с JSON `{"clientId", "query"|"event",
    опционально "data", "clientInfo", "timestamp", "cid"}`; `clientInfo` —
    `model_dump(by_alias=True, exclude_none=True)`; `timestamp` —
    `_format_chat_timestamp`; разбор `ChatResponse`.
- `send_async` — те же аргументы/проверки, `POST .../async`, возвращает
  `ChatQuestion`; пустое тело (`None`) → `ResponseDecodeError` с
  `secrets=(raw, encoded)`; невалидный JSON-синтаксис тела →
  `ResponseDecodeError` (из транспорта), разобранный JSON неверной формы —
  `ModelDecodeError`.
- `get_events(client_id, *, all=True, cid=None, ts=None) -> ChatEventsPage`:
  - типы: `client_id: str`; `all: bool` (строго bool, не int); `cid: str |
    None`; `ts: int | datetime | str | None`;
  - `ts`: int ≥ 0 (не `bool`) → `str(ts)` (значение `0` передаётся, не
    отбрасывается как falsy); `datetime`/строка — `_format_chat_timestamp`;
    `None` — параметр не передаётся;
  - query: `clientId`, `all` всегда `"true"`/`"false"`, опционально `cid`,
    `ts`; `GET .../events`; разбор `ChatEventsPage`; long polling использует
    настроенные таймауты транспорта (`JaicpConfig.read_timeout`).
- `history(client_id, *, date_from=None, date_to=None, page_size=10,
  page_num=0) -> ChatHistoryPage`:
  - `client_id: str` как сегмент пути; `date_from/date_to: int | None`
    (≥ 0, не bool); `page_size: int` (> 0, не bool); `page_num: int` (≥ 0,
    не bool); неверные значения → `ConfigurationError`;
  - query `dateFrom`/`dateTo` (только заданные), `pageSize`, `pageNum`;
    `GET .../client/{id}/history`; разбор `ChatHistoryPage`.
- `get_state(client_id) -> ChatState`: `client_id` как сегмент пути; `GET
  .../client/{id}/state`; `parse_chat_state`; `404
  chatadapter.validation.chat_state_not_found` → `ChatStateNotFoundError`.
- `save_state(client_id, state: Mapping[str, Any] | ChatState) -> None`:
  `state` — `ChatState` (его `.root` прогоняется через
  `_validate_json_object`) или `Mapping`, проверенный
  `_validate_json_object` (строковые ключи, JSON-сериализуемость); `POST
  .../client/{id}/state` с JSON-объектом; 200 с пустым телом.
- `aclose`/`__aenter__`/`__aexit__` закрывают только собственный транспорт
  (`from_transport` не закрывает внешний).
- `_request_json` переводит `ApiError` с `chatadapter.*` в `ChatError`-
  наследника (см. ниже), иначе пробрасывает исходную ошибку.

### Ошибки (`errors.py`)

- `ChatError(JaicpError)`: `__init__(self, message: str, *,
  status_code: int | None = None, error_code: str | None = None,
  error_message: str | None = None)`; атрибуты доступны, `str`/`repr` —
  только сообщение (без `error_message`/кодов/URL).
- Наследники без нового конструктора: `ChatChannelNotFoundError`
  (`token_not_found`), `ChatStateNotFoundError` (`chat_state_not_found`),
  `ChatValidationError` (прочие `chatadapter.validation.*`),
  `ChatPlatformError` (прочие `chatadapter.*`).
- Перевод: JSON-тело `ApiError` с полем `error: str`;
  `chatadapter.validation.token_not_found` → `ChatChannelNotFoundError`,
  `chatadapter.validation.chat_state_not_found` → `ChatStateNotFoundError`,
  иной `chatadapter.validation.*` → `ChatValidationError`, иной
  `chatadapter.*` → `ChatPlatformError`; тело без `chatadapter`-кода —
  исходная ошибка транспорта. `error_message` сохраняется только атрибутом
  и не попадает в `str`/`repr`.

### Пакеты и экспорты

- `chat/__init__.py`: экспорт `ChatClient`.
- `models/__init__.py`, корневой `__init__.py`: модели и ошибки в `__all__`.

Пример:

```python
from jaicp_api_client import BearerAuth, ChatClient, JaicpConfig

config = JaicpConfig(base_url="https://<api-host>", chat_base_url="https://<chat-host>")
async with ChatClient(config=config, token=channel_token) as chat:
    reply = await chat.send("client-1", query="hello")
    assert reply.data.answer == "hello-ok"
    await chat.save_state("client-1", {"step": 1})
    state = await chat.get_state("client-1")
    assert state.root == {"step": 1}

# Единый токен MESSAGING_API + токен канала:
async with ChatClient(
    config=JaicpConfig(base_url="https://<api-host>"),
    token=channel_token,
    auth=BearerAuth(unified_token),
) as chat:
    page = await chat.get_events("client-1", all=True, ts=0)
```

## Ошибки и крайние случаи

- Непустой токен канала: пустой/пробельный, с пробелами/управляющими
  символами, `/`, `\\`, `?`, `#`, `%`, равный `.`/`..` → `ConfigurationError`
  до запроса; точка внутри токена допустима.
- `config` не `JaicpConfig`, `auth` не `None`/`BearerAuth`, нет
  `chat_base_url` в channel-режиме → `ConfigurationError` до запроса.
- `client_id` пустой/пробельный/с управляющими символами/с пробелами по краям
  → `ConfigurationError` до запроса во всех методах; для путей дополнительно
  запрещены `/`, `\\`, `.`, `..`.
- `send`/`send_async`: одновременно `query` и `event`, ни одного, пустая/
  пробельная строка, неверный тип `data`/`client_info`/`cid`/`timestamp`,
  нестроковый ключ или несериализуемое значение `data` → `ConfigurationError`
  до запроса.
- `timestamp`/`ts`: `bool`, отрицательный/нечисловой int (для `ts`), неверная
  строка (не `YYYY-MM-DDTHH:MM:SS.mmm`), `datetime` вне диапазона →
  `ConfigurationError`; naive `datetime` трактуется как UTC, aware —
  приводится к UTC.
- `history`: `date_from/date_to` bool/отрицательные/не-int, `page_size <= 0`,
  `page_num < 0` → `ConfigurationError`; `client_id` проверяется как сегмент
  пути.
- `get_events`: `all` не `bool` (включая 0/1) → `ConfigurationError`, `cid`
  пустой/пробельный/с управляющими символами → `ConfigurationError`; `ts=0`
  передаётся в query.
- `get_state` неизвестного клиента → `ChatStateNotFoundError`; иной
  `chatadapter`-код → соответствующий `ChatError`; не-JSON тело остаётся
  `ApiError`/`ServerError`.
- `send_async`: в unified-режиме облака пустое тело →
  `ResponseDecodeError`; в channel-режиме успешный ответ с `questionId` →
  `ChatQuestion`, а неожиданное пустое тело → `ResponseDecodeError` с
  маскированным URL (`secrets=(raw, encoded)`).
- `ChatState` из не-объекта → `ModelDecodeError`; `save_state` с не-Mapping/
  `ChatState`, нестроковым ключом или несериализуемым значением →
  `ConfigurationError` до запроса.
- Неизвестный `type` в `ChatEvent`/`ChatHistoryMessage` сохраняется как
  словарь в `event`/`message`; известные типы разбираются в модели.
- Модели скрывают в `repr`/`str` токен, текст `query`/`answer`/`replies`,
  `data`, `clientInfo`, историю/события, состояние и `model_extra`; ошибки
  не содержат `error_message`/токен/текст в `str`/`repr`.
- Токен канала в пути маскируется `sensitive_url_values` в логах/исключениях
  транспорта; manual `ResponseDecodeError` также получает `secrets`; `httpx`
  на INFO логирует полный URL — документация требует поднять логгер `httpx`
  до `WARNING` (как для NLP Direct).
- Long polling `get_events` ограничен `read_timeout` транспорта; его
  увеличение — через `JaicpConfig`; истечение — `TransportError`.

## Стратегия тестирования

- Unit (`httpx.MockTransport`):
  - модели: поля `ChatResponse`/`ChatRequest`/`ChatResponseData`/
    `ChatEvent`/`ChatEventsPage`/`ChatHistoryMessage`/`ChatHistoryPage`/
    `ChatQuestion`/`ChatClientInfo`/`ChatState` (включая extra-поля `$response`,
    `humanResponse`, `request`, неизвестный `type` → dict, строгие int/bool,
    null/отсутствие optional, `messageTimestamp` epoch-мс → `datetime` UTC,
    timestamp ISO без tz и aware/nave datetime → UTC, ошибки разбора);
    `repr`/`str` без текста/токена/данных/состояния/id вопроса; `key_count`.
  - ошибки: иерархия и сигнатуры `ChatError` и наследников, скрытие
    `error_message`/кодов в `str`/`repr`; перевод всех `chatadapter.*` кодов
    из `ApiError` (404 token_not_found/state_not_found, 400 validation,
    500 common/internal), не-chatadapter `403`/`500` остаются исходными.
  - клиент: channel-режим (путь `/chatapi/{encoded-token}`, отсутствие
    Bearer, токен в `sensitive_url_values`, `chat_base_url` обязателен);
    unified-режим (путь `/api/v1/messaging/chatapi`, `Authorization: Bearer`
    и `CHAT-API-TOKEN`, `base_url`); валидация токена/config/auth/аргументов
    до запроса; `send` (sync/async, payload с query/event/data/clientInfo/
    timestamp/cid, `questionId`, пустое тело async → `ResponseDecodeError`
    с маскированным URL, текст в `repr` не виден); `get_events` (query
    `clientId`/всегда `all` `"true"`/`"false"`/`cid`/`ts`, форматы ts
    int/datetime/str включая `ts=0` и naive/aware datetime UTC, разбор
    событий, long polling таймаут транспорта); `history` (кодирование сегмента,
    query dateFrom/dateTo/pageSize/pageNum, пагинация); `state` (GET/POST,
    404 → `ChatStateNotFoundError`, произвольный объект, JSON-валидация,
    скрытие в `repr`); `from_transport`, `aclose`/контекст, токен не
    закрывает чужой транспорт.
- E2E (`tests/e2e/test_r9_e2e.py`): временный проект `e2e-r9-*` с `main.sc`,
  публикация через `content.push`, создание канала `CHAT_API`, деплой через
  `public.deploy.deploy()` и обязательное ожидание
  `public.deploy.wait_for_deploy(handle.request_id, timeout=120.0,
  poll_interval=1.0)`. Нужны
  `JAICP_BASE_URL`, `JAICP_TOKEN`, `JAICP_EMAIL`, `JAICP_PASSWORD`,
  `JAICP_CHAT_BASE_URL` (без них тест пропускается; остальные переменные —
  как в R6/R7). Channel-режим: `send` (ответ бота), `save_state`/`get_state`
  (включая 404 до сохранения), `history` (сообщения), `send_async` +
  `get_events` (события с ответом бота; `all=True`, `ts=0`). Unified-режим с
  `JAICP_TOKEN`: `send`/`history`/`state`; если `403` по отсутствию скоупа
  `MESSAGING_API` — честный `pytest.skip` с пояснением; `send_async` в
  unified-режиме в E2E не вызывается (quirk пустого ответа проверяется
  unit-тестом и зафиксирован в знаниях). Действия с токеном/идентификаторами
  не печатаются; внешний клиент чата, веб-сессия и проект закрываются/удаляются
  в `finally`; отдельный тест проверяет отсутствие оставшихся `e2e-r9-`
  проектов.

## Документация и безопасность

- `README.md`: раздел «Chat API» с примерами channel/unified режимов,
  `chat_base_url`, предупреждением про `httpx`/текст/токен/дампы, известным
  ограничением unified async и отличием от тестового виджета R6.
- `docs/knowledge/chat.md` (≤150 строк): проверенные факты по авторизации,
  путям, отправке, событиям, истории, состоянию, ошибкам, long polling,
  quirk unified async, типам истории; статусы on-prem/humanResponse —
  «требует проверки».
- `docs/knowledge/README.md`, `platform.md`, `public-api.md` — обновить
  ссылку/факты Chat API; `CHANGELOG.md` (`[Unreleased]`), `docs/plans/roadmap.md`
  (R9 — готов; отметить ограничения проверки).
- Публичные файлы без токенов, cookie, реальных хостов/ID, локальных путей и
  хешей коммитов; примеры — только заглушки.

## Открытые вопросы и риски

- Unified-режим `send_async` на облаке возвращает пустое тело; клиент не
  выдумывает `questionId` и поднимает `ResponseDecodeError`; в документации
  это фиксируется как ограничение платформы (для async использовать
  channel-токен в пути).
- `humanResponse` и on-prem 2026.1/2026.2 не проверялись; модели следуют
  спецификации.
- Токен канала находится в пути channel-режима; `httpx` логгер надо поднимать
  до `WARNING`, а `ApiError.body`/`ChatError.error_message` могут содержать
  токен/текст — их нельзя логировать (документируется).
- Long polling без событий может упереться в `read_timeout`; пользователь
  настраивает `JaicpConfig.read_timeout` под свой сценарий.
