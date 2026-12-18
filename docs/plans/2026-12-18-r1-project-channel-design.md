# R1. Project API и Channel API — дизайн

- Статус: approved
- Дата: 2026-12-18
- Ревьювер: plans-reviewer
- Вердикт: approved (ревизия 3, 2026-12-18)
- Ревизия: 3 (учтены замечания второго ревью: алиас projectSettingsData, сортировка, открытые перечисления, типы полей, семантика None, ChannelList, кодирование пути, заглушка шаблона, model_dump)

## Цель

Дать клиенту полный CRUD проектов и каналов JAICP, достаточный для сценария CI: создать проект (в том числе из шаблона), клонировать существующий, прочитать по id и по short name, изменить, удалить; создать канал, прочитать, изменить конфигурацию, привязать к ветке репозитория, включить автопубликацию и удалить.

## Границы (что не входит)

- Публикация бота в канал и поллинг `GET /api/v1/async/events` — этап R4.
- Переменные среды, секреты проекта и Git-интеграция — этап R2.
- Интенты, сущности и обучение — этап R3.
- Операторские каналы (`operator-channel-api`) — вне охвата клиента (см. `docs/knowledge/public-api.md`).
- Серверная сортировка списка проектов: облако отвечает 400 на `sortingField`/`sortingOrder`; сортировка выполняется клиентом (см. «Варианты и выбор»).

## Проверенные факты

Получены на облачном инстансе 2026-12-18, записаны в `docs/knowledge/public-api.md`:

- `GET /api/v1/projects` отдаёт `{"projects": [...], "paging": {"pageNum", "pageSize", "totalCount"}}`; пагинация — `page` (с нуля) и `size`, по умолчанию 20.
- `POST /api/v1/projects` с телом `{"name"}` создаёт проект: `defaultBranch=master`, `contentDirectory=.`, `projectSettingsData.language=ru`, `classificationAlgorithm=sts`, автоматически создаётся один канал.
- `template: {"name": "<template-name>"}` применяется при создании: имя встроенного шаблона берётся из спецификации или интерфейса; проверено на одном из встроенных шаблонов.
- Приём `projectSettingsData` в `POST /api/v1/projects` не проверялся: подтверждён только `PUT`. E2E создаёт проект с `project_settings` и проверяет, что настройки применились; до пробы — «требует проверки».
- `PUT /api/v1/projects/{id}` частичный: обязателен только `name`; меняются переданные `name`, `description`, `projectSettingsData`, остальные поля сохраняются.
- `POST /api/v1/projects/{id}/clone?name=<имя>` синхронный: 200 с новым `ProjectDto`; `shortName` отличается от исходного.
- `DELETE /api/v1/projects/{id}` возвращает 200 с `ProjectDto` удалённого проекта.
- `GET /api/v1/bot-channels?projectId={id}` отдаёт `{"items": [...]}`; удалённые каналы в список не попадают; в `project.botChannels` удалённые остаются, чтение их по id даёт 500.
- `POST /api/v1/bot-channels?projectId={id}` работает без `accessToken` (платформа генерирует токен формата 8 букв:40 символов); переданный токен проверяется платформой на сложность, при несоответствии 400 `botadmin.common.weak_auth_token`.
- `PUT /api/v1/bot-channels/{id}` частичный: меняются только переданные поля, остальные и недокументированные сохраняются; обязательны `accessToken` и `channelName`; поле запроса `isBlock` читается как `isBlocked`.
- `isAutoDeploy` у нового канала по умолчанию `true`; `repositoryReference` вида `{"type": "BRANCH", "value": "main"}` принимается и сохраняется.
- `botId` канала имеет вид `<projectShortName>-<channelId>`; `GET /api/v1/bot-channels/{botId}/by-bot-id` работает.
- `DELETE /api/v1/bot-channels/{id}` возвращает 200 с каналом и `isRemoved: true`.
- Ответ канала содержит `accessToken`, `verifyToken`, `applicationToken`; реальные ответы содержат поля сверх спецификации: `isCheckStatus`, `massMessagingRestricted`, `webhookUrl`, `sessionCount`, `botserverBotId`.

## Варианты и выбор

