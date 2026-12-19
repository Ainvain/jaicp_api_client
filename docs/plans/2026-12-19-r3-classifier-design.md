# R3. Классификатор и NLU: NLP Direct API — дизайн

- Статус: approved
- Дата: 2026-12-19
- Ревьювер: ревьювер планов (субагент)
- Вердикт: approved (2026-12-19), ревизия 2; ревизия 3 — уточнение факта тела записи по спецификации и пробе; ревизия 4 — синхронизация моделей с фактическими ответами и тип `QueryParams`

## Цель

Дать клиенту полный доступ к NLP Direct API JAICP для CI/CD-цикла «создать интент → фразы/паттерны → обучить → проверить разбор» и управления NLU-данными проекта: интенты, сущности и записи словарей, обучение и статус обучения, экспорт/импорт NLU-данных и файлов интентов, словарь исправления опечаток, весь блок разбора (markup, inference GET/POST, inference-multiple, analyze, entities lookup, conform, inflect, detectlanguage). Дополнительно — автоматизация выпуска токена NLP Direct через веб-сессию (`NlpTokenService` в `WebClient`).

## Границы (что не входит)

- Calls API, Prompter API, Imputer API, Pushgate API, Model API, Reporter API, Chat API.
- Работа с FAQ и skills сверх сохранения их как непрозрачных данных при экспорте/импорте (`faq`, `skills`).
- Параметр `logLabelingSessionId` (сценарии разметки логов) в публичных методах R3 не выводится.
- Автоматическое создание/хранение токена вне `NlpTokenService`: `NlpDirectClient` токен не выпускает.
- Доработка Project API: настройки классификатора уже описаны `ProjectSettings` и `ExtendedProjectSettings` в R1 и переиспользуются в модели экспорта.

## Проверенные факты

Получены на облачном инстансе 2026-12-19 (создание временного проекта, веб-сессия, токен через веб-endpoint, запросы к NLP Direct API); фиксируются в `docs/knowledge/nlp-direct-api.md`:

- NLP Direct API: `<host>/cailapub/api/caila/p/{token}/...`; токен — UUID в пути; заголовок `Authorization` не нужен и веб-cookie не используются.
- Ошибки: JSON `{"errors": [{"errorCode": "...", "message": "...", "args": ...}], "error": {...}}`; неверный токен — 404 `caila.projects.access_key_not_found`; неизвестный метод/неверный HTTP-метод — 405 с телом `{"error":405}`; ошибки валидации — 400 с `caila.*` кодами.
- Выпуск токена (веб-сессия, `/cailapub/api/caila/accounts/{accountId}/projects/{shortName}/...`): `GET .../getAccessKey` — идемпотентно возвращает текущий UUID (или выпускает, если токена нет); `POST .../createAccessKey` — ротирует (новый UUID, старый перестаёт работать: проверено `GET /nlu/status` со старым токеном → 404); `POST .../deleteAccessKey` — отзывает (ответ `{}`); после `delete` `getAccessKey` возвращает новый токен. Все три ответа с токеном — голый UUID текстом (36 символов, `application/json`, но не JSON-строка в кавычках).
- Интенты: `POST /intents` (201, тело `IntentData`; `path` обязан начинаться с `/`, иначе 400 `caila.intents.path_must_start_with_slash`), `GET /intents` (список `IntentSummaryData`: `id`, `path`, `enabled`, `itemsCount`, `stagedPhrases`), `GET /intents/{id}` (`IntentData`: `id`, `path`, `description`, `answer`, `customData`, `enabled`, `phrases`, `patterns`, `slots`, а также фактические `shared`, `priority`, `classificationRules`), `POST /intents/{id}/recursive-update` (200 `IntentRecursiveUpdateData`: `updatedIntent`, `affectedRecords`; в теле обязателен `id`, иначе 400 `caila.intents.intent_id_in_path_differs_from_body_id`). `POST /intents/{id}/recursive-update` принимает и сохраняет `priority` и `classificationRules` (проверено: `priority: 5` сохранился после обновления), но при их отсутствии в теле сбрасывает к значениям по умолчанию (`priority: 0`, `classificationRules: {"refs": []}`). `PUT`/`PATCH`/`POST /intents/{id}` и `DELETE /intents/{id}` → 405; удаление только `POST /intents/delete-multiple` (тело — массив id, 204) и `POST /intents/delete-multiple-by-paths` (массив путей, 204).
- `recursive-update` — полная замена: непереданные поля (`description`, `customData`, `patterns`, `slots`, `priority`, `classificationRules`) сбрасываются в `null`/значения по умолчанию (проверено); `shared` read-only и в теле не требуется.
- `GET /intents/get-by-paths?paths=...` — пути передаются query-параметрами (повторяющийся `paths` или один); тело-массив игнорируется.
- `POST /intents/search` — тело `IntentsSearchCriteria` (`path`, `description`, `answer`, `phrases`, `slots`, все необязательные), ответ — `IntentSummaryData[]`.
- `GET /intents/export-file` — `application/octet-stream`, pretty-printed JSON-массив интентов; `POST /intents/import?strategy=...` — multipart с полем `file`, `strategy` из `overwrite|merge|unresolved|cleanwrite|skipwrite`, ответ — `IntentSummaryData[]`.
- Сущности: `GET /entities?withRecordsCount=bool`, `POST /entities` (201), `GET/PUT /entities/{entityId}` (`PUT` требует `id` в теле, равный пути; принимает и сохраняет writable-поля `NamedEntityData`), `POST /entities/delete-multiple`, `POST /entities/delete-multiple-by-name`, `GET /entities/get-by-names?names=...`, `GET /entities/all-names`. Ответ сущности содержит фактические `shared`, `hidden` и `itemsCount` (в списке — число записей, в карточке — `null`). В `PUT /entities/{entityId}` запрошенные `priority: 7`, `noSpelling: true` сохранились; read-only поля ответа (`shared`, `hidden`, `itemsCount`) в теле не передавались.
- Записи сущностей: `GET/POST/PUT /entities/{entityId}/records` (`GET` — `{"paging": {...}, "records": [...]}`, `POST` — 201, тело `{"data": {"type", "rule", "value"}, "clientId"?: ...}` по схеме `CreateNamedEntityRecordData`, `PUT` — замена всего списка, тело `{"data": [{"type", "rule", "value"}, ...], "clientId"?: ...}` по схеме `UpdateAllNamedEntityRecordData`), `PUT /entities/{entityId}/records/{recordId}` (тело `{"data": {"type", "rule", "value"}, "clientId"?: ...}` по схеме `UpdateNamedEntityRecordData`), `POST /entities/{entityId}/records/delete-multiple`, `POST /entities/{entityId}/records/upload?type=zb-csv` (multipart `file`). `EntityRecordInput` — доменная модель полей записи; в HTTP она всегда сериализуется внутрь `data`, а не на верхний уровень (проверено спецификацией и пробой). Запись ответа: `{"type": "synonyms|pattern", "rule": [...], "value": ..., "id": ..., "clientId": ...}`.
- Варианты по имени: `GET /entities-by-name/{name}` (`NamedEntityWithRecordsData`), `GET/POST /entities-by-names/{name}/records`, `POST /entities-by-names/{name}/records/delete-multiple`, `PUT /entities-by-names/{name}/records/{recordId}` (по спецификации), а замена всех записей — `PUT /entities-by-name/{name}/records` (singular, проверено 200; plural-вариант `PUT /entities-by-names/{name}/records` даёт 405).
- Обучение: `POST /nlu/train?incremental=bool` → 200 `{}`; `GET /nlu/status` → `trainingStatus` (`NONE`, `TRAINING`, `READY`, `FAILED`), `lastError`, `lastChangeInIntents`, `lastChangeInEntities`, `lastModelTrainStart`, `lastModelTrainTime`, `cachedModelTrainStart`, `cachedModelTrainTime`. Времена — epoch-мс; `lastModelTrainTime` — длительность в мс (например, 119–144), а не дата; на новом проекте `lastModelTrainStart` может быть `0`. Сразу после `POST /nlu/train` `GET /nlu/status` возвращает промежуточный `TRAINING` (проверено с шагом 50–55 мс: `incremental=false` → 55 мс `TRAINING`, 158 мс `READY`; `incremental=true` → 61–294 мс `TRAINING`, 415 мс `READY`); устаревший `READY` в выборке не наблюдался.
- Экспорт/импорт проекта: `POST /export` и `POST /import` (JSON `ProjectExportImportData`). Фактический экспорт содержит `project` (`id` — строка, `name`, `folder`), `settings` (совпадает с `ProjectSettings`: `language`, `spellingCorrection`, `classificationAlgorithm`, `timezone`, `extendedSettings`, `shared`, `validation`), `intents`, `entities` (в экспорте `intent.id` и `entity.id` равны `null`), `enabledSystemEntities`, `spellerDictionary` (`[{"word": "...", "frequency": int}]`), `systemEntities` (`[{"name", "version", "enabled"}]`), `faq`, `skills` (вне спецификации). Round-trip `export → import` возвращает 200 и данные.
- Словарь опечаток: `GET /speller` → `text/plain` TSV `word\tfrequency` (пустой ответ для пустого словаря); `POST /speller` — multipart с полем `file`, возвращает обновлённый TSV текстом; `PUT /speller` → 405; `Content-Type: text/tab-separated-values` вне multipart → 415.
- Разбор:
  - `GET /nlu/markup?query=` → `{"source", "correctedText", "words": [...]}`;
  - `GET /nlu/inference?query=&...` → `{"intent": {...}|null, "confidence", "weights": {"patterns", "phrases"}, "slots", "debug", "content", "classificationRules"}`; при отсутствии обученной модели/совпадений поля `null`;
  - `POST /nlu/inference` (тело `InferenceRequestData`) → `{"phrase": {...}, "variants": [{"intent", "confidence", "slots", "debug", ...}], "spelledWords"}`; после обучения на фразах интента confidence `1.0`, путь интента в `intent.path`;
  - `POST /nlu/inference-multiple` → массив таких же объектов;
  - `POST /nlu/analyze` → `{"markup", "entitiesLookup", "inference"}`;
  - `GET /nlu/entities?query=&showAll=bool&...` → `PhraseMarkupData`;
  - `GET /nlu/conform?text=&number=` и `GET /nlu/inflect?text=&tags=...` → `text/plain`;
  - `POST /nlu/detectlanguage` (`{"documents": [...]}`) → массив кодов языков.
