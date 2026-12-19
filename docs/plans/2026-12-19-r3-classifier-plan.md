# R3. Классификатор и NLU: NLP Direct API — план

- Статус: done
- Дата: 2026-12-19
- Ревизия: 3 (синхронизация контракта с фактическим ответом экспорта и итогами ревью кода)
- Ревьювер: ревьювер планов (субагент)
- Ревью кода: approved (2026-12-19, отдельный субагент)
- Вердикт: approved (2026-12-19) (ревизия 2)
- Ветка: `feat/r3-classifier` (правки на месте, в корне репозитория)
- Уточнения ревизии 3: `Intent.id` допускает `None` (в экспорте проекта `id: null`); `PhraseMarkup.text` допускает `None`; публичный `QueryParams` — `list`/`tuple` пар; общие проверки списков id/строк вынесены в `validation.py`, разбор `list[str]` — в `models.base`
- Базовая ветка: `main`
- Дизайн: `docs/plans/2026-12-19-r3-classifier-design.md`
- Команда тестов: `uv run pytest -m "not e2e" -q`

## Цель

Реализовать полный клиент NLP Direct API и автоматизацию выпуска токена: маскирование токена в URL/исключениях/логах, повторяющиеся query-параметры транспорта, NLP-модели и сервисы (`intents`, `entities`, `training`, `inference`, `speller`, `project`), фасад `NlpDirectClient`, `NlpTokenService` в `WebClient`, публичные экспорты, документацию, базу знаний и E2E-сценарии. Вне рамок: Calls/Prompter/Imputer/Pushgate/Model/Reporter/Chat API, раскрытие секретов, `logLabelingSessionId`, работа с FAQ/skills сверх непрозрачного сохранения при экспорте/импорте.

## Влияние на публичный API

Новый пакет `jaicp_api_client.nlp` и экспорты верхнего уровня: `NlpDirectClient`, `IntentsService`, `EntitiesService`, `TrainingService`, `InferenceService`, `SpellerService`, `NlpProjectService`, `NlpTrainingError`, NLP-модели, константы `TRAINING_STATUSES`, `NAMED_ENTITY_TYPES`, `NAMED_ENTITY_RECORD_TYPES`, `INTENT_IMPORT_STRATEGIES`; `NlpTokenService` — из `jaicp_api_client` и `jaicp_api_client.web`. Аддитивно: `HttpTransport(sensitive_url_values=...)`, `HttpTransport.add_sensitive_url_values(...)`, повторяющиеся `params`; `mask_url(..., secrets=...)`; параметр `secrets` у `TransportError`, `ResponseDecodeError`, `ApiError` и наследников (включая `RateLimitError`) и у `api_error_from_response`; `WebClient.nlp_token`; `validate_intent_path`. R0–R2 не переписываются, новых зависимостей нет, версия остаётся `0.0.1`, изменения — в `[Unreleased]` `CHANGELOG.md`.

## Задачи

### T1. Маскирование токена в URL и исключениях

- Файлы: `src/jaicp_api_client/errors.py`, `tests/unit/test_errors.py`, `tests/unit/test_transport.py`
- Шаги: 1) падающие тесты: `mask_url(url, secrets=("tok/en",))` заменяет вхождения секретов на `***` в пути/URL (длинные секреты раньше коротких, пустые игнорируются), сохраняет прежнее поведение без `secrets`; `TransportError`, `ResponseDecodeError`, `ApiError`, `AuthenticationError`, `NotFoundError`, `RateLimitError`, `ServerError` принимают `secrets` и маскируют `url`; `api_error_from_response(response, method=..., secrets=...)` передаёт `secrets` во все ветки, включая 429 (`RateLimitError`); в `str(exc)` и `exc.url` токена нет; 2) реализация. <!-- pragma: allowlist secret -->
- Проверка: `uv run pytest tests/unit/test_errors.py tests/unit/test_transport.py -q`
- Готово, когда: тесты зелёные, существующие тесты ошибок и транспорта не изменены.

### T2. Транспорт: повторяющиеся params и sensitive_url_values