**Форма API: сервисы + фасад.** Рассмотрены сервисы поверх транспорта, один фасад и оба вместе. Выбран вариант «оба»: `ProjectService`/`ChannelService` принимают готовый `HttpTransport` (тестируются через `httpx.MockTransport`, комбинируются с любым контуром авторизации), а фасад собирает их для типового сценария CI. Дизайн R0 обещал фасады `PublicClient`/`WebClient`, поэтому фасад называется `PublicClient`: он владеет только public-транспортом. Единый `JaicpClient` из R0 отклонён и не вводится; `WebClient` появится на этапе R2 вместе с веб-сессией.

**Сортировка списка проектов.** Серверную сортировку облако отвергает (400), поэтому `ProjectService.list` принимает `sort_by: ProjectSortField | None` и `descending: bool` и сортирует элементы запрошенной страницы на клиенте. В `ProjectDto` нет даты создания, поэтому `ProjectSortField` — `StrEnum` со значениями `short_name`, `name`, `last_modification_time`; `total_count` не меняется. Правила сравнения: `last_modification_time` — `datetime` (pydantic разбирает ISO 8601 из ответа), строки (`short_name`, `name`) — по `casefold()`, сортировка стабильная. `descending=True` без `sort_by` — `ConfigurationError`. Сортировка в пределах страницы документируется в docstring, чтобы не создавать ложного впечатления глобальной сортировки.

**Секреты в моделях.** Поля-секреты оборачиваются в `Secret`: значение можно получить только явным `reveal()`, `repr`/`str`/`f-string` показывают маску. Это нужно, чтобы `accessToken` канала не попал случайно в лог или сообщение об ошибке, но остался доступен коду (запись в `PUT`, будущий Chat API в R8).

**Глубина типизации.** Полная типизация DTO по спецификации плюс поля, подтверждённые облаком; `extra="allow"` оставлен как страховка от полей будущих сборок.

## Влияние на публичный API

- `jaicp_api_client.__all__` расширяется: `PublicClient`, `ProjectService`, `ChannelService`, `Secret`, `ModelDecodeError`, модели (`Project`, `ProjectList`, `ProjectCreate`, `ProjectUpdate`, `Pagination`, `Channel`, `ChannelList`, `ChannelCreate`, `ChannelUpdate`, `RepositoryReference` и вложенные DTO), `ProjectSortField` и константы-кортежи `KNOWN_CHANNEL_TYPES`, `REPOSITORY_AUTH_TYPES`, `BOT_CHANNELS_TYPES`, `CALLS_BOT_CHANNEL_TYPES`, `CLASSIFICATION_ALGORITHMS`, `PROJECT_CATEGORIES`, `ENVIRONMENTS`, `LOCALES`, `PROJECT_WARNINGS`.
- Существующие имена R0 и сигнатуры `HttpTransport`, `JaicpConfig`, `BearerAuth`, `WebSessionAuth` не меняются.
- `errors.py` расширяется аддитивно: новый класс `ModelDecodeError`, существующая иерархия не меняется.
- Зависимостей не добавляется: pydantic v2 уже в проекте.
- Версия остаётся pre-alpha `0.0.1`; записи добавляются в раздел `[Unreleased]` файла `CHANGELOG.md`, в `README.md` — раздел «Проекты и каналы».

## Архитектура

```
src/jaicp_api_client/
    secrets.py              # Secret
    models/
        __init__.py         # реэкспорт моделей
        base.py             # ApiModel: алиасы camelCase, populate_by_name, extra="allow"
        enums.py            # энумы и константы
        project.py          # Project, ProjectSettings и вложенные DTO, ProjectCreate, ProjectUpdate, ProjectList
        channel.py          # Channel, ChatWidget*, RepositoryReference, ChannelCreate, ChannelUpdate
        telephony.py        # TelephonyConfig и вложенные DTO
    services/
        __init__.py
        projects.py         # ProjectService
        channels.py         # ChannelService
    client.py               # PublicClient
```

Сервис валидирует аргументы, формирует путь и query-параметры, вызывает `request_json` и разбирает ответ в модель. Транспорт R0 не меняется. Таймауты, ретраи и TLS наследуются от `JaicpConfig` через транспорт; методы R1 их не переопределяют. Ошибки транспорта не переупаковываются.

## Интерфейсы

### Соглашения моделей

