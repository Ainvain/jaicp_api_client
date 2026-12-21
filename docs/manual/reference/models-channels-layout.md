# Виджет канала: оформление и элементы

### Palette

Палитра виджета.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `headline_background_color` | `str \| None` | нет | фон заголовка |
| `headline_text_color` | `str \| None` | нет | цвет текста заголовка |
| `chat_background_color` | `str \| None` | нет | цвет фона чата |
| `chat_background_opacity` | `int \| None` | нет | прозрачность фона чата |
| `user_message_background_color` | `str \| None` | нет | фон сообщений пользователя |
| `user_message_text_color` | `str \| None` | нет | цвет текста сообщений пользователя |
| `bot_message_background_color` | `str \| None` | нет | фон сообщений бота |
| `bot_message_text_color` | `str \| None` | нет | цвет текста сообщений бота |
| `form_buttons_color` | `str \| None` | нет | цвет кнопок формы |
| `form_text_color` | `str \| None` | нет | цвет текста формы |
| `avatar` | `dict[str, Any] \| None` | нет | настройки аватара |

### PositionOffset

Смещение виджета.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `bottom` | `int \| None` | нет | отступ снизу |
| `right` | `int \| None` | нет | отступ справа |

### SessionByUserMessage

Сессия по сообщению пользователя.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `show` | `bool \| None` | нет | показывать |
| `welcomemessage` | `str \| None` | нет | приветственное сообщение |
| `delay` | `int \| None` | нет | задержка |
| `buttons_show` | `bool \| None` | нет | показывать кнопки |
| `buttons` | `list[dict[str, Any]] \| None` | нет | кнопки |

### ShowToggle

Флаг показа элемента виджета.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `show` | `bool \| None` | нет | показывать |

### Sizes

Размеры шрифтов виджета.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `font` | `str \| None` | нет | шрифт |
| `avatar` | `str \| None` | нет | размер аватара |

### SoundNotification

Звуковое уведомление виджета.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `option` | `str \| None` | нет | вариант |
| `sound` | `str \| None` | нет | звук |
