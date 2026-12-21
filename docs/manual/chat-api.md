# Chat API

`ChatClient` работает с Chat API: синхронная и асинхронная отправка запроса
клиента, long polling событий, история переписки, сохранение и загрузка
состояния чат-приложения. Поддерживаются два режима авторизации.

**Channel-режим.** Токен канала передаётся в пути `/chatapi/{token}` на
отдельном хосте `chat_base_url`:

```python
import asyncio
from jaicp_api_client import ChatClient, JaicpConfig

async def main() -> None:
    config = JaicpConfig(
        base_url="https://<api-host>",
        chat_base_url="https://<chat-host>",
    )
    channel_token = "<token>"
    async with ChatClient(config=config, token=channel_token) as chat:
        reply = await chat.send("client-1", query="hello")
        assert reply.data.answer == "hello-ok"
        await chat.save_state("client-1", {"step": 1})
        assert (await chat.get_state("client-1")).root == {"step": 1}
        page = await chat.history("client-1")
        events = await chat.get_events("client-1", all=True, ts=0)
        print(len(page.messages), len(events.events))

asyncio.run(main())
```

**Unified-режим.** Единый токен с доступом `MESSAGING_API` идёт в
`Authorization: Bearer`, а токен канала — в заголовке `CHAT-API-TOKEN`.
Базовый URL берётся из `base_url`:

```python
import asyncio
from jaicp_api_client import BearerAuth, ChatClient, JaicpConfig

async def unified() -> None:
    channel_token = "<token>"
    unified_token = "<unified-token>"
    async with ChatClient(
        config=JaicpConfig(base_url="https://<api-host>"),
        token=channel_token,
        auth=BearerAuth(unified_token),
    ) as chat:
        reply = await chat.send("client-1", query="hello")
        print(reply.data.answer)

asyncio.run(unified())
```

## Отправка запросов

- `send(client_id, *, query=None, event=None, data=None, client_info=None,
  timestamp=None, cid=None)` — синхронный запрос. Нужно задать ровно одно
  из `query` или `event`. Возвращает `ChatResponse` с `data`, `client_id`,
  `question_id` и вложенными сообщениями в `data.replies`.
- `send_async(...)` принимает те же аргументы и возвращает `ChatQuestion` с
  `question_id`, не дожидаясь ответа бота. В облачном unified-режиме
  платформа отвечает на `POST .../async` пустым телом, поэтому `send_async`
  поднимает `ResponseDecodeError`. Для асинхронной отправки используйте
  channel-токен в пути.
- `data` — произвольные метаданные запроса; в отличие от тестового виджета,
  Chat API передаёт их боту.
- `client_info` задаёт имя и аватар клиента (`ChatClientInfo`), `cid` —
  идентификатор корреляции, `timestamp` — время сообщения.

## События, история и состояние

- `get_events(client_id, *, all=True, cid=None, ts=None)` — long polling.
  `all=False` оставляет только ответы оператора. `ts` задаёт стартовую
  отметку: epoch-миллисекунды (`0` передаётся), `datetime` (naive считается
  UTC) или строка `YYYY-MM-DDTHH:MM:SS.mmm`. Длительность long polling
  ограничена `read_timeout` из `JaicpConfig`.
- `history(client_id, *, date_from=None, date_to=None, page_size=10,
  page_num=0)` возвращает страницу `ChatHistoryPage`. `date_from` и
  `date_to` — epoch-миллисекунды.
- `get_state(client_id)` возвращает `ChatState`; состояние лежит в поле
  `.root` и должно быть JSON-объектом. Если состояния нет, поднимается
  `ChatStateNotFoundError`.
- `save_state(client_id, state)` принимает словарь или `ChatState` и
  сохраняет произвольный JSON-объект.
- `client_id` в путях кодируется как сегмент пути и проверяется до запроса:
  пустой идентификатор или разделители пути не отправляются.

## Ошибки

Коды платформы с префиксом `chatadapter.*` переводятся в типизированные
ошибки:

- `ChatChannelNotFoundError` — канал не найден или отключён;
- `ChatStateNotFoundError` — состояние клиента отсутствует;
- `ChatValidationError` — неверный запрос;
- `ChatPlatformError` — ошибка платформы Chat API;
- `ChatError` — общий предок с `error_code` и `error_message`.

Ошибки шлюза без кода `chatadapter.*` остаются `AuthenticationError` или
другим `ApiError`. Перевод работает и тогда, когда `ApiError.body` обрезан
лимитом размера ответа.

## Ограничения и безопасность

- Токен канала в channel-режиме находится в URL, поэтому поднимите логгер
  `httpx` до `WARNING`. Текст запросов библиотека не логирует; `ApiError.body`
  и `ChatError.error_message` могут содержать токен или текст сообщения — не
  логируйте их.
- Модели `ChatRequest`, `ChatResponse`, `ChatResponseData` и `ChatState`
  скрывают текст, токен, метаданные и состояние из `repr`/`str`.
  `model_dump()` и `model_dump_json()` раскрывают значения — не пишите дампы
  в логи.
- Chat API расходует лимит уникальных пользователей тарифа. При его
  исчерпании бот отвечает заглушкой `Извините, работа временно
  приостановлена` с `nlpClass: null`.
- On-prem 2026.1/2026.2, ответ `humanResponse` без оператора и точный формат
  `timestamp` в запросе требуют проверки. Упрощённый `GET /chatapi/{token}` и
  управление статусами сообщений в клиент не входят.