- Базовый класс `ApiModel(BaseModel)`: `alias_generator=to_camel`, `populate_by_name=True`, `extra="allow"`. Поля пишутся в snake_case, JSON — в camelCase; для ключей, не сводящихся к camelCase, задаётся явный `Field(alias=...)`. Подтверждённые исключения: `project_settings` в `ProjectCreate`/`ProjectUpdate` → `projectSettingsData`; `ExtendedProjectSettings.classic_ml_settings` → `classicMLSettings`; `CnnSettings.kernel_sizes` → `kernel_sizes`; `c` в `ClassicMLSettings`/`LogregSettings` → `C`; `ChatWidgetOptions.hide_powered_by_just_ai` → `hidePoweredByJustAI`. Unit-тест сверяет множество ключей `model_json_schema(by_alias=True)` запросных и ответных моделей с эталонным списком из спецификации и проверяет, что тело `POST`/`PUT` проекта содержит ключ `projectSettingsData`, а не `projectSettings`.
- Запросные модели (`ProjectCreate`, `ProjectUpdate`, `ChannelCreate`, `ChannelUpdate`) наследуют `ApiModel`; в JSON уходит `model_dump(by_alias=True, exclude_unset=True)`, поэтому не переданные вызывающим поля не отправляются и платформа применяет свои значения по умолчанию. Все поля запросных моделей, кроме обязательных, по умолчанию `None`. Явно переданное `None` уходит в теле как `null` (кроме `ChannelUpdate.channel_name`/`access_token`: `None` для них значит «не менять» и исключается до наложения на текущий канал).
- Поля-секреты в ответах — `Secret`, необязательное; в запросах — `Secret` или `str`, необязательное (обычная строка принимается как есть). Pydantic-схема `Secret` валидирует `str` и сериализует через `reveal()`. Следствие: `model_dump()` и `model_dump_json()` содержат раскрытое значение — это документируется как небезопасное для логов; `repr` и `str` модели маскируют секрет. В теле запроса `accessToken` уходит раскрытой строкой, как требует платформа.
- Не путать: в ответе `Channel.is_blocked` (`isBlocked`), в `ChannelUpdate.is_block` (`isBlock`) — имена полей платформы проверены.

### Secret

```python
class Secret:
    __slots__ = ("_value",)
    def __init__(self, value: str | None) -> None: ...
    def reveal(self) -> str | None: ...   # единственный способ получить значение
    def __repr__(self) -> str: ...        # "<secret>" или "<empty secret>"
    def __str__(self) -> str: ...         # как repr
    def __bool__(self) -> bool: ...       # False для None и ""
    def __eq__(self, other: object) -> bool: ...  # только с Secret, иначе NotImplemented
    def __hash__(self) -> int: ...
```

Объект неизменяемый (присваивание атрибутов запрещено через `__setattr__` с проверкой инициализации).

### Модели

