# Пользовательский manual — план 2: справочник методов и моделей

- Статус: done
- Ревизия: 3 (по ревью плана: `_sections` пропускает fenced-блоки,
  проверка ссылок запускается уже в Task 1–2, точное число экспортов в DoD)
- Дата: 2026-12-21
- Ревьювер: ревьювер планов (субагент)
- Ревью кода: approved (2026-12-21, независимый субагент)
- Вердикт: approved (2026-12-21, ревизия 3)
- Дизайн: `docs/plans/2026-12-21-user-manual-design.md` (approved, ревизия 4)
- План 1: `docs/plans/2026-12-21-user-manual-plan.md`
- Ветка: `docs/user-manual` (правки на месте, в корне репозитория)
- Базовая ветка: `main`
- Команда проверки: `uv run pytest -m "not e2e" -q`

## Цель

Написать полный ручной справочник в `docs/manual/reference/` для всех
экспортов `jaicp_api_client`, `models`, `nlp`, `web` и закрыть его тестом
полноты по интроспекции. Вне рамок: изменение кода API, генерация
справочника, примеры (они в главах плана 1).

## Архитектура

- `docs/manual/reference/<тема>.md` — разделы `### <Имя>` с методами,
  таблицами полей моделей, значениями перечислений/констант и сигнатурами
  функций; каждый файл ≤ 150 строк.
- `docs/manual/reference/README.md` — индекс справочника.
- `tests/unit/test_manual_reference.py` — парсер разделов и проверки по
  интроспекции; тест-функции добавляются вместе с группой страниц.
- В задачах 3–18 после добавления теста сначала выполнить red-прогон
  `uv run pytest tests/unit/test_manual_reference.py -q` → FAIL (нет раздела
  или нет файла), затем писать страницы и получать PASS.

## Задачи

### Task 1: Тест справочника, индекс, config-http.md

**Файлы:**
- создать `tests/unit/test_manual_reference.py`
- создать `docs/manual/reference/README.md`
- создать `docs/manual/reference/config-http.md`

**Тест сначала** (`tests/unit/test_manual_reference.py`):
```python
from __future__ import annotations

import dataclasses
import inspect
import re
from pathlib import Path

import jaicp_api_client as root
import jaicp_api_client.models as models
import jaicp_api_client.nlp as nlp
import jaicp_api_client.web as web

REFERENCE_DIR = Path(__file__).resolve().parents[2] / "docs" / "manual" / "reference"
EXPORTED_MODULES = (root, models, nlp, web)


def _sections() -> dict[str, str]:
    # раздел от строки "### Name" до следующего "### " или EOF;
    # строки внутри fenced-блоков (```...```) пропускаются;
    # дубликат заголовка → AssertionError
    ...


def _symbol(name: str) -> object:
    for module in EXPORTED_MODULES:
        if hasattr(module, name):
            return getattr(module, name)
    raise AssertionError(f"нет экспорта {name}")


def check_symbol(name: str) -> None:
    # 1) заголовок ### name ровно один раз;
    # 2) класс: собственные публичные члены (cls.__dict__, без _):
    #    функции/classmethod/staticmethod — строки "- `method(" /
    #    "- `async method("; property — строка "- `name` — описание";
    #    Pydantic-модель — строки "| `field` | `type` | да/нет | ... |"
    #    для всех model_fields, непустой type, "да" == field.is_required();
    #    dataclass — поля/обязательность;
    # 3) Enum: строки "| `NAME` | `value` |" для всех __members__;
    # 4) tuple/list константа: все значения в обратных кавычках в разделе;
    # 5) TypeAliasType: все имена типов из __value__ в разделе;
    # 6) функция: все параметры inspect.signature в разделе.
    ...


def test_config_http() -> None:
    for name in (
        "JaicpConfig", "HttpTransport", "Auth", "BearerAuth",
        "WebSessionAuth", "Secret", "mask_url", "__version__",
    ):
        check_symbol(name)
```

Реализовать `_sections`, `_symbol`, `check_symbol` полностью (включая
раскрытие `Annotated[Union, Field(...)]` для `AnalyticsFilter` и сравнение
обязательности Pydantic/dataclass).

Run: `uv run pytest tests/unit/test_manual_reference.py -q` → expect FAIL:
`AssertionError: нет раздела config-http.md ...` (файла ещё нет).

**Реализация:**
- `docs/manual/README.md`: добавить раздел «Справочник» со ссылкой
  [`reference/README.md`](reference/README.md).
- `docs/manual/reference/README.md`: таблица файлов справочника (строки для
  ещё не созданных файлов добавить в Task 2–18 — при создании файла
  добавлять строку, чтобы ссылки не бились). В Task 1 — заголовок, описание
  формата (примеры формата только инлайн-кодом или в fenced-блоках, которые
  парсер `_sections` игнорирует) и строка `config-http.md`.
- `docs/manual/reference/config-http.md`: `### JaicpConfig` (поля, `from_env`
  и поля с дефолтами), `### HttpTransport` (включая `from_config`),
  `### Auth`, `### BearerAuth`, `### WebSessionAuth` (включая свойство
  `is_authenticated`), `### Secret` (`reveal`), `### mask_url`,
  `### __version__`. Примеры только однострочные; секреты — `<token>`.