- Заголовки `Z-timezone`, `Z-refTime` и query `clientId` предусмотрены спецификацией; на облаке в разведке не проверялись. Место `clientId`: query — `GET /nlu/inference`, `GET /nlu/entities`, `GET .../records` (список записей по id и по имени), `POST .../records/delete-multiple` (по id и по имени); тело — `POST /nlu/inference` (`clientId` в `InferenceRequestData`), `POST /nlu/analyze` (внутри `data.clientId`), `POST .../records` и `PUT .../records/{recordId}` (создание/обновление одной записи, `clientId` в `CreateNamedEntityRecordData`/`UpdateNamedEntityRecordData`), `PUT .../records` (замена всех записей, `clientId` в `UpdateAllNamedEntityRecordData`); в `POST /nlu/inference-multiple` поля `clientId` в спецификации нет. `POST /nlu/inference`, `/nlu/inference-multiple`, `/nlu/analyze` принимают только заголовочные `Z-timezone`/`Z-refTime`, query-параметра `clientId` у них нет. `upload_records_csv` и `PUT /entities-by-names/{name}/records/{recordId}` проверены только по спецификации.

## Варианты и выбор

1. **Объём.** Вариант «полный документированный API + inference» выбран пользователем; альтернативы (только CI/CD-цикл; без inference) отклонены.
2. **Выпуск токена.** Выбран `NlpTokenService` в `WebClient` (веб-сессия), при этом `NlpDirectClient` принимает только готовый токен и не смешивает контуры. Альтернативы (только ручной токен + helper в E2E; автосоздание NLP-клиента по веб-сессии) отклонены.
3. **Базовый URL NLP.** `config.base_url`; для нестандартной маршрутизации — `from_transport` со своим базовым URL. Отдельное поле в `JaicpConfig` не добавляется.
4. **Обучение.** Явные `train()` + `status()` + `wait_for_training(timeout, poll_interval)`; ожидание не встроено в `train`.
5. **Маскирование токена.** Токен в пути не может быть скрыт существующим `mask_url` (он не маскирует путь), поэтому транспорт получает аддитивный параметр чувствительных значений, а все исключения и логи используют расширенное маскирование.

## Влияние на публичный API

- Новый пакет `jaicp_api_client.nlp` и экспорты верхнего уровня: `NlpDirectClient`, `IntentsService`, `EntitiesService`, `TrainingService`, `InferenceService`, `SpellerService`, `NlpProjectService`, `NlpTrainingError`, NLP-модели, константы `TRAINING_STATUSES`, `NAMED_ENTITY_TYPES`, `NAMED_ENTITY_RECORD_TYPES`, `INTENT_IMPORT_STRATEGIES`; `NlpTokenService` — из `jaicp_api_client` и `jaicp_api_client.web`.
- `HttpTransport`: необязательный параметр `sensitive_url_values: Sequence[str] = ()` и метод `add_sensitive_url_values(values: Sequence[str]) -> None` (идемпотентно, пустые значения игнорируются); `params` расширяется повторяющимися значениями (`Mapping[str, str | int | bool | Sequence[str | int | bool]] | list[tuple[str, str | int | bool]] | tuple[tuple[str, str | int | bool], ...]`). Существующие вызовы не меняются.
- `mask_url(url, *, secrets: Sequence[str] = ())`; `ApiError`, `RateLimitError`, `TransportError`, `ResponseDecodeError`, `api_error_from_response` получают необязательный параметр `secrets` (по умолчанию пустой); `api_error_from_response` передаёт `secrets` во все ветки, включая `RateLimitError`. Поведение по умолчанию прежнее.
- `validation.py`: новые функции `validate_intent_path`, `validate_positive_ids`, `validate_string_list`; `validate_positive_id` теперь отклоняет `bool` и нецелые значения (`ConfigurationError`).
- `WebClient` получает сервис `nlp_token`; `JaicpConfig` не меняется; новых зависимостей нет; версия остаётся `0.0.1`, записи — в `[Unreleased]` `CHANGELOG.md`.
- R0–R2 не переписываются: изменения аддитивные, кроме ужесточения проверки типа в `validate_positive_id` (раньше `bool`/нечисловые значения могли пройти).

## Архитектура

