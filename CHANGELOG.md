# Журнал изменений

Формат — [Keep a Changelog](https://keepachangelog.com/ru/1.1.0/), версии — [SemVer](https://semver.org/lang/ru/).

## [Unreleased]

### Added

- Каркас проекта: `pyproject.toml`, src-layout, pre-commit, лицензия MIT.
- Соглашения разработки, git-процесс, процесс агентской разработки, система документации.
- Ядро клиента: `JaicpConfig` с валидацией, `from_env`, CA-бандлом и прокси без отключения TLS-проверки.
- Иерархия ошибок `JaicpError` с маппингом HTTP-статусов, маскированием URL и телом ответа только в атрибуте.
- Авторизация: `BearerAuth` для публичного API и `WebSessionAuth` (ленивый вход, `x-xsrf-token`, перелогин после 401, выход).
- `HttpTransport`: раздельные таймауты, ретраи идемпотентных запросов на сетевые ошибки и 502/503/504, повтор после 401, `request_json`.
- Публичные экспорты в `jaicp_api_client` и `NullHandler` для логгера библиотеки.
- E2E-проверки ядра, пропускаемые без переменных `JAICP_*`.
- `Secret` — маскирующая обёртка над секретной строкой с pydantic-схемой; `ModelDecodeError` — ошибка несоответствия ответа модели без раскрытия значений.
- Модели Project API и Channel API по спецификациям платформ (вложенные настройки NLU, виджета, телефонии) с `extra="allow"`, явными алиасами нестандартных ключей и константами перечислимых значений.
- `ProjectService`: список с пагинацией и клиентской сортировкой, чтение по id и short name, создание (в том числе из шаблона), изменение, удаление, клонирование.
- `ChannelService`: список, чтение по id и `botId`, создание, изменение с подстановкой обязательных полей, удаление.
- `PublicClient` — фасад публичного контура с сервисами `projects` и `channels`.
- E2E-сценарии CRUD проекта и канала с очисткой созданных объектов.
- `WebClient` — фасад недокументированного веб-контура (`editorbe`, `integrationadapter`) с заголовком `Product: botadmin` и автоопределением `accountId`.
- `EnvVarsService`: список, создание, изменение и удаление переменных среды проекта; сохранение флага `isExported` при обновлении; публикация изменений через `apply()` и опция `auto_apply`.
- `SecretsService`: запись, ротация и удаление секретов, список только имён и метаданных.
- `ProjectBackupService`: экспорт проекта в zip и импорт архива (multipart).
- `AccountResolver` с кэшированием `accountId`; модели `EnvVar`, `SecretMetadata`; общий модуль `validation.py`; `parse_list_into`; multipart-параметр `files` в транспорте.
- Тесты Git-полей публичных моделей и E2E-сценарии веб-контура.
- NLP Direct API: `NlpDirectClient` с сервисами `intents`, `entities`, `training`, `inference`, `speller`, `project`; модели и константы NLP; read-merge-write для интентов и сущностей; размещение `clientId` по спецификации; экспорт/импорт NLU-данных и файлов интентов; словарь опечаток; `NlpTrainingError` и `wait_for_training` с инжектируемыми `sleep`/`monotonic`.
- `NlpTokenService` в `WebClient` (`nlp_token`): идемпотентное чтение/выпуск, ротация и отзыв токена через веб-сессию; голый UUID в ответе проверяется и возвращается как `Secret`.
- Маскирование токена в пути: `HttpTransport(sensitive_url_values=...)`, `add_sensitive_url_values`, повторяющиеся query-параметры `params`, `secrets` в `mask_url` и исключениях (`ApiError`, `RateLimitError`, `TransportError`, `ResponseDecodeError`), `validate_intent_path`.
- База знаний `docs/knowledge/nlp-direct-api.md`, раздел README по NLP Direct API и E2E-сценарии R3.

### Fixed

- Пробелы и `\r` по краям значений `JAICP_*` и учётных данных больше не ломают запросы: значения обрезаются, пробельные считаются незаданными.