Run: `uv run pytest tests/unit/test_manual_reference.py -q` → PASS;
`uv run pytest tests/unit/test_manual_examples.py -q` → PASS (ссылка
`docs/manual/README.md` → `reference/README.md`).

**Коммит:** `docs(manual): add reference harness and config reference`

---

### Task 2: Справочник ошибок, базовых моделей и перечислений

**Файлы:**
- создать `docs/manual/reference/errors.md`
- создать `docs/manual/reference/models-base.md`
- создать `docs/manual/reference/models-enums.md`
- изменить `docs/manual/reference/README.md`
- изменить `tests/unit/test_manual_reference.py` (добавить `test_errors`, `test_models_base_enums`)

**Тест сначала:** добавить тесты со списками:
- `test_errors`: `AccountSwitchError, ApiError, AuthenticationError,
  ChatChannelNotFoundError, ChatError, ChatPlatformError,
  ChatStateNotFoundError, ChatValidationError, ConfigurationError,
  DeployError, DeployPlatformError, DeploySyntaxError,
  DeployTestsFailedError, DeployTimeoutError, JaicpError, ModelDecodeError,
  NlpTrainingError, NotFoundError, RateLimitError, ReportError,
  ReportGenerationError, ReportParseError, ReportPlatformError,
  ReportTimeoutError, ResponseDecodeError, ServerError,
  TestWidgetTimeoutError, TransportError`.
- `test_models_base_enums`: `ApiModel, parse_into, parse_list_into,
  parse_string_list, Pagination, ProjectSortField, AnalyticsFilter` и все 21
  константы: `ANALYTICS_SECTIONS, AUTOMATION_STATUS_OPTIONS,
  BOT_CHANNELS_TYPES, CALLS_BOT_CHANNEL_TYPES, CLASSIFICATION_ALGORITHMS,
  ENVIRONMENTS, INTENT_IMPORT_STRATEGIES, INTERVAL_TYPES,
  KNOWN_CHANNEL_TYPES, LOCALES, NAMED_ENTITY_RECORD_TYPES,
  NAMED_ENTITY_TYPES, PROJECT_CATEGORIES, PROJECT_WARNINGS,
  REPORT_FILE_TYPES, REPORT_FILTER_KEYS, REPORT_TASK_STATUSES,
  REPOSITORY_AUTH_TYPES, TRAINING_STATUSES,
  TRANSFER_TO_OPERATOR_METHODS, TRANSFER_TO_OPERATOR_OPTIONS`.

Run: `uv run pytest tests/unit/test_manual_reference.py -q` → expect FAIL (разделов нет).