| Модель | DTO спецификации | Поля |
|---|---|---|
| `Pagination` | `Pagination` | `page_num`, `page_size`, `total_count` |
| `ProjectList` | `ProjectListDto` | `projects: list[Project]`, `paging: Pagination` |
| `TagLabel` | `TagLabelDto` | `id: int`, `tag_name: str` |
| `GitRepositoryConnectionRead` | `GitRepositoryConnectionReadDto` + облако | `url`, `login`, `auth_type`, `just_ai_key` (`Secret`, необязательное) |
| `GitRepositoryConnection` | `GitRepositoryConnectionDto` | `url`, `login`, `password` (`Secret` или `str`, необязательное), `auth_type`, `just_ai_key` (`Secret` или `str`, необязательное) |
| `ProjectTemplate` | `ProjectTemplateDto` | `name` |
| `GitIntegration` | `GitIntegrationDto` | `name`, `repository_name`, `workspace_id`, `project_id`, `repository_url`, `repository_is_private` |
| `Cleanup` | `CleanupDto` | `dialogs`, `older_then_days` |
| `TelephonyParams` | `TelephonyParamsDto` | `calls_bot_channels_type`, `voice_unique_name` |
| `SoftValidationSettings` | `SoftValidationSettingsData` | `phrase_validation_enabled`, `answer_validation_enabled`, `phrase_validation_threshold`, `answer_validation_threshold` |
| `StsSettings` | `StsSettings` | `exact_match`, `pattern_match` |
| `CnnSettings` | `CnnSettings` | `lang`, `kernel_sizes` |
| `ClassicMLSettings` | `ClassicMLSettings` | `c` (alias `C`), `lang` |
| `LogregSettings` | `LogregSettings` | `c` (alias `C`) |
| `MlpSettings` | `MlpSettings` | `rest_url`, `mlp_access_key` (`Secret`, необязательное), `no_training`, `training_model`, `derived_model`, `ner_models`, `markup` (вложенные `MlpModelRef`: `account`, `model`, `config`) |
| `NluActionDescription` | `NluActionDescription` | `nlu_type`, `url` |
| `ExternalNluSettings` | `ExternalNluSettings` | `nlu_provider_settings` (`markup`, `ner`, `classification`), `language`, `nlu_action_additional_properties` (`markup`, `ner`, `classification`: `model_id`, `classifier_name`, `properties`) |
| `ExtendedProjectSettings` | `ExtendedProjectSettings` + облако | `classification_algorithm_version`, `patterns_enabled`, `tokenizer_engine`, `sts_settings`, `cnn_settings`, `classic_ml_settings`, `logreg_settings`, `dictionary_autogeneration`, `lucene_analyzer`, `share_intents`, `share_entities`, `disable_hieroglyphics_tokenization`, `allowed_patterns`, `use_shared`, `zfl_patterns_enabled`, `zfl_extractor_time_limit`, `model_id`, `model_id_for_external_usage`, `mlp`, `external_nlu_settings` |
| `ProjectSettings` | `ProjectSettingsDto` | `language`, `spelling_correction`, `classification_algorithm`, `timezone`, `extended_settings`, `shared`, `validation` |
| `ProjectChannelLink` | `ProjectDto.botChannels[]` + облако | `id`, `channel_type`, `botserver_bot_id` |
| `JaicfParams` | `JaicfParamsDto` | `is_jaicf_project`, `web_hook_url`, `external_bot_token` (`Secret`, необязательное) |
| `Project` | `ProjectDto` + облако | `id: int`, `name: str`, `description: str или None`, `short_name: str`, `bot_channels_type: str`, `last_modification_time: datetime`, `tag_labels: list[TagLabel]`, `language: str или None`, `repository: GitRepositoryConnectionRead или None`, `default_branch: str`, `content_directory: str`, `operator_channel_id: str или None`, `report_parameters: str или None`, `project_category: str или None`, `cleanup: Cleanup или None`, `environment: str или None`, `template_name: str или None`, `warnings: list[str] или None`, `telephony_params: TelephonyParams или None`, `project_settings_data: ProjectSettings или None`, `bot_channels: list[ProjectChannelLink]`, `jaicf: JaicfParams или None`, `product: str`, `resterisk_accept_incoming: bool или None`, `session_count: int или None` |
| `ProjectCreate` | `ProjectCreateDto` | `name` (обязателен), `default_branch`, `content_directory`, `template: ProjectTemplate или None`, `git_repository: GitRepositoryConnection или None`, `git_integration: GitIntegration или None`, `project_settings: ProjectSettings или None` (alias `projectSettingsData`), `cleanup`, `bot_channels_type`, `telephony_params`, `jaicf` |
| `ProjectUpdate` | `ProjectUpdateDto` | `name` (обязателен), `description`, `project_settings: ProjectSettings или None` (alias `projectSettingsData`) |
| `BotChannelCustomData` | `BotChannelCustomData` | `extra="allow"`; типизировано `chat_api: ChatApiCustomData или None` (`block_form`, `callback_url`); остальные ключи провайдеров сохраняются как есть и могут содержать секреты — модель не логируется |
| `RepositoryReference` | `BotChannelRepositoryReferenceParamsDto` | `type: str` (по умолчанию `BRANCH`; набор значений зависит от сборки), `value: str` |
| `ChatWidgetParams` | `BotChannelChatWidgetParamsDto` | `theme`, `position`, `percentage`, `widget_options: ChatWidgetOptions` |
| `ChatWidgetOptions` | `ChatWidgetOptionsDto` + облако | все поля спецификации и подтверждённые облаком (`position_offset`, `palette`, `font`, `sizes`, `sound_notification`, `embedment_container`, `show_close_button`, `show_spinner`, `hide_powered_by_just_ai`, `copy_source`, `captions`, `bubble`, `is_auto_deploy`); вложенные объекты — отдельные модели по одноимённым DTO (`Avatar`, `FileUpload`, `Involvement`, `SessionByUserMessage`, `Headline`, `Names`, `Palette`, `Sizes`, `SoundNotification`, `EmbedmentContainer`, `Captions`, `Bubble`, `PositionOffset`, `ShowToggle`) |
| `AudioToken` | `AudioTokenDto` | `token: Secret` |
| `TelephonyConfig` | `TelephonyConfigDto` | `asr`, `tts`, `project_settings`, `noise_config`, `asr_tts_diagnostic_mode_config`, `internal_trunk_config`, `audio_token`; вложенные ASR/TTS/нойз/транк-модели перечислены по одноимённым DTO спецификации (`AsrConfig`, `SpeechProvider` и его 12 вариантов, `TtsConfig` и 8 вариантов, `GoogleAsrConfig`, `YandexAsrConfig`, `NoiseConfig`, `AsrTtsDiagnosticModeConfig`, `InternalTrunkConfig`) |
| `BotChannelTelephonyParams` | `BotChannelTelephonyParamsDto` | `sip_trunk_id`, `recording_enabled`, `accept_incoming`, `config: TelephonyConfig` |
| `ChannelList` | `BotChannelListDto` | `items: list[Channel]` |
| `Channel` | `BotChannelDto` + облако | `id: int`, `bot_id: str`, `channel_name: str`, `channel_type: str`, `access_token` (`Secret`, необязательное), `operator_channel_id: str или None`, `is_removed: bool`, `is_auto_created: bool`, `is_blocked: bool`, `is_auto_deploy: bool`, `creation_time: datetime`, `modification_time: datetime`, `created_by: int`, `repository_reference: RepositoryReference или None`, `telephony_params: BotChannelTelephonyParams или None`, `chat_widget_script_url: str или None`, `chat_widget_params: ChatWidgetParams или None`, `webhook_url: str или None`, `verify_token` (`Secret`, необязательное), `application_token` (`Secret`, необязательное), `custom_data: BotChannelCustomData или None`, `jaicf_channel_id: str или None`, `is_check_status: bool или None`, `mass_messaging_restricted: bool или None` |
| `ChannelCreate` | `BotChannelCreateDto` | `channel_type` (обязателен, `str`), `access_token` (`Secret` или `str`, необязательное), `channel_name: str или None`, `repository_reference`, `is_auto_deploy: bool или None`, `operator_channel_id`, `chat_widget_params`, `telephony_params`, `custom_data: BotChannelCustomData или None`, `jaicf_channel_id` |
| `ChannelUpdate` | `BotChannelUpdateDto` | `channel_name`, `access_token` (`Secret` или `str`, необязательное), `repository_reference`, `is_auto_deploy`, `operator_channel_id`, `chat_widget_params`, `telephony_params`, `custom_data: BotChannelCustomData или None`, `is_block` |