- Файлы: `src/jaicp_api_client/http/transport.py`, `tests/unit/test_transport.py`
- Шаги: 1) падающие тесты: `params={"paths": ["/a", "/b"], "size": 1}` даёт повторяющиеся `paths` в query; `params` принимает и последовательность пар `(key, value)`; прежний `Mapping[str, str | int | bool]` работает без изменений. `HttpTransport(base_url=..., config=..., sensitive_url_values=("tok",))` маскирует `tok` в debug-логах, `TransportError.url`, `ResponseDecodeError.url` и `ApiError.url` (включая 429); `add_sensitive_url_values(("tok2", ""))` идемпотентно добавляет непустые значения и не хранит пустые; `repr(transport)` не содержит значений; внешний клиент по-прежнему не закрывается; 2) реализация: типы `params`, внутренний кортеж секретов, проброс `secrets` во все `logger.debug`/исключения и в `api_error_from_response`.
- Проверка: `uv run pytest tests/unit/test_transport.py -q`
- Готово, когда: тесты зелёные, существующие тесты транспорта не сломаны.

### T3. Валидация пути интента

- Файлы: `src/jaicp_api_client/validation.py`, `tests/unit/test_validation.py`
- Шаги: 1) падающие тесты: `validate_intent_path` отклоняет `""` и путь без ведущего `/` (`ConfigurationError`), принимает `"/order"`; 2) реализация с русским docstring.
- Проверка: `uv run pytest tests/unit/test_validation.py -q`
- Готово, когда: тесты зелёные, существующие проверки валидации не изменены.

### T4. NLP-константы и пакет `nlp`

- Файлы: `src/jaicp_api_client/models/enums.py`, `src/jaicp_api_client/nlp/__init__.py`, `tests/unit/test_nlp_enums.py`
- Шаги: 1) падающие тесты: константы `TRAINING_STATUSES = ("NONE", "TRAINING", "READY", "FAILED")`, `NAMED_ENTITY_TYPES = ("dictionary", "annotation")`, `NAMED_ENTITY_RECORD_TYPES = ("pattern", "synonyms")`, `INTENT_IMPORT_STRATEGIES = ("overwrite", "merge", "unresolved", "cleanwrite", "skipwrite")`; пакет `jaicp_api_client.nlp` импортируется; 2) реализация констант и docstring пакета `nlp/__init__.py`.
- Проверка: `uv run pytest tests/unit/test_nlp_enums.py -q`
- Готово, когда: тесты зелёные, наборы констант соответствуют дизайну.

### T5. NLP-модели: интенты, сущности и разметка

- Файлы: `src/jaicp_api_client/nlp/models.py`, `tests/unit/test_nlp_models.py`
- Шаги: 1) падающие тесты: разбор синтетических JSON в форме фактических ответов (`camelCase`, `extra="allow"`): `Intent` (включая `priority`, `shared`, `classificationRules`, неизвестные поля), `IntentSummary`, `IntentCreate`, `IntentUpdate`, `IntentSearchCriteria`, `IntentRecursiveUpdateResult`, `IntentSlot`, `IntentClassificationRules`, `PhraseMarkup`, `EntityMarkup`, `WordAnnotations`, `WordMarkup`, `InitialMarkup`, `NamedEntity`, `NamedEntityCreate`, `NamedEntityUpdate`, `NamedEntityWithRecords`, `EntityRecordInput`, `EntityRecord`, `EntityRecordsPage`; `model_dump(by_alias=True, exclude_unset=True)` для `IntentCreate(path="/order")` равен `{"path": "/order"}`; `IntentUpdate()` пуст; неверный JSON → `ModelDecodeError` без значений; 2) реализация моделей (все наследники `ApiModel`).
- Проверка: `uv run pytest tests/unit/test_nlp_models.py -q`
- Готово, когда: тесты зелёные, схема `model_json_schema(by_alias=True)` содержит ожидаемые camelCase-ключи.

### T6. NLP-модели: обучение, разбор, словарь и экспорт проекта

- Файлы: `src/jaicp_api_client/nlp/models.py`, `tests/unit/test_nlp_models.py`
- Шаги: 1) падающие тесты: `TrainingStatus` переводит epoch-мс в UTC `datetime`, `0`/отсутствие → `None`, `lastModelTrainTime`/`cachedModelTrainTime` остаются `int` (длительность), `bool`/строка в дате → `ModelDecodeError` via `parse_into`; `KnownSlot`, `InferenceRequest`, `InferencePhraseRequest`, `InferenceMultipleRequest`, `IntentResult`, `InferenceVariant`, `InferenceResult`, `InferenceResponse`, `AnalyzeRequest`, `AnalyzeResponse`, `SpellerEntry`, `NluProjectInfo`, `NluSystemEntity`, `NluProjectData` (с `settings: ProjectSettings` и неизвестными `faq`/`skills`); round-trip `NluProjectData` dump→validate сохраняет лишние поля; 2) реализация.
- Проверка: `uv run pytest tests/unit/test_nlp_models.py -q`
- Готово, когда: тесты зелёные, `NluProjectData` использует модель `ProjectSettings` из R1.