**Реализация:** три страницы по формату дизайна: ошибки — наследование,
поля (`status_code`, `body`, `request_id`, `issues`, `test_errors`,
`api_code`, `error_message` и т. п. — по коду `errors.py`), безопасность
логов; `models-base.md` — `ApiModel` (`repr`/`str`), функции разбора и
`Pagination`; `models-enums.md` — таблицы `ProjectSortField`, перечень
объединения `AnalyticsFilter`, все значения констант в обратных кавычках.
Обновить индекс справочника.

Run: `uv run pytest tests/unit/test_manual_reference.py -q` → PASS;
`uv run pytest tests/unit/test_manual_examples.py -q` → PASS (ссылки).

**Коммит:** `docs(manual): add errors, base and enums reference`

---

### Task 3: Справочник PublicClient и основных моделей проекта

**Файлы:**
- создать `docs/manual/reference/public-projects.md`
- создать `docs/manual/reference/models-projects.md`
- изменить `docs/manual/reference/README.md`
- изменить `tests/unit/test_manual_reference.py` (`test_public_projects`, `test_models_projects`)

**Символы:** `PublicClient`, `ProjectService`; `Project`, `ProjectCreate`,
`ProjectUpdate`, `ProjectList`, `ProjectSettings`. Каждый собственный метод
сервиса — строка `- `async method(...) -> Type` — описание` (`create`,
`delete`, `get`, `get_by_short_name`, `list`, `update`, `clone`), поля —
полные таблицы с обязательностью.

**Проверка:** `uv run pytest tests/unit/test_manual_reference.py -q` → PASS;
`uv run pytest tests/unit/test_manual_examples.py -q` → PASS (ссылки);
`wc -l docs/manual/reference/*.md` ≤ 150. `PublicClient` документирует
`from_transport`, `aclose`.

**Коммит:** `docs(manual): add public projects reference`

---

### Task 4: Справочник расширенных моделей проекта

**Файлы:**
- создать `docs/manual/reference/models-projects-git.md`
- создать `docs/manual/reference/models-projects-extended.md`
- изменить `docs/manual/reference/README.md`
- изменить `tests/unit/test_manual_reference.py` (`test_models_projects_extra`)

**Символы `models-projects-git.md`:** `GitIntegration`,
`GitRepositoryConnection`, `GitRepositoryConnectionRead`, `ProjectTemplate`,
`JaicfParams`, `Cleanup`, `TagLabel`, `ProjectChannelLink`, `TelephonyParams`,
`MlpModelRef`, `LogregSettings`, `ClassicMLSettings`, `CnnSettings`,
`StsSettings`.
**Символы `models-projects-extended.md`:** `ExtendedProjectSettings`,
`ExternalNluClassificationProperties`, `ExternalNluSettings`,
`NluActionAdditionalProperties`, `NluActionDescription`,
`NluProviderSettings`, `MlpSettings`, `SoftValidationSettings`.
Пароли/ключи в описаниях — без реальных значений; отметить маскирование в
`repr`.

**Проверка:** `uv run pytest tests/unit/test_manual_reference.py -q` → PASS;
`wc -l` ≤ 150.

**Коммит:** `docs(manual): add extended project models reference`

---

### Task 5: Справочник каналов

**Файлы:**
- создать `docs/manual/reference/public-channels.md`
- создать `docs/manual/reference/models-channels.md`
- изменить `docs/manual/reference/README.md`
- изменить `tests/unit/test_manual_reference.py` (`test_channels_reference`)

**Символы:** `ChannelService` (create, delete, get, get_by_bot_id, list,
update); `Channel`, `ChannelCreate`, `ChannelUpdate`, `ChannelList`,
`RepositoryReference`, `FileUpload`, `BotChannelCustomData`.

**Проверка:** `uv run pytest tests/unit/test_manual_reference.py -q` → PASS;
`wc -l` ≤ 150.

**Коммит:** `docs(manual): add channels reference`

---

### Task 6: Справочник моделей виджета и канала