Перечисления из ответов и запросов платформы типизируются как `str`: набор значений зависит от сборки, и строгий `StrEnum` превратил бы новое значение в `ModelDecodeError` при чтении. Вместо этого в `models/enums.py` объявляются константы-кортежи известных значений: `KNOWN_CHANNEL_TYPES`, `REPOSITORY_AUTH_TYPES`, `BOT_CHANNELS_TYPES`, `CALLS_BOT_CHANNEL_TYPES`, `CLASSIFICATION_ALGORITHMS`, `PROJECT_CATEGORIES`, `ENVIRONMENTS`, `LOCALES`, `PROJECT_WARNINGS`. Строгий `StrEnum` только у клиентского `ProjectSortField` (`short_name`, `name`, `last_modification_time`).

### Сервисы

```python
class ProjectService:
    def __init__(self, transport: HttpTransport) -> None: ...
    async def list(
        self,
        *,
        page: int = 0,
        size: int = 20,
        sort_by: ProjectSortField | None = None,
        descending: bool = False,
    ) -> ProjectList: ...
    async def get(self, project_id: int) -> Project: ...
    async def get_by_short_name(self, short_name: str) -> Project: ...
    async def create(self, payload: ProjectCreate) -> Project: ...
    async def update(self, project_id: int, payload: ProjectUpdate) -> Project: ...
    async def delete(self, project_id: int) -> Project: ...
    async def clone(self, project_id: int, name: str) -> Project: ...

class ChannelService:
    def __init__(self, transport: HttpTransport) -> None: ...
    async def list(self, project_id: int) -> list[Channel]: ...
    async def get(self, channel_id: int) -> Channel: ...
    async def get_by_bot_id(self, bot_id: str) -> Channel: ...
    async def create(self, project_id: int, payload: ChannelCreate) -> Channel: ...
    async def update(self, channel_id: int, payload: ChannelUpdate) -> Channel: ...
    async def delete(self, channel_id: int) -> Channel: ...
```

