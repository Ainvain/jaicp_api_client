# Chat API: клиент

### ChatClient

Клиент Chat API: отправка запросов, события, история и состояние.

Методы:

- `from_transport(transport: HttpTransport, *, token: Secret | str, unified: bool = False) -> ChatClient` — Создать клиент поверх готового транспорта.
- `async send(client_id: str, *, query: str | None = None, event: str | None = None, data: Mapping[str, Any] | None = None, client_info: ChatClientInfo | None = None, timestamp: datetime | str | None = None, cid: str | None = None) -> ChatResponse` — Синхронно отправить запрос клиента в чат.
- `async send_async(client_id: str, *, query: str | None = None, event: str | None = None, data: Mapping[str, Any] | None = None, client_info: ChatClientInfo | None = None, timestamp: datetime | str | None = None, cid: str | None = None) -> ChatQuestion` — Асинхронно отправить запрос клиента в чат.
- `async get_events(client_id: str, *, all: bool = True, cid: str | None = None, ts: int | datetime | str | None = None) -> ChatEventsPage` — Получить асинхронные события чата (long polling).
- `async history(client_id: str, *, date_from: int | None = None, date_to: int | None = None, page_size: int = 10, page_num: int = 0) -> ChatHistoryPage` — Получить страницу истории переписки с клиентом.
- `async get_state(client_id: str) -> ChatState` — Загрузить состояние чат-приложения для клиента.
- `async save_state(client_id: str, state: Mapping[str, Any] | ChatState) -> None` — Сохранить состояние чат-приложения для клиента.
- `async aclose() -> None` — Закрыть транспорт, если клиент создал его сам.