**Файлы:**
- создать `docs/manual/reference/models-channels-widget.md`
- создать `docs/manual/reference/models-channels-misc.md`
- изменить `docs/manual/reference/README.md`
- изменить `tests/unit/test_manual_reference.py` (`test_models_channels_extra`)

**Символы `models-channels-widget.md`:** `Avatar`, `Bubble`, `Captions`,
`ChatWidgetOptions`, `ChatWidgetParams`, `Headline`, `Involvement`, `Names`,
`Palette`, `PositionOffset`, `SessionByUserMessage`, `ShowToggle`, `Sizes`,
`SoundNotification`.
**Символы `models-channels-misc.md`:** `BotChannelTelephonyParams`,
`ChatApiCustomData`, `EmbedmentContainer`.
Если файл не укладывается в 150 строк — разделить по смыслу
(`models-channels-widget-2.md`), обновив индекс и тест (правило дизайна).

**Проверка:** `uv run pytest tests/unit/test_manual_reference.py -q` → PASS;
`wc -l` ≤ 150.

**Коммит:** `docs(manual): add channel widget models reference`

---

### Task 7: Справочник телефонии и speech

**Файлы:**
- создать `docs/manual/reference/models-telephony.md`
- создать `docs/manual/reference/models-speech.md`
- изменить `docs/manual/reference/README.md`
- изменить `tests/unit/test_manual_reference.py` (`test_telephony_speech_reference`)

**Символы `models-telephony.md`:** `TelephonyConfig`, `InternalTrunkConfig`,
`NoiseConfig`, `SpeechProvider`, `SpeechProviderAimyvoice`,
`SpeechProviderAsm`, `SpeechProviderAudiogram`, `SpeechProviderAzure`,
`SpeechProviderCaila`, `SpeechProviderGoogle`, `SpeechProviderKaldi`,
`SpeechProviderSber`, `SpeechProviderTinkoff`, `SpeechProviderYandex`,
`SpeechProviderZitech`.
**Символы `models-speech.md`:** `AsrConfig`, `TtsConfig`,
`AsrTtsDiagnosticModeConfig`, `AudioToken`, `TelephonyNumberPocketAccountRK`,
`AsmAsrConfig`, `AzureAsrConfig`, `GoogleAsrConfig`, `YandexAsrConfig`,
`ZitechAsrConfig`, `AimyvoiceTTSConfig`, `AudiogramTtsConfig`,
`AzureTTSConfig`, `CailaTTSConfig`, `GoogleTTSConfig`, `SberTTSConfig`,
`YandexTTSConfig`, `ZitechTTSConfig`.

**Проверка:** `uv run pytest tests/unit/test_manual_reference.py -q` → PASS;
`wc -l` ≤ 150.

**Коммит:** `docs(manual): add telephony and speech models reference`

---

### Task 8: Справочник публикации и разбора отчётов

**Файлы:**
- создать `docs/manual/reference/public-deploy.md`
- создать `docs/manual/reference/report-parsing.md`
- изменить `docs/manual/reference/README.md`
- изменить `tests/unit/test_manual_reference.py` (`test_deploy_parsing_reference`)

**Символы `public-deploy.md`:** `DeployService` (`deploy`, `wait_for_deploy`),
`AsyncEventService` (`get_events`), `AsyncEvent`, `DeployHandle`,
`DeployRequest`, `DeploySyntaxIssue`, `DeployTestError`, `DeploymentResult`.
**Символы `report-parsing.md`:** `parse_report`, `ReportTable`.

**Проверка:** `uv run pytest tests/unit/test_manual_reference.py -q` → PASS;
`wc -l` ≤ 150.

**Коммит:** `docs(manual): add deploy and report parsing reference`

---

### Task 9: Справочник ReporterService и моделей фильтров

**Файлы:**
- создать `docs/manual/reference/public-reports.md`
- создать `docs/manual/reference/models-reports-filters.md`
- изменить `docs/manual/reference/README.md`
- изменить `tests/unit/test_manual_reference.py` (`test_reports_service_and_filters`)

