# Виджет канала: основные модели

### Avatar

Аватары виджета.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `show` | `bool \| None` | нет | показывать |
| `assistant_avatar_url` | `str \| None` | нет | URL аватара ассистента |
| `operator_avatar_url` | `str \| None` | нет | URL аватара оператора |
| `size` | `int \| None` | нет | размер |
| `user_avatar_url` | `str \| None` | нет | URL аватара пользователя |

### Bubble

Всплывающее сообщение виджета.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `show` | `bool \| None` | нет | показывать |
| `delay` | `int \| None` | нет | задержка |
| `bubbletext` | `str \| None` | нет | текст пузыря |
| `mobile_bubbletext` | `str \| None` | нет | текст пузыря на мобильных |

### Captions

Подписи виджета.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `input_placeholder` | `str \| None` | нет | подсказка поля ввода |

### ChatWidgetOptions

Настройки виджета чата (спецификация плюс подтверждённые облаком поля).

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `show_logo` | `bool \| None` | нет | показывать логотип |
| `logo` | `str \| None` | нет | логотип |
| `percentage` | `int \| None` | нет | процент |
| `copy_source` | `str \| None` | нет | показывать источник |
| `headline` | `Headline \| None` | нет | заголовок |
| `names` | `Names \| None` | нет | имена |
| `send_btn` | `ShowToggle \| None` | нет | кнопка отправки |
| `block_form` | `ShowToggle \| None` | нет | блокировать форму |
| `avatar` | `Avatar \| None` | нет | настройки аватара |
| `link_preview` | `ShowToggle \| None` | нет | предпросмотр ссылки |
| `captions` | `Captions \| None` | нет | подписи к элементам |
| `file_upload` | `FileUpload \| None` | нет | настройки загрузки файлов |
| `position` | `str \| None` | нет | позиция |
| `involvement` | `Involvement \| None` | нет | настройки вовлечения |
| `bubble` | `Bubble \| None` | нет | настройки пузыря сообщения |
| `session_by_user_message` | `SessionByUserMessage \| None` | нет | сессия по сообщению пользователя |
| `position_offset` | `PositionOffset \| None` | нет | смещение позиции |
| `palette` | `Palette \| None` | нет | палитра |
| `font` | `str \| None` | нет | шрифт |
| `sizes` | `Sizes \| None` | нет | размеры |
| `buttons_same_place` | `bool \| None` | нет | кнопки в одном месте |
| `sound_notification` | `SoundNotification \| None` | нет | звуковое уведомление |
| `embedment_container` | `EmbedmentContainer \| None` | нет | контейнер встраивания |
| `show_close_button` | `bool \| None` | нет | показывать кнопку закрытия |
| `show_spinner` | `bool \| None` | нет | показывать индикатор загрузки |
| `hide_powered_by_just_ai` | `bool \| None` | нет | скрыть отметку Just AI. JSON-алиас: `hidePoweredByJustAI`. |
| `is_auto_deploy` | `bool \| None` | нет | автопубликация |

### ChatWidgetParams

Параметры виджета канала.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `theme` | `str \| None` | нет | тема оформления |
| `position` | `str \| None` | нет | позиция |
| `percentage` | `int \| None` | нет | процент |
| `widget_options` | `ChatWidgetOptions \| None` | нет | опции виджета |

### Headline

Заголовок виджета.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `show` | `bool \| None` | нет | показывать |
| `text` | `str \| None` | нет | текст |

### Involvement

Настройки вовлечения виджета.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `enabled` | `bool \| None` | нет | включено |
| `events` | `list[dict[str, Any]] \| None` | нет | события |

### Names

Имена участников в виджете.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `show` | `bool \| None` | нет | показывать |
| `assistant_name` | `str \| None` | нет | имя ассистента |
| `user_name` | `str \| None` | нет | имя пользователя |
| `operator_default_name` | `str \| None` | нет | имя оператора по умолчанию |
