# Перечисления и константы

### ProjectSortField

Поле клиентской сортировки списка проектов в пределах страницы.

| Имя | Значение | Описание |
|---|---|---|
| `SHORT_NAME` | `short_name` | по короткому имени |
| `NAME` | `name` | по имени |
| `LAST_MODIFICATION_TIME` | `last_modification_time` | по времени изменения |

### AnalyticsFilter

Объединение типов фильтров аналитики: `TextFilter`, `DateTimeRangeFilter`,
`NumericRangeFilter`, `CheckboxFilter`, `RadioFilter`, `TreeFilter`,
`CustomFieldsInResponseFilter`, `CompositeFilter`. Дискриминатор — поле
`type`.

### ANALYTICS_SECTIONS

Разделы аналитики: `CLIENTS`, `SESSIONS`, `CLIENTS_DIALOGS`,
`REPORTS_ACTIVITY`, `REPORTS_EFFICIENCY`, `REPORTS_SESSION_TOPIC`,
`REPORTS_SESSION_RESULT`, `REPORTS_SCENARIO_ACTION`.

### AUTOMATION_STATUS_OPTIONS

Значения разметки автоматизации: `YES`, `NO`, `UNDEFINED`.

### BOT_CHANNELS_TYPES

Типы ботов: `CHAT_BOT`, `CALLS_BOT`.

### CALLS_BOT_CHANNEL_TYPES

Типы голосовых каналов: `DIALER`, `IVR`.

### CLASSIFICATION_ALGORITHMS

Алгоритмы классификации: `sts`, `regression`, `deeplearning`, `logreg`,
`transformer`.

### ENVIRONMENTS

Среды проекта: `JAICP_CLOUD`, `EXTERNAL`.

### INTENT_IMPORT_STRATEGIES

Стратегии импорта интентов: `overwrite`, `merge`, `unresolved`,
`cleanwrite`, `skipwrite`.

### INTERVAL_TYPES

Интервалы статистики: `HOUR`, `DAY`, `WEEK`, `MONTH`, `QUARTER`, `YEAR`.

### KNOWN_CHANNEL_TYPES

Известные типы каналов: `AZURE`, `CHAT_API`, `CHAT_WIDGET`, `TEST_WIDGET`,
`INSTAGRAM`, `VIBER`, `VK`, `SLACK`, `WECHAT`, `YANDEX`, `ALEXA`, `GOOGLE`,
`RESTERISK`, `DIALOGFLOW`, `MATTERMOST`.

### LOCALES

Языки проекта: `RU`, `EN`, `CN`.

### NAMED_ENTITY_RECORD_TYPES

Типы записей сущности: `pattern`, `synonyms`.

### NAMED_ENTITY_TYPES

Типы именованных сущностей: `dictionary`, `annotation`.

### PROJECT_CATEGORIES

Категории проекта: `GAMES`, `NEWS`, `E_COMMERCE`, `SUPPORT`,
`SMART_HOME`, `PRODUCTIVITY`, `OTHER`.

### PROJECT_WARNINGS

Предупреждения проекта: `GITHUB_WRONG_ACCOUNT_TOKEN`.

### REPORT_FILE_TYPES

Форматы файла отчёта: `XLSX`, `CSV`.

### REPORT_FILTER_KEYS

Ключи фильтров Reporter API: `SESSION_ID`, `SESSION_START_TIME`,
`SESSION_END_TIME`, `SESSION_LABELS`, `SESSION_RESULT`, `INITIATOR`,
`CALL_TASK_ID`, `CHANNEL_TYPE`, `BOT_ID`, `CLIENT_ID_OR_NAME`,
`CLIENT_JOIN_TIME`, `CLIENT_LAST_ACTIVITY_TIME`, `MESSAGE_TYPE`,
`MESSAGE_TIME`, `MESSAGE_TEXT`, `ANSWER_TEXT`, `MESSAGE_OR_ANSWER_TEXT`,
`MESSAGE_COUNT`, `LOG_LABELS`, `COMMENT_TEXT`, `NLP_CLASS`, `NLP_STATE`,
`INTENT`, `TRANSFER_TO_OPERATOR`, `WITHOUT_EMPTY_SESSIONS`,
`WITHOUT_EMPTY_MESSAGES`, `CUSTOM_FIELDS_IN_RESPONSE`,
`EXCEPTION_EXISTENCE`, `SESSION_DATA`, `STATE_ROUTES`,
`TEXT_CAMPAIGN_ID`, `TEXT_CAMPAIGN_RESULT`, `SESSION_TOPIC`,
`SCENARIO_ACTION`, `PERIOD`, `CHANNEL_NAME`, `BOT_REPLIES`, `CLIENT_TYPE`,
`AUTOMATION_STATUS`, `NPS`, `WITHOUT_TEST_SESSIONS`.

### REPORT_TASK_STATUSES

Статусы задач отчётов: `CREATED`, `STARTED`, `STOPPED`, `COMPLETED`,
`FAILED`, `DELETED`.

### REPOSITORY_AUTH_TYPES

Типы авторизации Git-репозитория: `PERSONAL_USER`, `GUEST_USER`.

### TRAINING_STATUSES

Статусы обучения NLP: `NONE`, `TRAINING`, `READY`, `FAILED`.

### TRANSFER_TO_OPERATOR_METHODS

Методы перевода на оператора: `SWITCH`, `TEXT`.

### TRANSFER_TO_OPERATOR_OPTIONS

Опции фильтра перевода: `ANY`, `WITH_TRANSFER`, `WITHOUT_TRANSFER`.