**Символы:** `ReporterService` (все 34 собственных метода; строка на метод
умещается в 150 строк вместе с пояснением); `CheckboxFilter`,
`CompositeFilter`, `CustomFieldsInResponseFilter`, `DateTimeRangeFilter`,
`NumericRangeFilter`, `RadioFilter`, `TextFilter`, `TreeFilter`. Если
`ReporterService` не помещается — сократить описания методов, не разбивая
заголовок `### ReporterService`.

**Проверка:** `uv run pytest tests/unit/test_manual_reference.py -q` → PASS;
`wc -l` ≤ 150.

**Коммит:** `docs(manual): add reporter service and filter models reference`

---

### Task 10: Справочник опций фильтров, меток и экспериментов

**Файлы:**
- создать `docs/manual/reference/models-reports-filter-options.md`
- создать `docs/manual/reference/models-reports-labels-experiments.md`
- изменить `docs/manual/reference/README.md`
- изменить `tests/unit/test_manual_reference.py` (`test_report_filter_options_labels`)

**Символы `models-reports-filter-options.md`:** `ComparisonOption`,
`CompositeOption`, `FilterInfo`, `FilterOption`, `FilterSettings`,
`IntervalFilterOptions`.
**Символы `models-reports-labels-experiments.md`:** `AutomationReport`,
`ExperimentJoinedSessions`, `MessageLabel`, `MessageLabelCreate`,
`MessageLabelGroup`, `MessageLabelUpdate`, `ScenarioExperiment`,
`ScenarioExperimentBranch`, `ScenarioExperimentCreate`, `SessionLabel`,
`SessionLabelCreate`.

**Проверка:** `uv run pytest tests/unit/test_manual_reference.py -q` → PASS;
`wc -l` ≤ 150.

**Коммит:** `docs(manual): add report options, labels and experiments reference`

---

### Task 11: Справочник данных и задач отчётов

**Файлы:**
- создать `docs/manual/reference/models-reports-data.md`
- создать `docs/manual/reference/models-reports-tasks.md`
- изменить `docs/manual/reference/README.md`
- изменить `tests/unit/test_manual_reference.py` (`test_report_data_and_tasks`)

**Символы `models-reports-data.md`:** `ClientExtendedInfo`, `ClientInfo`,
`ClientsPage`, `ExtendedMessage`, `MessagesPage`, `ProjectUniqueClients`,
`SessionInfo`, `SessionsPage`.
**Символы `models-reports-tasks.md`:** `DailyReportRequest`, `ReportHandle`,
`ReportRequest`, `ReportSettings`, `ReportTask`, `ReportTaskList`,
`StatsSeries`, `TimestampToValue`.
Безопасный `repr` сообщений/клиентов описать явно.

**Проверка:** `uv run pytest tests/unit/test_manual_reference.py -q` → PASS;
`wc -l` ≤ 150.

**Коммит:** `docs(manual): add report data and task models reference`

---

### Task 12: Справочник веб-клиента и настроек

**Файлы:**
- создать `docs/manual/reference/web.md`
- создать `docs/manual/reference/web-settings.md`
- изменить `docs/manual/reference/README.md`
- изменить `tests/unit/test_manual_reference.py` (`test_web_client_and_settings`)

**Символы `web.md`:** `WebClient` (`from_transport`, `account_id`, `aclose`), `AccountResolver`,
`AccountService`, `Account`, `AccountRef`, `AuthorizedSession`, `UserData`.
**Символы `web-settings.md`:** `EnvVarsService`, `SecretsService`,
`ProjectBackupService`, `EnvVar`, `SecretMetadata`.

**Проверка:** `uv run pytest tests/unit/test_manual_reference.py -q` → PASS;
`wc -l` ≤ 150.

**Коммит:** `docs(manual): add web client and settings reference`

---

