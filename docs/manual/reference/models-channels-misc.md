# Прочие модели канала

### BotChannelTelephonyParams

Параметры телефонного канала.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `sip_trunk_id` | `int \| None` | нет | идентификатор SIP-транка |
| `recording_enabled` | `bool \| None` | нет | запись звонков включена |
| `accept_incoming` | `bool \| None` | нет | принимать входящие звонки |
| `config` | `TelephonyConfig \| None` | нет | конфигурация |

### ChatApiCustomData

Настройки канала CHAT_API в `customData`.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `block_form` | `bool \| None` | нет | блокировать форму |
| `callback_url` | `str \| None` | нет | URL обратного вызова |

### EmbedmentContainer

Контейнер встраивания виджета.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `id` | `str \| None` | нет | идентификатор |
| `enabled` | `bool \| None` | нет | включено |
