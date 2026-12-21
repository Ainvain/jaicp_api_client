# Справочник API

Полный справочник публичных методов, моделей, перечислений и ошибок
`jaicp-api-client`. Главы с примерами — в [руководстве](../README.md).

## Формат

Каждый публичный экспорт описан заголовком `### Имя`. Методы класса
перечислены строками «- сигнатура — описание», свойства — без скобок. Поля
Pydantic/dataclass-моделей сведены в таблицу «Поле | Тип | Обяз. | Описание»,
перечисления — в таблицу «Имя | Значение | Описание». Для констант указаны
все значения, для функций — сигнатура и параметры.

## Файлы

| Файл | Содержимое |
|---|---|
| [chat.md](chat.md) | Chat API: клиент — `ChatClient` |
| [config-http.md](config-http.md) | Конфигурация, транспорт и авторизация — `JaicpConfig`, `HttpTransport`, `Auth`, `BearerAuth`, `WebSessionAuth`, `Secret`, `mask_url`, версия |
| [errors.md](errors.md) | Ошибки — иерархия исключений и их атрибуты |
| [models-base.md](models-base.md) | Базовые модели и разбор ответов — `ApiModel`, `parse_into`, `parse_list_into`, `parse_string_list`, `Pagination` |
| [models-channels-layout.md](models-channels-layout.md) | Виджет канала: оформление и элементы — палитра, смещения, кнопки, размеры, звук |
| [models-channels-misc.md](models-channels-misc.md) | Прочие модели канала — телефония канала, Chat API, контейнер встраивания |
| [models-channels-widget.md](models-channels-widget.md) | Виджет канала: основные модели — аватар, пузыри, параметры и опции чат-виджета |
| [models-channels.md](models-channels.md) | Модели канала — `Channel`, `ChannelCreate`, `ChannelUpdate`, `ChannelList`, `RepositoryReference`, `FileUpload`, `BotChannelCustomData` |
| [models-chat.md](models-chat.md) | Модели Chat API — запросы, ответы, события, история, состояние |
| [models-enums.md](models-enums.md) | Перечисления и константы — `ProjectSortField`, `AnalyticsFilter`, константы платформы |
| [models-projects-extended.md](models-projects-extended.md) | Расширенные настройки проекта — расширенные настройки, внешний NLU, MLP, мягкая валидация |
| [models-projects-git.md](models-projects-git.md) | Git, шаблоны и параметры проекта — Git-интеграция, шаблон, очистка, теги, ML/NLU-настройки |
| [models-projects.md](models-projects.md) | Основные модели проекта — `Project`, `ProjectCreate`, `ProjectUpdate`, `ProjectList`, `ProjectSettings` |
| [models-reports-data.md](models-reports-data.md) | Данные сессий, сообщений и клиентов — модели выборок и статистики |
| [models-reports-filter-options.md](models-reports-filter-options.md) | Опции и настройки фильтров — варианты, опции и настройки фильтров |
| [models-reports-filters.md](models-reports-filters.md) | Фильтры отчётов — типы фильтров аналитики |
| [models-reports-labels-experiments.md](models-reports-labels-experiments.md) | Метки, эксперименты и сводка автоматизации — метки, эксперименты, `AutomationReport` |
| [models-reports-tasks.md](models-reports-tasks.md) | Задачи и настройки отчётов — `ReportRequest`, `ReportSettings`, `ReportTask` и др. |
| [models-speech-configs.md](models-speech-configs.md) | Конфигурации провайдеров ASR и TTS — `*AsrConfig`, `*TTSConfig` |
| [models-speech-providers.md](models-speech-providers.md) | Провайдеры речи — `SpeechProvider*` |
| [models-speech.md](models-speech.md) | Настройки ASR и TTS — `AsrConfig`, `TtsConfig`, аудио и диагностика |
| [models-telephony.md](models-telephony.md) | Телефония — `TelephonyConfig`, `InternalTrunkConfig`, `NoiseConfig`, `SpeechProvider` |
| [nlp-entities.md](nlp-entities.md) | NLP Direct: сущности и словарь опечаток — `EntitiesService`, `SpellerService` |
| [nlp-intents.md](nlp-intents.md) | NLP Direct: интенты — `IntentsService` |
| [nlp-models-analysis.md](nlp-models-analysis.md) | Модели разметки и анализа — `AnalyzeRequest`, `PhraseMarkup`, `WordMarkup` и др. |
| [nlp-models-entities.md](nlp-models-entities.md) | Модели сущностей и словаря — `NamedEntity`, записи, страницы, `SpellerEntry` |
| [nlp-models-inference-training.md](nlp-models-inference-training.md) | Модели разбора фраз и обучения — `Inference*`, `TrainingStatus` |
| [nlp-models-intents.md](nlp-models-intents.md) | Модели интентов — `Intent`, `IntentCreate`, `IntentUpdate` и др. |
| [nlp-training-inference.md](nlp-training-inference.md) | NLP Direct: обучение и разбор — `TrainingService`, `InferenceService` |
| [nlp.md](nlp.md) | NLP Direct: клиент и проект — `NlpDirectClient`, `NlpProjectService`, `NluProjectData`, `NluProjectInfo` |
| [public-channels.md](public-channels.md) | Каналы — `ChannelService` |
| [public-deploy.md](public-deploy.md) | Публикация и Async API — `DeployService`, `AsyncEventService` и модели деплоя |
| [public-projects.md](public-projects.md) | Публичный клиент и проекты — `PublicClient`, `ProjectService` |
| [public-reports.md](public-reports.md) | ReporterService — все методы Reporter API v2 |
| [report-parsing.md](report-parsing.md) | Разбор файлов отчётов — `parse_report`, `ReportTable` |
| [web-content.md](web-content.md) | Содержимое проекта и токен NLP — `ProjectContentService`, `NlpTokenService`, модели контента |
| [web-logs-widget.md](web-logs-widget.md) | Серверные логи и тестовый виджет — `ServerLogsService`, `TestWidgetService` и модели |
| [web-reports.md](web-reports.md) | Файлы отчётов — `ReportFilesService`, `ReportFile` |
| [web-settings.md](web-settings.md) | Переменные среды, секреты и резервная копия — `EnvVarsService`, `SecretsService`, `ProjectBackupService`, модели |
| [web.md](web.md) | Веб-клиент и аккаунты — `WebClient`, `AccountResolver`, `AccountService`, `Account`, сессия |