### Task 13: Справочник контента, файлов отчётов, логов и виджета

**Файлы:**
- создать `docs/manual/reference/web-content.md`
- создать `docs/manual/reference/web-reports.md`
- создать `docs/manual/reference/web-logs-widget.md`
- изменить `docs/manual/reference/README.md`
- изменить `tests/unit/test_manual_reference.py` (`test_web_content_reports_logs_widget`)

**Символы `web-content.md`:** `ProjectContentService`, `NlpTokenService`,
`ContentFile`, `ContentFileInfo`, `ContentTree`.
**Символы `web-reports.md`:** `ReportFilesService`, `ReportFile`.
**Символы `web-logs-widget.md`:** `ServerLogsService`, `ServerLogIterator`,
`ServerLogStream`, `ServerLogEntry`, `TestWidgetService`, `TestWidgetChat`,
`TestWidget`, `TestWidgetMessage`.
Если `web-logs-widget.md` > 150 строк — разделить на `web-logs.md` и
`web-test-widget.md`, обновив индекс и тест.

**Проверка:** `uv run pytest tests/unit/test_manual_reference.py -q` → PASS;
`wc -l` ≤ 150.

**Коммит:** `docs(manual): add web content, reports, logs and widget reference`

---

### Task 14: Справочник NLP: клиент и проект

**Файлы:**
- создать `docs/manual/reference/nlp.md`
- изменить `docs/manual/reference/README.md`
- изменить `tests/unit/test_manual_reference.py` (`test_nlp_client_reference`)

**Символы:** `NlpDirectClient` (`from_transport`, `aclose`),
`NlpProjectService`, `NluProjectData`, `NluProjectInfo`.

**Проверка:** `uv run pytest tests/unit/test_manual_reference.py -q` → PASS;
`wc -l` ≤ 150.

**Коммит:** `docs(manual): add nlp client reference`

---

### Task 15: Справочник NLP: интенты

**Файлы:**
- создать `docs/manual/reference/nlp-intents.md`
- создать `docs/manual/reference/nlp-models-intents.md`
- изменить `docs/manual/reference/README.md`
- изменить `tests/unit/test_manual_reference.py` (`test_nlp_intents_reference`)

**Символы `nlp-intents.md`:** `IntentsService` (10 методов).
**Символы `nlp-models-intents.md`:** `Intent`, `IntentCreate`, `IntentUpdate`,
`IntentSummary`, `IntentResult`, `IntentSearchCriteria`, `IntentSlot`,
`IntentClassificationRules`, `IntentRecursiveUpdateResult`.

**Проверка:** `uv run pytest tests/unit/test_manual_reference.py -q` → PASS;
`wc -l` ≤ 150.

**Коммит:** `docs(manual): add nlp intents reference`

---

### Task 16: Справочник NLP: сущности и словарь

**Файлы:**
- создать `docs/manual/reference/nlp-entities.md`
- создать `docs/manual/reference/nlp-models-entities.md`
- изменить `docs/manual/reference/README.md`
- изменить `tests/unit/test_manual_reference.py` (`test_nlp_entities_reference`)

**Символы `nlp-entities.md`:** `EntitiesService` (20 методов),
`SpellerService` (`get`, `upload`).
**Символы `nlp-models-entities.md`:** `NamedEntity`, `NamedEntityCreate`,
`NamedEntityUpdate`, `NamedEntityWithRecords`, `EntityRecord`,
`EntityRecordInput`, `EntityRecordsPage`, `NluSystemEntity`, `SpellerEntry`.

**Проверка:** `uv run pytest tests/unit/test_manual_reference.py -q` → PASS;
`wc -l` ≤ 150.

**Коммит:** `docs(manual): add nlp entities and speller reference`

---

### Task 17: Справочник NLP: обучение, разбор и анализ

**Файлы:**
- создать `docs/manual/reference/nlp-training-inference.md`
- создать `docs/manual/reference/nlp-models-training-inference.md`
- изменить `docs/manual/reference/README.md`
- изменить `tests/unit/test_manual_reference.py` (`test_nlp_training_inference_reference`)