```text
src/jaicp_api_client/
    errors.py               # + secrets в mask_url и исключениях
    validation.py           # + validate_intent_path
    http/transport.py       # + sensitive_url_values, повторяющиеся params, проброс secrets
    models/enums.py         # + NLP-константы
    nlp/
        __init__.py         # реэкспорт
        client.py           # NlpDirectClient
        models.py           # NLP-модели
        intents.py          # IntentsService
        entities.py         # EntitiesService
        training.py         # TrainingService (NlpTrainingError — в errors.py)
        inference.py        # InferenceService
        speller.py          # SpellerService
        project.py          # NlpProjectService
    web/
        __init__.py         # + экспорт NlpTokenService
        nlp_token.py        # NlpTokenService
        client.py           # + self.nlp_token
    __init__.py             # публичные экспорты R3
tests/
    unit/test_nlp_*.py, test_web_nlp_token.py, дополнения test_transport.py, test_validation.py,
    test_web_client.py, test_package.py
    e2e/test_r3_e2e.py
docs/
    knowledge/nlp-direct-api.md
    knowledge/README.md     # + строка индекса
```

`NlpDirectClient` строит транспорт с `base_url = config.base_url.rstrip("/") + "/cailapub/api/caila/p/" + quote(token, safe="")`, `auth=None`, `sensitive_url_values=(quote(token, safe=""),)`. Сервисы получают только транспорт и формируют относительные пути (`/intents`, `/nlu/status`, ...). Веб-сервис токена использует транспорт контура `web` и `AccountResolver`.

## Интерфейсы

### Фасад и токен

```python
class NlpDirectClient:
    def __init__(self, *, config: JaicpConfig, token: Secret | str) -> None: ...
    @classmethod
    def from_transport(cls, transport: HttpTransport, *, token: Secret | str) -> NlpDirectClient: ...
    intents: IntentsService
    entities: EntitiesService
    training: TrainingService
    inference: InferenceService
    speller: SpellerService
    project: NlpProjectService
    async def aclose(self) -> None: ...
    async def __aenter__(self) -> NlpDirectClient: ...
    async def __aexit__(self, *exc: object) -> None: ...

class NlpTokenService:  # WebClient.nlp_token
    def __init__(self, transport: HttpTransport, account: AccountResolver) -> None: ...
    async def get(self, project_short_name: str) -> Secret: ...
    async def create(self, project_short_name: str) -> Secret: ...  # ротация
    async def delete(self, project_short_name: str) -> None: ...   # отзыв
```

`NlpDirectClient.__init__` проверяет тип `config` и непустой токен (`ConfigurationError`), хранит токен как `Secret`; `from_transport` не закрывает внешний транспорт, проверяет непустой `token` и регистрирует urlencoded-токен через `transport.add_sensitive_url_values((quote(token, safe=""),))`, поэтому маскирование работает и при нестандартном базовом URL. `NlpTokenService` строит пути `/cailapub/api/caila/accounts/{accountId}/projects/{project}/...` и читает голый UUID из текста ответа (пустой ответ → `ResponseDecodeError`).

### Сервисы