### T7. `IntentsService`

- Файлы: `src/jaicp_api_client/nlp/intents.py`, `tests/unit/test_nlp_intents.py`
- Шаги: 1) падающие тесты через `HttpTransport(base_url=..., config=..., client=MockTransport-клиент)` (без `NlpDirectClient`): `list` (`GET /intents`), `get` (`GET /intents/{id}`), `get_by_paths` (`GET /intents/get-by-paths`, `paths` повторяющимися query-параметрами), `search` (`POST /intents/search`, body `exclude_unset`), `create` (`POST /intents`, путь проверяется `validate_intent_path`), `update` (read-merge-write: `GET /intents/{id}`, затем `POST /intents/{id}/recursive-update` с `id` и всеми writable-полями + `priority`/`classificationRules`, если есть; `shared` и extra не отправляются; непереданные поля сохраняются), `delete` (один id или список → `POST /intents/delete-multiple` массивом), `delete_by_paths` (`POST /intents/delete-multiple-by-paths`), `export_file` (`GET /intents/export-file` → bytes), `import_file` (`POST /intents/import?strategy=...`, multipart `file`: байты как есть, последовательность моделей сериализуется в JSON-массив); валидация id, путей и пустых списков; маппинг 400/404/405; 2) реализация с русскими docstring'ами.
- Проверка: `uv run pytest tests/unit/test_nlp_intents.py -q`
- Готово, когда: тесты зелёные, read-merge-write не теряет непереданные поля.

### T8. `EntitiesService`: сущности и имена

- Файлы: `src/jaicp_api_client/nlp/entities.py`, `tests/unit/test_nlp_entities.py`
- Шаги: 1) падающие тесты через `HttpTransport` с `MockTransport` (без `NlpDirectClient`): `list` (`GET /entities`, query `withRecordsCount`), `get`, `get_by_name` (`GET /entities-by-name/{name}`), `get_by_names` (`GET /entities/get-by-names`, `names` повторяются), `all_names` (`GET /entities/all-names`, список строк), `create` (`POST /entities`), `update` (read-merge-write: `GET /entities/{id}`, `PUT /entities/{id}` с `id` и writable-полями `name`, `type`, `enabled`, `priority`, `noSpelling`, `noMorph`, `phoneticSearch`, `fuzzySearch`, `client`; `shared`, `hidden`, `itemsCount`, extra не отправляются), `delete` (один id или список → `POST /entities/delete-multiple`), `delete_by_names` (`POST /entities/delete-multiple-by-name`); валидация id/имён/пустых списков; ошибки; 2) реализация.
- Проверка: `uv run pytest tests/unit/test_nlp_entities.py -q`
- Готово, когда: тесты зелёные, read-only поля не отправляются.

### T9. `EntitiesService`: записи словарей