`ChannelService.list` разбирает конверт `{"items": [...]}` в модель `ChannelList` и возвращает `list(channel_list.items)`; при неверной форме ответа `ModelDecodeError` получает имя модели `ChannelList` и путь `items`.

`ChannelService.update(channel_id, payload)`:

1. `GET /api/v1/bot-channels/{channel_id}` → типизированный `Channel`.
2. Тело `PUT` — `model_dump(by_alias=True, exclude_unset=True)` от `payload`, из которого до наложения исключены `channelName` и `accessToken` (их `None` значит «не менять»), поверх которого выставлены обязательные поля: `accessToken` = раскрытое значение `payload.access_token`, если не `None`, иначе `channel.access_token.reveal()`; `channelName` = `payload.channel_name`, если не `None`, иначе `channel.channel_name`. Остальные явно переданные поля (включая `None` → `null`) уходят как есть.
3. Остальные read-only и недокументированные поля в тело не отправляются: `PUT` частичный, платформа их сохраняет (проверено).
4. Ответ `PUT` разбирается в `Channel`.

`ProjectService.update(project_id, payload)` отправляет только поля `ProjectUpdate`: `PUT` проекта тоже частичный (проверено).

Сегменты пути `short_name` и `bot_id` проверяются (непустые, не `.` и не `..`, без `/` и `\` — иначе `ConfigurationError`) и кодируются `urllib.parse.quote(value, safe="")`; покрыто unit-тестом с пробелом и косой чертой.

### Фасад

```python
class PublicClient:
    def __init__(self, *, config: JaicpConfig, auth: BearerAuth) -> None: ...
    @classmethod
    def from_transport(cls, transport: HttpTransport) -> PublicClient: ...
    projects: ProjectService
    channels: ChannelService
    async def aclose(self) -> None: ...   # закрывает транспорт, только если создал его сам
    async def __aenter__(self) -> PublicClient: ...
    async def __aexit__(self, *exc: object) -> None: ...
```

`PublicClient.__init__` принимает только `BearerAuth`: `WebSessionAuth` на публичном контуре даёт 401, и фасад не должен допускать такую ошибку молча. `from_transport` принимает готовый транспорт (например, с `httpx.MockTransport` или внешним `httpx.AsyncClient`) и не закрывает его.

## Ошибки и граничные случаи

- Ошибки платформы пробрасываются как есть: 400 → `ApiError`, 404 → `NotFoundError`, 401/403 → `AuthenticationError`, 5xx → `ServerError`.
- `ApiError.body` хранит сырое тело ответа (до 4096 символов) и в `str(exc)` не входит. Тело ошибки платформа может вернуть с эхом переданных значений, включая `accessToken`, поэтому `body` документируется как не предназначенный для логирования; клиент сам его не логирует.
- Новый `ModelDecodeError(JaicpError)`: атрибуты `model: str`, `field_path: str | None`; сообщение содержит имя модели, путь до поля и тип ошибки pydantic, но не значение и не исходный фрагмент ответа. Возбуждается, когда 2xx JSON не соответствует модели (не тот тип, отсутствует обязательное поле, `None` вместо объекта). `pydantic.ValidationError` перехватывается и наружу не выходит, чтобы значение поля-секрета не утекло в текст ошибки.
- `Secret` не раскрывается в `repr`, `str`, f-string и `repr` моделей; сериализатор `Secret` всегда раскрывает значение в `model_dump()`/`model_dump_json()`, поэтому дампы моделей не логируются (документируется).
- До запроса проверяются аргументы: `page < 0`, `size < 1`, пустой `short_name`/`bot_id`/`name` в `clone`, неположительные id → `ConfigurationError`.
- Чтение удалённого канала по id даёт 500 платформы; клиент не подменяет это на `NotFoundError`.
- `botChannels` проекта не используется как источник истины по каналам: там остаются удалённые каналы.
- Таймауты и ретраи — из `JaicpConfig` через транспорт.

## Тестирование

Unit (без сети, через `HttpTransport` с `httpx.MockTransport`; в тестах синтетические id и санитизированные литералы, похожие на реальные ответы, но без настоящих значений; фикстуры — `tests/unit/fixtures/` в виде JSON без секретов):

- разбор ответов проекта, списка проектов (пагинация) и канала, включая недокументированные поля и вложенные DTO;
- параметры `page`/`size` и отсутствие `sortingField`; клиентская сортировка страницы по каждому полю и направлению;
- сборка пути и query для каждого метода сервисов; `clone` передаёт `name`;
- сборка `PUT` канала: обязательные `accessToken` и `channelName` из текущего канала, перекрытие из payload, отсутствие read-only полей; `PUT` проекта отправляет только `ProjectUpdate`;
- Маскирующая обёртка: `repr`, `str`, f-string, `repr(model)`, `bool`, сравнение только с другим экземпляром; `model_dump()` документированно раскрывает значение (тест фиксирует это поведение); значение в поле неверного типа не появляется в `ModelDecodeError`;
- `ModelDecodeError` для ответа неверной формы (нет `projects`, строка вместо объекта, неверный тип поля);
- маппинг 400/404/500 на типы ошибок; `ApiError.body` не входит в `str(exc)`;
- проверки аргументов до запроса;
- `PublicClient`: `from_transport` не закрывает внешний транспорт, `aclose` закрывает созданный.
- Логирование: при вызове сервисов и фасада с `caplog` на уровне DEBUG значение `Secret` не появляется в логах, тела запросов и дампы моделей не логируются.
- Ключи JSON запросных и ответных моделей (`model_json_schema(by_alias=True)`) совпадают с эталонным списком из спецификации (включая `projectSettingsData`, `classicMLSettings`, `kernel_sizes`, `C`, `hidePoweredByJustAI`).

E2E (облачный инстанс, маркер `e2e`, отдельный тестовый проект с префиксом `e2e-`):

- создать проект с `project_settings` (проверка применения `projectSettingsData` в `POST`), прочитать по id и по short name, изменить описание, клонировать, убедиться, что проект в списке (обход страниц до конца с ограничением по числу страниц), удалить оба проекта; полный разбор каждого ответа в модель подтверждает типы полей;
- создать канал `CHAT_API` без `accessToken` (платформа генерирует токен), прочитать по id и по `botId`, переименовать через `update`, сменить `repository_reference` на ветку `main` и `is_auto_deploy`, убедиться, что недокументированные поля не потеряны, удалить канал;
- удаление в `finally`, чтобы не оставлять объекты в аккаунте.

## Риски

- **Полная типизация** ломается при появлении новых обязательных полей в следующих сборках: снимается `extra="allow"` для необязательных, но обязательные поля по спецификации остаются обязательными; при поломке разбора выбрасывается `ModelDecodeError` с путём до поля.
- **`PUT` канала «прочитать-слить-записать»** может перетереть параллельное изменение, сделанное человеком в интерфейсе. Для автоматизации нужна отдельная учётная запись; ограничение документируется.
- **Тело ошибки платформы** может содержать секрет: `ApiError.body` не логируется, тесты проверяют, что значение не попадает в `str(exc)`.
- **`custom_data` канала** может содержать провайдерские секреты в неописанных ключах (`extra="allow"`): они не обёрнуты в `Secret` и попадают в `repr`/`str` `BotChannelCustomData` и `Channel`. Клиент сам ответы и `custom_data` не логирует; тест это проверяет, пользователю не рекомендуется печатать модели канала целиком.
- **E2E создаёт реальные объекты** в облачном аккаунте: имена с префиксом `e2e-`, очистка в `finally`; при падении сети допускается ручная уборка по префиксу.

## Критерии успеха

- Unit-тесты покрывают все модели, сервисы, `Secret`, `ModelDecodeError` и маппинг ошибок; e2e-сценарий проходит на облачном инстансе и убирает за собой объекты.
- `ruff format`, `ruff check`, `mypy`, `pytest -m "not e2e"` зелёные.
- Публичный API экспортирован и задокументирован в docstring и `README.md`; `CHANGELOG.md` обновлён; база знаний дополнена фактами с датой и статусом проверки.
- R0 не переписывается: транспорт, авторизация и конфигурация не изменяются, `errors.py` только дополняется.