```python
class IntentsService:
    async def list(self) -> list[IntentSummary]: ...
    async def get(self, intent_id: int) -> Intent: ...
    async def get_by_paths(self, paths: Sequence[str]) -> list[Intent]: ...
    async def search(self, criteria: IntentSearchCriteria) -> list[IntentSummary]: ...
    async def create(self, data: IntentCreate) -> Intent: ...
    async def update(self, intent_id: int, data: IntentUpdate) -> IntentRecursiveUpdateResult: ...
    async def delete(self, intent_ids: int | Sequence[int]) -> None: ...
    async def delete_by_paths(self, paths: Sequence[str]) -> None: ...
    async def export_file(self) -> bytes: ...
    async def import_file(self, data: bytes | Sequence[IntentCreate | Intent], *,
                          strategy: str = "overwrite") -> list[IntentSummary]: ...

class EntitiesService:
    async def list(self, *, with_records_count: bool = False) -> list[NamedEntity]: ...
    async def get(self, entity_id: int) -> NamedEntity: ...
    async def get_by_name(self, name: str) -> NamedEntityWithRecords: ...
    async def get_by_names(self, names: Sequence[str]) -> list[NamedEntity]: ...
    async def all_names(self) -> list[str]: ...
    async def create(self, data: NamedEntityCreate) -> NamedEntity: ...
    async def update(self, entity_id: int, data: NamedEntityUpdate) -> NamedEntity: ...
    async def delete(self, entity_ids: int | Sequence[int]) -> None: ...
    async def delete_by_names(self, names: Sequence[str]) -> None: ...
    async def list_records(self, entity_id: int, *, page: int = 0, size: int = 20,
                           search_query: str | None = None,
                           client_id: str | None = None) -> EntityRecordsPage: ...
    async def create_record(self, entity_id: int, record: EntityRecordInput, *,
                            client_id: str | None = None) -> EntityRecord: ...
    async def update_record(self, entity_id: int, record_id: int,
                            record: EntityRecordInput, *,
                            client_id: str | None = None) -> EntityRecord: ...
    async def replace_records(self, entity_id: int,
                              records: Sequence[EntityRecordInput], *,
                              client_id: str | None = None) -> list[EntityRecord]: ...
    async def delete_records(self, entity_id: int,
                             record_ids: int | Sequence[int], *,
                             client_id: str | None = None) -> None: ...
    async def upload_records_csv(self, entity_id: int, content: bytes, *,
                                 filename: str = "records.csv") -> list[EntityRecord]: ...
    async def list_records_by_name(self, name: str, *, page: int = 0, size: int = 20,
                                   search_query: str | None = None,
                                   client_id: str | None = None) -> EntityRecordsPage: ...
    async def create_record_by_name(self, name: str, record: EntityRecordInput, *,
                                    client_id: str | None = None) -> EntityRecord: ...
    async def update_record_by_name(self, name: str, record_id: int,
                                    record: EntityRecordInput, *,
                                    client_id: str | None = None) -> EntityRecord: ...
    async def replace_records_by_name(self, name: str,
                                      records: Sequence[EntityRecordInput], *,
                                      client_id: str | None = None) -> list[EntityRecord]: ...
    async def delete_records_by_name(self, name: str,
                                     record_ids: int | Sequence[int], *,
                                     client_id: str | None = None) -> None: ...

class TrainingService:
    def __init__(self, transport: HttpTransport, *,
                 sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
                 monotonic: Callable[[], float] = time.monotonic) -> None: ...
    async def train(self, *, incremental: bool = True) -> None: ...
    async def status(self) -> TrainingStatus: ...
    async def wait_for_training(self, *, timeout: float = 60.0,
                                poll_interval: float = 1.0) -> TrainingStatus: ...

class InferenceService:
    async def markup(self, text: str) -> InitialMarkup: ...
    async def entities_lookup(self, text: str, *, show_all: bool = False,
                              client_id: str | None = None,
                              timezone: str | None = None,
                              ref_time: int | None = None) -> PhraseMarkup: ...
    async def simple_inference(self, query: str, *, timezone: str | None = None,
                               ref_time: int | None = None,
                               client_id: str | None = None) -> InferenceResult: ...
    async def inference(self, request: InferenceRequest, *,
                        timezone: str | None = None,
                        ref_time: int | None = None) -> InferenceResponse: ...
    async def inference_multiple(self, request: InferenceMultipleRequest, *,
                                 timezone: str | None = None,
                                 ref_time: int | None = None) -> list[InferenceResponse]: ...
    async def analyze(self, request: AnalyzeRequest, *,
                      timezone: str | None = None,
                      ref_time: int | None = None) -> AnalyzeResponse: ...
    async def conform(self, text: str, number: int) -> str: ...
    async def inflect(self, text: str, tags: Sequence[str], *,
                      dictionary: str | None = None) -> str: ...
    async def detect_language(self, documents: Sequence[str]) -> list[str]: ...

class SpellerService:
    async def get(self) -> list[SpellerEntry]: ...
    async def upload(self, entries: Sequence[SpellerEntry] | str) -> list[SpellerEntry]: ...

class NlpProjectService:
    async def export(self) -> NluProjectData: ...
    async def import_data(self, data: NluProjectData) -> NluProjectData: ...
```

- `IntentsService.update` и `EntitiesService.update` — read-merge-write: чтение текущего объекта, наложение `exclude_unset`-полей, отправка полного тела с `id`.
  - `IntentsService.update` отправляет: `id` и merged-значения `path`, `description`, `answer`, `customData`, `enabled`, `phrases`, `patterns`, `slots`, а также прочитанные `priority` и `classificationRules`, если они есть в текущем интенте (иначе платформа сбросит их к дефолтам). Не отправляются `shared` и неизвестные extra-поля ответа.
  - `EntitiesService.update` отправляет: `id` и merged-значения writable-полей `NamedEntityData`: `name`, `type`, `enabled`, `priority`, `noSpelling`, `noMorph`, `phoneticSearch`, `fuzzySearch`, `client`. Не отправляются read-only `shared`, `hidden`, `itemsCount` и неизвестные extra-поля.
- `IntentsService.import_file` принимает готовые байты JSON или последовательность моделей (сериализует в JSON-массив), отправляет multipart-поле `file` и query `strategy`.
- `EntitiesService.upload_records_csv` отправляет multipart-поле `file` и query `type=zb-csv`.
- Записи сущностей (`create_record`, `update_record`, `create_record_by_name`, `update_record_by_name`) отправляют `{"data": <EntityRecordInput>}`; `replace_records`/`replace_records_by_name` — `{"data": [...]}`; `clientId` добавляется в тело только при заданном `client_id` (кроме `delete_records*`, где `clientId` — query-параметр).
- `SpellerService.upload` принимает готовый TSV (`str`) или список `SpellerEntry` (сериализует `word\tfrequency` построчно); multipart-поле `file`, filename `speller.tsv`, тип `text/tab-separated-values`; ответ парсится в `list[SpellerEntry]`.
- `TrainingService.wait_for_training` опрашивает `status()` сразу, затем спит `poll_interval`; `READY`/`NONE` — возврат статуса, `FAILED` — `NlpTrainingError(timed_out=False)`, истечение `timeout` — `NlpTrainingError(timed_out=True)`. `clientId` для POST `/nlu/inference` передаётся в теле (`InferenceRequest.client_id`), для POST `/nlu/analyze` — в `AnalyzeRequest.data.client_id`; query-параметра `client_id` у этих методов нет. Query `client_id` есть у `simple_inference` (GET) и `entities_lookup` (GET); у `inference_multiple` клиентского поля нет (нет в спецификации).

