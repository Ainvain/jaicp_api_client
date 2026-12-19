# Chat API JAICP: проверенные факты

Проверено на облачном тестовом инстансе 2026-12-19 на временных проектах с
каналом `CHAT_API` и опубликованным ботом. Сырые ответы с токенами и
идентификаторами остались вне репозитория. На on-prem 2026.1/2026.2 не
проверялось. Статусы: `проверено`, `требует проверки`.

## Авторизация и адреса

- Токен канала Chat API работает в пути `<chat-host>/chatapi/{token}` на
  отдельном хосте чата (в облаке он отличается от хоста панели/публичного
  API; в клиенте — `chat_base_url`). Токен содержит `:`; платформа одинаково
  принимает `:` в исходном и percent-encoded виде. — проверено
- Единый токен с доступом `MESSAGING_API` работает на `<api-host>` по пути
  `/api/v1/messaging/chatapi/...` только вместе с `Authorization: Bearer` и
  заголовком `CHAT-API-TOKEN: <токен канала>`. Без `CHAT-API-TOKEN` ответы —
  `403`/`405`/`404`; без Bearer — `403 apigateway.common.missing_access_token`.
  С обоими заголовками работают синхронная отправка, события, история и
  состояние. — проверено (облако, 2026-12-19)
- В unified-режиме `POST /api/v1/messaging/chatapi/async` возвращает `200` с
  пустым телом и заголовком `z-request-id` (он не равен `questionId`), а
  channel-режим `POST /chatapi/{token}/async` возвращает
  `{"questionId": "<uuid>"}`. — проверено
- Токен канала для unified-режима должен быть ASCII (в заголовке); при
  не-ASCII `httpx` падает с `UnicodeEncodeError`, поэтому клиент отклоняет
  такой токен до запроса. — проверено

## Отправка запросов

- `POST /chatapi/{token}` принимает JSON запроса (`query` или `event`,
  `clientId`, опционально `data`, `clientInfo`, `timestamp`, `cid`) и
  отвечает `200 application/json` объектом ответа бота/оператора. — проверено
  (бот)
- Ответ содержит `token` (секрет), `clientId`, `questionId`, `data` и
  `timestamp` (`YYYY-MM-DDTHH:MM:SS.mmm`, UTC без часового пояса),
  `blockForm`; в событиях также `status`. В `data`: `nlpClass`, `confidence`,
  `answer`, `replies`, `newSessionStarted`, `transitionHistory`,
  `stateHistory`, `isNewClient`, `isNeedToSaveToReporter`, `endSession`,
  `messageTimestamp` (epoch-мс); возможны поля `$response`. — проверено
- Формат `timestamp` в запросе `send` (`YYYY-MM-DDTHH:MM:SS.mmm`) — по
  спецификации; явный `timestamp` в разведочных запросах не передавался. —
  требует проверки

## Асинхронные события

- `GET /chatapi/{token}/events` (long polling) принимает `clientId`, `ts`
  (epoch-мс, включая `0`, или строка ISO) и `all`; без `ts` запрос тоже
  принимается и ждёт событие. — проверено
- `all=true` или отсутствие `all` возвращает события запроса и ответа бота;
  `all=false` без ответов оператора ждёт long polling (в пробе дольше 8 с). —
  проверено (бот; `humanResponse` — по спецификации)
- Ответ: `{"hasMore": bool, "events": [{"timestamp": int, "type":
  "request"|"botResponse"|"humanResponse", "event": {...}}]}`. Вложенный
  `request` содержит `clientId`, `questionId`, `query`/`event`, `timestamp`,
  `token`; `botResponse`/`humanResponse` — поля ответа. — проверено (бот)
- Long polling ограничен клиентским `read_timeout`; отдельного метода
  закрытия потока нет. — проверено

## История и состояние

- `GET /chatapi/{token}/client/{clientId}/history` принимает `dateFrom`,
  `dateTo` (epoch-мс), `pageSize` (по умолчанию 10), `pageNum` (по умолчанию 0)
  и отвечает `{"pageSize", "pageNumber", "total", "messages": [{"type",
  "message": {...}}]}`. — проверено
- В истории наблюдались `type: "botResponse"` и `type: "request"`;
  `humanResponse` — по спецификации. — проверено (бот)
- `GET /chatapi/{token}/client/{clientId}/state` для неизвестного клиента
  отвечает `404 chatadapter.validation.chat_state_not_found`; `POST` с
  произвольным JSON-объектом сохраняет состояние (`200` с пустым телом), после
  чего `GET` возвращает его без изменений. — проверено
- В теле ошибок `chat_state_not_found` и `token_not_found` может быть указан
  токен/идентификатор; тело и `error_message` нельзя логировать. — проверено

## Ошибки

- Неизвестный токен — `404 chatadapter.validation.token_not_found`; пустой
  `query`/`clientId` — `400 chatadapter.validation.parameter_must_be_filled`;
  отсутствие `clientId` в events — `400` без `chatadapter`-кода. — проверено
- `ApiError.body` ограничено 4096 символами: при длинном `message` JSON
  обрезается, но поле `error` обычно остаётся в начале тела. Клиент
  переводит коды `chatadapter.validation.token_not_found`,
  `chatadapter.validation.chat_state_not_found`, прочие
  `chatadapter.validation.*` и прочие `chatadapter.*` в
  `ChatChannelNotFoundError`, `ChatStateNotFoundError`,
  `ChatValidationError` и `ChatPlatformError`. — проверено
- Ошибки шлюза без `chatadapter`-кода (например, `403 Forbidden` unified)
  остаются `AuthenticationError`/`ApiError`. — проверено

## Безопасность и ограничения

- Токен канала в channel-режиме находится в URL; `httpx` на уровне INFO
  логирует полный URL — поднимите логгер `httpx` до `WARNING`. Транспорт
  маскирует токен в своих логах/исключениях (`sensitive_url_values`), но
  `ApiError.body`/`error_message` могут содержать токен и текст. — проверено
- `repr`/`str` моделей Chat API скрывают токен, текст, данные, клиентские
  поля, историю/события и состояние; `model_dump()`/`model_dump_json()`
  раскрывают значения — дампы не логировать. — проверено
- Chat API расходует лимит уникальных пользователей тарифа: при его
  исчерпании (в пробе 25/25 на Free) бот отвечает
  `Извините, работа временно приостановлена` с `nlpClass: null`, тогда как
  тестовый виджет R6 продолжает работать и лимит не расходует. — проверено
  (облако, 2026-12-20)
- E2E R9 использует фиксированные `clientId` для отправки запросов и
  отдельные случайные `clientId` для проверок состояния; при ответе-заглушке
  об исчерпании лимита тест пропускается с пояснением. — решение теста
- Упрощённый `GET /chatapi/{token}` (текст в query) и управление статусами
  сообщений в клиент не входят. — решение этапа
- `humanResponse` без операторского канала, on-prem 2026.1/2026.2 (хосты,
  `chat_base_url`, заголовок `CHAT-API-TOKEN`) и формат `timestamp` запроса —
  требуют проверки.
