# Каналы

### ChannelService

Операции над каналами через публичный Channel API.

Методы:

- `async list(project_id: int) -> list[Channel]` — Получить неудалённые каналы проекта.
- `async get(channel_id: int) -> Channel` — Получить канал по числовому id.
- `async get_by_bot_id(bot_id: str) -> Channel` — Получить канал по строковому `botId`.
- `async create(project_id: int, payload: ChannelCreate) -> Channel` — Создать канал в проекте.
- `async update(channel_id: int, payload: ChannelUpdate) -> Channel` — Изменить канал.
- `async delete(channel_id: int) -> Channel` — Удалить канал.