### Модели

- `Intent`: `id: int | None` (в экспорте проекта `null`), `path: str`, `description`, `answer`, `custom_data: str | None`, `enabled: bool | None`, `phrases: list[PhraseMarkup] | None`, `patterns: list[str] | None`, `slots: list[IntentSlot] | None`, `priority: int | None`, `shared: bool | None`, `classification_rules: IntentClassificationRules | None` (`IntentClassificationRules`: `refs: list[Any] = []`); неизвестные поля сохраняются через `extra="allow"`.
- `IntentCreate`: `path: str`, остальные поля необязательные; `IntentUpdate`: все поля необязательные; `IntentSummary`: `id`, `path`, `enabled`, `items_count`, `staged_phrases`; `IntentRecursiveUpdateResult`: `updated_intent: Intent`, `affected_records: list[IntentSummary]`; `IntentSearchCriteria`: пять необязательных строк; `IntentSlot`: `name`, `entity`, `required`, `prompts`, `array`.
- `PhraseMarkup`: `text: str | None`, `entities: list[EntityMarkup] | None`, `staged_phrase_idx: int | None`, `phrase_markup: list[WordMarkup] | None`; `EntityMarkup`: `entity`, `slot`, `start_pos`, `end_pos`, `text`, `value: Any`, `default`, `system`, `entity_id`; `WordMarkup`: `annotations: WordAnnotations | None` (`lemma`, `pos`), `start_pos`, `end_pos`, `pattern`, `punctuation`, `source`, `word`; `InitialMarkup`: `source`, `corrected_text`, `words: list[WordMarkup]`.
- `NamedEntity`: `id: int | None`, `name: str`, `type: str`, `enabled`, `priority`, `no_spelling`, `no_morph`, `phonetic_search`, `fuzzy_search`, `client`, `hidden`, `shared`, `items_count`; `NamedEntityCreate` (`name`, `type` + флаги), `NamedEntityUpdate` (все необязательные), `NamedEntityWithRecords` (`entity`, `records`).
- `EntityRecordInput`: `type: str`, `rule: list[str]`, `value: Any`; `EntityRecord`: `id: int | None`, `type`, `rule`, `value: Any`, `client_id: str | None`; `EntityRecordsPage`: `paging: Pagination`, `records: list[EntityRecord]`.
- `TrainingStatus`: `training_status: str | None`, `last_error: str | None`, `last_change_in_intents: datetime | None`, `last_change_in_entities: datetime | None`, `last_model_train_start: datetime | None`, `last_model_train_time: int | None`, `cached_model_train_start: datetime | None`, `cached_model_train_time: int | None`; epoch-мс → UTC `datetime`, `0`/отсутствие → `None`.
- `KnownSlot`: `name: str`, `value: Any = None`, `array: bool = False`; `InferenceRequest`: `phrase: PhraseMarkup`, `known_slots: list[KnownSlot] | None`, `n_best: int = 1`, `show_debug_info: bool = False`, `client_id: str | None`; `InferencePhraseRequest`: `phrase`, `known_slots`; `InferenceMultipleRequest`: `phrases: list[InferencePhraseRequest]`, `n_best: int = 1`, `show_debug_info: bool = False`.
- `IntentResult`: `id`, `path`, `answer`, `custom_data`, `slots`; `InferenceVariant`: `intent: IntentResult | None`, `confidence: float | None`, `weights: dict[str, float] | None`, `slots: list[KnownSlot] | None`, `debug: dict[str, Any] | None`; `InferenceResult`: `intent`, `confidence`, `weights`, `slots`, `debug`, `content: Any`, `classification_rules: dict[str, Any] | None`; `InferenceResponse`: `phrase: PhraseMarkup`, `variants: list[InferenceVariant]`, `spelled_words: Any`; `AnalyzeRequest`: `data: InferenceRequest`, `show_all: bool = False`, `timeout: int | None`; `AnalyzeResponse`: `markup: InitialMarkup`, `entities_lookup: PhraseMarkup`, `inference: InferenceResponse`.
- `SpellerEntry`: `word: str`, `frequency: int`.
- `NluProjectInfo`: `id: str`, `name`, `folder`; `NluSystemEntity`: `name`, `version`, `enabled`; `NluProjectData`: `project`, `settings: ProjectSettings` (переиспользуется модель R1), `intents: list[Intent]`, `entities: list[NamedEntityWithRecords]`, `enabled_system_entities: list[str]`, `speller_dictionary: list[SpellerEntry] | None`, `system_entities: list[NluSystemEntity] | None`, `faq: list[Any] | None`, `skills: list[Any] | None`.
- Константы: `TRAINING_STATUSES = ("NONE", "TRAINING", "READY", "FAILED")`, `NAMED_ENTITY_TYPES = ("dictionary", "annotation")`, `NAMED_ENTITY_RECORD_TYPES = ("pattern", "synonyms")`, `INTENT_IMPORT_STRATEGIES = ("overwrite", "merge", "unresolved", "cleanwrite", "skipwrite")`.