**Символы `nlp-training-inference.md`:** `TrainingService` (`status`,
`train`, `wait_for_training`), `InferenceService` (9 методов).
**Символы `nlp-models-training-inference.md`:** `AnalyzeRequest`,
`AnalyzeResponse`, `EntityMarkup`, `InferenceMultipleRequest`,
`InferencePhraseRequest`, `InferenceRequest`, `InferenceResponse`,
`InferenceResult`, `InferenceVariant`, `InitialMarkup`, `KnownSlot`,
`PhraseMarkup`, `TrainingStatus`, `WordAnnotations`, `WordMarkup`.
Если моделей не помещается — разделить на `nlp-models-analysis.md` и
`nlp-models-inference.md`, обновив индекс и тест.

**Проверка:** `uv run pytest tests/unit/test_manual_reference.py -q` → PASS;
`wc -l` ≤ 150.

**Коммит:** `docs(manual): add nlp training and inference reference`

---

### Task 18: Справочник Chat API

**Файлы:**
- создать `docs/manual/reference/chat.md`
- создать `docs/manual/reference/models-chat.md`
- изменить `docs/manual/reference/README.md`
- изменить `tests/unit/test_manual_reference.py` (`test_chat_reference`)

**Символы `chat.md`:** `ChatClient` (`from_transport`, `aclose`, `get_events`,
`get_state`, `history`, `save_state`, `send`, `send_async`).
**Символы `models-chat.md`:** `ChatClientInfo`, `ChatEvent`,
`ChatEventsPage`, `ChatHistoryMessage`, `ChatHistoryPage`, `ChatQuestion`,
`ChatRequest`, `ChatResponse`, `ChatResponseData`, `ChatState`,
`parse_chat_state`.
Отметить безопасный `repr`/`str` и отсутствие токена/текста.

**Проверка:** `uv run pytest tests/unit/test_manual_reference.py -q` → PASS;
`wc -l` ≤ 150.

**Коммит:** `docs(manual): add chat api reference`

---

### Task 19: Агрегирующий тест полноты и финальная проверка

**Файлы:**
- изменить `tests/unit/test_manual_reference.py`

Добавить тест, который собирает все `__all__` из `root`, `models`, `nlp`,
`web`, проверяет `check_symbol` для каждого имени и отсутствие лишних
заголовков `###` в `reference/*.md` (кроме перечисленных заголовков
экспортов; подразделы — `####`). Убедиться, что не осталось неохваченных
экспортов.

Run: `uv run pytest tests/unit/test_manual_reference.py -q` → PASS.

Финальная проверка:
- `uv run ruff format --check .` → `... already formatted`
- `uv run ruff check .` → `All checks passed!`
- `uv run mypy` → `Success: no issues found in 51 source files`
- `uv run pytest -m "not e2e" -q` → все тесты прошли
- `SKIP=no-commit-to-branch uv run pre-commit run --all-files` → Passed
- Независимый субагент-ревьюер проверяет весь дифф ветки: соответствие
  дизайну, человекочитаемость (нет шаблонных зачинов, воды, повторов,
  канцелярита, ИИ-штампов), соответствие фактов коду и `docs/knowledge/`,
  отсутствие секретов и локальных путей. Замечания `Important` исправить и
  отправить на повторное ревью тому же ревьюеру.

**Коммит:** `test(manual): verify full reference coverage` (если менялся
только тест и документация — допустимо объединить с правками ревью).

## Definition of Done

- Все экспорты `__all__` корня и подмодулей (284 уникальных имени) описаны
  в `reference/`; тесты примеров и справочника зелёные.
- Ни один файл `docs/manual/` не длиннее 150 строк; ссылки резолвятся.
- README сокращён и ведёт в manual; индексы и соглашения обновлены.
- Ревью стиля и кода одобрено; проверки приложены с выводом.