- Файлы: `src/jaicp_api_client/nlp/entities.py`, `tests/unit/test_nlp_entities.py`
- Шаги: 1) падающие тесты через `HttpTransport` с `MockTransport` (без `NlpDirectClient`): по id — `list_records` (`GET /entities/{id}/records` с `page`, `size`, `searchQuery`, `clientId` в query → `EntityRecordsPage`), `create_record` (`POST .../records`, тело `{"data": <EntityRecordInput>, "clientId"?: ...}` по схеме `CreateNamedEntityRecordData`), `update_record` (`PUT .../records/{recordId}`, тело `{"data": <EntityRecordInput>, "clientId"?: ...}`), `replace_records` (`PUT .../records`, `{"data": [...]} ` + `clientId` в теле при заданном; пустой список разрешён), `delete_records` (`POST .../records/delete-multiple`, при заданном `client_id` — query `clientId`, в теле только массив id без `clientId`), `upload_records_csv` (`POST .../records/upload?type=zb-csv`, multipart `file`, CSV filename/type); по имени — `list_records_by_name` (`GET /entities-by-names/{name}/records`, `clientId` в query), `create_record_by_name` (`POST .../records`, тоже обёртка `{"data": ...}` + `clientId` в теле), `update_record_by_name` (`PUT /entities-by-names/{name}/records/{recordId}`, обёртка `{"data": ...}` + `clientId` в теле), `replace_records_by_name` (`PUT /entities-by-name/{name}/records`, singular, `{"data": [...]} ` + `clientId` в теле), `delete_records_by_name` (`POST /entities-by-names/{name}/records/delete-multiple`, `clientId` в query, в теле только массив id без `clientId`); для `delete_records`/`delete_records_by_name` отдельно проверить отсутствие query `clientId` при `client_id=None`; валидация `page >= 0`, `size >= 1`, положительных id, пустых имён/списков; `2) реализация.
- Проверка: `uv run pytest tests/unit/test_nlp_entities.py -q`
- Готово, когда: тесты зелёные, пути singular/plural и обёртки тел соответствуют дизайну и спецификации.

### T10. `TrainingService` и `NlpTrainingError`

- Файлы: `src/jaicp_api_client/nlp/training.py`, `src/jaicp_api_client/errors.py`, `tests/unit/test_nlp_training.py`
- Шаги: 1) падающие тесты через `HttpTransport` с `MockTransport`: `train(incremental=True/False)` шлёт `POST /nlu/train` с query `incremental` и принимает `{}`; `status` шлёт `GET /nlu/status` и разбирает `TrainingStatus`; `wait_for_training` с инжектированными `sleep`/`monotonic`: немедленный `READY`/`NONE` возвращает статус без sleep; опрос до `READY` спит `poll_interval`; `FAILED` поднимает `NlpTrainingError` (`status`, `timed_out=False`, `last_error` в атрибуте, не в `str`); истечение `timeout` — `timed_out=True`; `timeout <= 0`/`poll_interval <= 0` → `ConfigurationError`; 2) реализация `NlpTrainingError(JaicpError)` и сервиса.
- Проверка: `uv run pytest tests/unit/test_nlp_training.py -q`
- Готово, когда: тесты зелёные, тесты не спят реальное время.

### T11. `InferenceService`

- Файлы: `src/jaicp_api_client/nlp/inference.py`, `tests/unit/test_nlp_inference.py`
- Шаги: 1) падающие тесты через `HttpTransport` с `MockTransport`: `markup` (`GET /nlu/markup?query=` → `InitialMarkup`), `entities_lookup` (`GET /nlu/entities` с `query`, `showAll`, `clientId` в query, заголовками `Z-timezone`/`Z-refTime` → `PhraseMarkup`), `simple_inference` (`GET /nlu/inference` с `query`, `clientId` в query, заголовками → `InferenceResult`), `inference` (`POST /nlu/inference`, JSON `exclude_unset`, заголовки; `clientId` передаётся в JSON-теле из `InferenceRequest.client_id`, query `clientId` не отправляется), `inference_multiple` (`POST /nlu/inference-multiple` → `list[InferenceResponse]`; `clientId` в query не отправляется, поля `clientId` в модели `InferenceMultipleRequest` нет), `analyze` (`POST /nlu/analyze` → `AnalyzeResponse`; `clientId` внутри JSON `data.clientId`, query `clientId` не отправляется), `conform` (`GET /nlu/conform` `text`, `number` → `str` из `response.text`), `inflect` (`GET /nlu/inflect` `text`, повторяющиеся `tags`, `dict` при заданном `dictionary` → `str`), `detect_language` (`POST /nlu/detectlanguage` `{"documents": [...]}` → `list[str]`); валидация пустых `text`/`query`/`tags`/`documents`, `number < 0`, типов `timezone`/`ref_time`; 400/404/429/500 маппятся; 2) реализация.
- Проверка: `uv run pytest tests/unit/test_nlp_inference.py -q`
- Готово, когда: тесты зелёные, `Z-timezone`/`Z-refTime` не отправляются при `None`, размещение `clientId` проверено тестами.

### T12. `SpellerService`

- Файлы: `src/jaicp_api_client/nlp/speller.py`, `tests/unit/test_nlp_speller.py`
- Шаги: 1) падающие тесты через `HttpTransport` с `MockTransport`: `get` (`GET /speller`) разбирает TSV `word\tfrequency` (`text/plain`), пустой ответ → `[]`, хвостовой `\n` срезается, отрицательные частоты допустимы; строка без `\t`, пустое слово или нецелая частота → `ResponseDecodeError` без сырых значений; `upload` принимает `Sequence[SpellerEntry]` (сериализует `word\tfrequency` через `\n`) или готовую строку, шлёт `POST /speller` multipart с полем `file` (`speller.tsv`, `text/tab-separated-values`) и разбирает ответный TSV; 2) реализация.
- Проверка: `uv run pytest tests/unit/test_nlp_speller.py -q`
- Готово, когда: тесты зелёные, сырые значения не попадают в ошибки.

### T13. `NlpProjectService`

- Файлы: `src/jaicp_api_client/nlp/project.py`, `tests/unit/test_nlp_project.py`
- Шаги: 1) падающие тесты через `HttpTransport` с `MockTransport`: `export` (`POST /export` → `NluProjectData`, настройки разбираются `ProjectSettings`, неизвестные `faq`/`skills` сохраняются); `import_data` (`POST /import` с полным `model_dump(by_alias=True)` и extras → `NluProjectData`); ошибки 400/404/429/500 маппятся; в docstring отмечена замена NLU-данных проекта; 2) реализация.
- Проверка: `uv run pytest tests/unit/test_nlp_project.py -q`
- Готово, когда: тесты зелёные, round-trip без потерь.

### T14. `NlpTokenService`

- Файлы: `src/jaicp_api_client/web/nlp_token.py`, `tests/unit/test_web_nlp_token.py`
- Шаги: 1) падающие тесты через `HttpTransport` с `MockTransport` и `AccountResolver(transport, account_id=42)`: `get` → `GET /cailapub/api/caila/accounts/{accountId}/projects/{short}/getAccessKey`, `create` → `POST .../createAccessKey`, `delete` → `POST .../deleteAccessKey` (ответ `{}`/204 → `None`); ответ с токеном — голый UUID текстом (и в кавычках) → `Secret`, пустой/не-UUID/лишний текст → `ResponseDecodeError` без значений; `short` кодируется и обязан быть непустым; в логах/ошибках/`repr` токена нет; 2) реализация.
- Проверка: `uv run pytest tests/unit/test_web_nlp_token.py -q`
- Готово, когда: тесты зелёные, значения не раскрываются в сообщениях.

### T15. Фасад `NlpDirectClient` и экспорты пакета `nlp`

- Файлы: `src/jaicp_api_client/nlp/client.py`, `src/jaicp_api_client/nlp/__init__.py`, `tests/unit/test_nlp_client.py`
- Шаги: 1) падающие тесты через `MockTransport`: неверный тип `config`/`token` и пустой токен → `ConfigurationError`; `base_url` = `config.base_url.rstrip("/") + "/cailapub/api/caila/p/" + quote(token, safe="")` (проверить токен с `/`); `auth is None`; `sensitive_url_values` содержит urlencoded-токен; `from_transport(transport, token=...)` проверяет токен, вызывает `add_sensitive_url_values`, не закрывает внешний транспорт и маскирует токен в возникшей ошибке; `aclose`/контекст закрывают только собственный транспорт; сервисы `intents`, `entities`, `training`, `inference`, `speller`, `project` привязаны (уже существуют к T15); `repr`/`str`/логи без токена; `jaicp_api_client.nlp` экспортирует фасад, сервисы, `NlpTrainingError`, модели и константы; 2) реализация фасада и реэкспорты из `nlp/__init__.py`.
- Проверка: `uv run pytest tests/unit/test_nlp_client.py -q`
- Готово, когда: тесты зелёные, токен нигде не раскрывается.

### T16. Интеграция `NlpTokenService` в `WebClient`

- Файлы: `src/jaicp_api_client/web/client.py`, `src/jaicp_api_client/web/__init__.py`, `tests/unit/test_web_client.py`
- Шаги: 1) падающие тесты: `WebClient.__init__` и `from_transport` привязывают `nlp_token: NlpTokenService` с тем же транспортом и `AccountResolver`; `NlpTokenService` импортируется из `jaicp_api_client.web`; транспорт веб-контура сохраняет заголовок `Product: botadmin`; 2) реализация привязки и экспорт из `web/__init__.py`.
- Проверка: `uv run pytest tests/unit/test_web_client.py -q`
- Готово, когда: тесты зелёные, прежние сервисы `WebClient` не изменены.

### T17. Публичные экспорты верхнего уровня

- Файлы: `src/jaicp_api_client/__init__.py`, `tests/unit/test_package.py`
- Шаги: 1) падающие тесты: `NlpDirectClient`, сервисы, `NlpTrainingError`, NLP-модели и константы, `NlpTokenService` в `__all__` и доступны в `jaicp_api_client`; имена R0–R2 на месте; 2) реэкспорт из `nlp` и `web`.
- Проверка: `uv run pytest tests/unit/test_package.py -q`
- Готово, когда: тесты зелёные, прежние экспорты не потеряны.

### T18. База знаний NLP Direct API

- Файлы: `docs/knowledge/nlp-direct-api.md`, `docs/knowledge/README.md`
- Шаги: 1) новый файл с проверенными фактами из дизайна (дата, облачный инстанс, статусы `проверено`/`требует проверки`): базовый URL, токен и веб-endpoints, ошибки, интенты/сущности/записи, обучение, экспорт/импорт, speller, разбор, размещение `clientId`, расхождения спецификации и облака; 2) строка индекса в `docs/knowledge/README.md`.
- Проверка: `uv run pre-commit run --all-files`
- Готово, когда: хуки зелёные, нет секретов, реальных хостов и идентификаторов.

### T19. README и CHANGELOG

- Файлы: `README.md`, `CHANGELOG.md`
- Шаги: 1) раздел NLP Direct API: получение токена, базовый URL, цикл «интент → фразы → train → wait_for_training → inference», оговорки read-merge-write, предупреждения о разрушительных операциях (`import_data`, `speller.upload`, `nlp_token.create/delete`) и о INFO-логе `httpx` (поднять уровень логгера до `WARNING`+); 2) записи в `[Unreleased]` `CHANGELOG.md`.
- Проверка: `uv run pre-commit run --all-files`
- Готово, когда: хуки зелёные, примеры соответствуют API.

### T20. E2E-сценарии R3

- Файлы: `tests/e2e/test_r3_e2e.py`
- Шаги: 1) фикстуры: внешний `httpx.AsyncClient`, `WebSessionAuth`, транспорт контура `web` с `Product: botadmin`, `WebClient.from_transport`, `PublicClient`; в `finally` — удаление проектов `e2e-r3-`, `logout` и закрытие внешнего клиента (токены не печатать); 2) сценарий 1: создать проект → `web.nlp_token.create(short)` → `NlpDirectClient(config=config, token=...)` в `async with` (или `aclose()` в `finally`), чтобы транспорт закрывался и при падении; создать сущность `city` с записями и интент `/order` с фразами/паттерном/слотами; `intents.update` меняет `answer`, сохраняет `description`/`customData`/`patterns`/`slots`; `entities.update` меняет `priority`, сохраняет `noSpelling` и флаги; `markup("заказать пиццу")`; `train(incremental=False)`; `wait_for_training`; `simple_inference("заказать пиццу")` возвращает путь `/order`; POST `inference`, `analyze`, `entities_lookup`, `detect_language(["привет"])` → `["ru"]`, `conform`/`inflect` возвращают строки; `speller.upload`/`get`; `project.export` содержит интент, `project.import_data(exported)` проходит; `intents.export_file`/`import_file`; 3) сценарий 2: `create` даёт токен, `get` возвращает тот же токен, `delete` отзывает (старый токен → `NotFoundError` на `status`), `get` выдаёт новый рабочий токен; клиент закрывается в `finally`/`async with` и в этом сценарии.
- Проверка: задать в окружении `JAICP_BASE_URL`, `JAICP_TOKEN`, `JAICP_EMAIL`, `JAICP_PASSWORD` (и при необходимости `JAICP_CA_BUNDLE`), выполнить `uv run pytest tests/e2e -m e2e -q`
- Готово, когда: все E2E прошли на облачном инстансе, проектов `e2e-r3-` не осталось; при отсутствии переменных тесты пропускаются.

### T21. Финальная проверка

- Файлы: `docs/plans/roadmap.md`, `docs/plans/2026-12-19-r3-classifier-plan.md`; при необходимости — правки кода по замечаниям ревью.
- Шаги: 1) `uv run ruff format --check .`; 2) `uv run ruff check .`; 3) `uv run mypy`; 4) `uv run pytest -m "not e2e" -q`; 5) E2E-прогон; 6) `uv run pre-commit run --all-files`; 7) новое ревью кода отдельным субагентом; 8) после аппрува — статус R3 «готов» и дата в `docs/plans/roadmap.md`, статус плана `done`.
- Проверка: все команды из шагов 1–6.
- Готово, когда: все проверки зелёные, ревью кода `approved`, план и roadmap обновлены.