## Ошибки и краевые случаи

- До запроса (`ConfigurationError`): неверный тип `config`/`token`, пустой токен (и в `__init__`, и в `from_transport`); неположительные `intent_id`, `entity_id`, `record_id`; пустые `path_segment`-имена; путь интента не начинается с `/` или пуст; пустые списки для удаления (`intent_ids`, `paths`, `names`, `record_ids`); `page < 0`, `size < 1`; неположительные `timeout`/`poll_interval`; пустые `documents`, `tags`, `text`, `query`; `number < 0`. `replace_records(records=[])` разрешён (очистка словаря).
- Маппинг ошибок платформы прежний: 400/405/415 → `ApiError`, 401/403 → `AuthenticationError`, 404 → `NotFoundError`, 429 → `RateLimitError`, 5xx → `ServerError`; тело (`{"errors": [...]}`) остаётся в `exc.body` и не входит в `str(exc)`.
- Токен NLP: хранится в `Secret`, в `repr`/`str`/сообщениях и собственных логах библиотеки не появляется; `mask_url` с `secrets` заменяет urlencoded-токен на `***` в `TransportError.url`, `ApiError.url` (включая `RateLimitError`), `ResponseDecodeError.url` и debug-логах транспорта. Ограничение: в `httpx 0.29.0` логгер `httpx` пишет полный URL запроса на уровне **INFO** (`HTTP Request: ...`), поэтому в README — требование поднять уровень логгера `httpx` до `WARNING` и выше (либо не включать его INFO/DEBUG) при работе с NLP Direct; собственный транспорт и логгер `jaicp_api_client` маскируют токен.
- `NlpTokenService.get/create`: пустой ответ или не-UUID текст не возвращается как токен — `ResponseDecodeError` без значений; `delete` возвращает `None`. `delete`/`create` отзывают действующий токен.
- `IntentsService.update`/`EntitiesService.update`: между чтением и записью возможна гонка (последний пишущий побеждает); при удалении объекта между запросами — `NotFoundError`. `recursive-update` с изменением пути родителя каскадно меняет дочерние интенты. Непереданные в полном теле поля сбрасываются платформой, поэтому read-merge-write шлёт все writable-поля (см. «Интерфейсы»).
- `NlpTrainingError(JaicpError)`: атрибуты `status: TrainingStatus | None`, `timed_out: bool`, `last_error: str | None`; `lastError` не включается в `str(exc)`.
- TSV словаря: пустой ответ → `[]`; строка без `\t`, пустое слово или нецелевая частота → `ResponseDecodeError` без сырых значений.
- `NluProjectData` сохраняет неизвестные поля (`extra="allow"`); `export → import_data` — round-trip без потерь. `import_data` заменяет NLU-данные проекта — предупреждение в docstring/README.
- `POST /nlu/train` с пустым `{}` → `None`.

## Тестирование

Unit (`tests/unit/`, MockTransport только на границе HTTP):
- `test_transport.py`: `mask_url(secrets=...)` (длинные раньше коротких, пустые игнорируются), повторяющиеся `params`, маскирование токена в логах/`TransportError`/`ResponseDecodeError`/`ApiError`/`RateLimitError` (429), `add_sensitive_url_values`, прежнее поведение без `secrets`.
- `test_validation.py`: `validate_intent_path` (пустой, без `/`, валидный).
- `test_nlp_client.py`: типы/пустой токен в `__init__` и `from_transport`, формирование `base_url`, `sensitive_url_values`, `from_transport`/`aclose`, маскирование токена в ошибке после `from_transport`, привязка сервисов, отсутствие токена в `repr`/логах.
- `test_nlp_models.py`: синтетические JSON в форме фактических ответов, camelCase, `extra="allow"`, epoch-мс → UTC, `0 → None`, `last_model_train_time` как `int`, `NluProjectData.settings` через `ProjectSettings`, round-trip.
- `test_nlp_intents.py`: пути/методы/тела/query, повторяющийся `paths`, read-merge-write (непереданные поля сохраняются; шлются все writable-поля + `priority`/`classificationRules`; `shared`/extra не шлются), `delete` одним id и списком, `search`, `export_file`, `import_file` (байты и модели, multipart + `strategy`), валидация, ошибки 400/404/405.
- `test_nlp_entities.py`: CRUD, read-merge-write с `id` (шлются writable-поля; read-only `shared`/`hidden`/`itemsCount`/extra не шлются), записи по id и по имени (`entities-by-name` vs `entities-by-names`), пагинация/`searchQuery`/`clientId`, `replace_records([])`, `upload_records_csv`, `all_names`, ошибки.
- `test_nlp_training.py`: `train?incremental=...`, статус, `wait_for_training` (`READY`/`NONE`/`FAILED`/таймаут) с фейковыми `sleep`/`monotonic`, атрибуты ошибки.
- `test_nlp_inference.py`: все 9 методов, query/JSON/заголовки, повторяющиеся `tags`, `showAll`, разбор ответов, `text/plain`, валидация.
- `test_nlp_speller.py`: TSV ↔ `SpellerEntry`, пустой словарь, битые строки → `ResponseDecodeError`, загрузка списком и строкой, multipart.
- `test_nlp_project.py`: `export`/`import`, сохранение неизвестных полей, ошибки.
- `test_web_nlp_token.py`: `get`/`create`/`delete` (метод/путь), разбор UUID (и в кавычках), пустой ответ → ошибка, `Secret`, валидация, `AccountResolver`; дополнения `test_web_client.py`, `test_package.py`.

E2E (`tests/e2e/test_r3_e2e.py`, маркер `e2e`, облако; нужны `JAICP_BASE_URL`, `JAICP_TOKEN`, `JAICP_EMAIL`, `JAICP_PASSWORD`, иначе skip):
- Сценарий 1: проект `e2e-r3-<suffix>` → `web.nlp_token.create` → `NlpDirectClient`; создать сущность с записями и интент с фразами/паттерном; `intents.update` меняет `answer` и сохраняет незатронутые `description`/`customData`/`patterns`/`slots`; `entities.update` меняет `priority` и сохраняет `noSpelling`/остальные флаги; `markup`, `train(incremental=False)`, `wait_for_training`, `simple_inference` (путь интента), POST `inference`, `analyze`, `entities_lookup`, `detect_language`, `conform`, `inflect`; `speller.upload`/`get`; `project.export` содержит интент, `project.import_data` возвращает данные; `intents.export_file`/`import_file`.
- Сценарий 2 (токен): `get` совпадает с `create`, `delete` отзывает ключ (старый токен → `NotFoundError`), повторный `get` выдаёт рабочий.
- В `finally` — удаление проекта, `logout`, закрытие внешнего клиента через `try/finally`; токены и значения не печатаются.

## Риски

- **Нестабильный веб-endpoint токена** (`/cailapub/api/caila/accounts/...`): изолирован в `web/nlp_token.py`, помечен как недокументированный; проверен на облаке 2026-12-19, на 2026.1/2026.2 — нет.
- **Расхождения спецификации и облака** (полный список — в `docs/knowledge/nlp-direct-api.md`): `recursive-update` — полная замена; `get-by-paths` — query; singular/plural в `entities-by-name(s)`; лишние поля экспорта; типы времени обучения; фактические поля inference. Модели с `extra="allow"` устойчивы к новым полям.
- **Непроверенные разведкой места**: `upload_records_csv`, `update_record_by_name`, `Z-timezone`/`Z-refTime` — проверяются unit-тестами и, где возможно, E2E; при расхождении на облаке фиксируется отклонение в плане и в базе знаний.
- **Read-merge-write не атомарен**; каскадное изменение путей дочерних интентов.
- **Разрушительные операции**: `project.import_data` заменяет NLU-данные; `speller.upload` заменяет словарь; `nlp_token.delete`/`create` отзывают действующий токен — ломает параллельные CI-пайплайны с тем же токеном. Документируется.
- **Возможная утечка токена через сторонний логгер `httpx`**: в `httpx 0.29.0` URL запроса пишется на уровне INFO (`HTTP Request: ...`), не только DEBUG. Собственный транспорт и логгер библиотеки маскируют URL (`***`); README требует поднять уровень логгера `httpx` до `WARNING`+ или не включать его INFO/DEBUG при работе с NLP Direct. Гарантия критериев — для собственных логов/исключений/логов транспорта `jaicp_api_client`.
- **`wait_for_training`** не отличает старое обучение от нового; корректно вызывать после `train()`; `NONE` — терминальный статус. Проверено: сразу после `POST /nlu/train` статус — промежуточный `TRAINING` (в выборке 50–55 мс), поэтому ожидание после `train()` видит новое обучение; при возникновении расхождения на другой сборке — фиксировать в базе знаний и уточнять контракт.
- **Целевые on-prem LTS** 2026.1/2026.2 не проверяются (как в R0–R2): разведка и E2E — на облаке.

## Критерии успеха

- E2E на облаке проходит цикл «создать интент → фразы → обучить → проверить разбор» и остальные сценарии R3; после теста проектов `e2e-r3-` не остаётся.
- Токен NLP не попадает в `repr`, `str`, собственные логи библиотеки, сообщения и `url` исключений (включая `RateLimitError`); README предупреждает про INFO-лог `httpx` и маскирование.
- Unit-тесты покрывают сервисы, модели, маскирование, ожидание обучения и `NlpTokenService`.
- `ruff format --check`, `ruff check`, `mypy`, `pytest -m "not e2e"`, E2E и `pre-commit` зелёные; README, CHANGELOG, `docs/knowledge/nlp-direct-api.md` и план обновлены.
