# NLP Direct API: проверенные факты

Проверено на облачном инстансе 2026-12-19 (временный проект, веб-сессия, токен через веб-endpoint, запросы к NLP Direct). Статусы: `проверено`, `требует проверки` (по спецификации или не проверено на облаке). Токен выпускается через недокументированный веб-endpoint; на on-prem 2026.1/2026.2 он не проверялся.

## Базовый URL, токен и ошибки

- NLP Direct: `<base>/cailapub/api/caila/p/{token}/...`; токен — UUID в пути. Заголовок `Authorization` не нужен, веб-cookie не используются. Базовый URL NLP Direct — `config.base_url`; для нестандартной маршрутизации используется `NlpDirectClient.from_transport`. — проверено
- Токен в пути маскируется в логах и исключениях библиотеки; `httpx 0.29` логирует полный URL на INFO, поэтому логгер `httpx` нужно поднять до `WARNING`+. — проверено
- Ошибки платформы: JSON `{"errors": [{"errorCode": "...", "message": "...", "args": ...}], "error": {...}}`. Неверный токен — 404 `caila.projects.access_key_not_found`; неизвестный метод/неверный HTTP-метод — 405 `{"error": 405}`; валидация — 400 с кодами `caila.*`. — проверено
- Ошибки 400/405/415 → `ApiError`, 401/403 → `AuthenticationError`, 404 → `NotFoundError`, 429 → `RateLimitError`, 5xx → `ServerError`; тело остаётся в `exc.body` и не входит в `str(exc)`. — проверено

## Выпуск токена (веб-сессия)

- Пути: `/cailapub/api/caila/accounts/{accountId}/projects/{shortName}/...`. `GET .../getAccessKey` идемпотентно возвращает текущий UUID (или выпускает первый); `POST .../createAccessKey` ротирует токен (старый перестаёт работать: `GET /nlu/status` со старым токеном → 404); `POST .../deleteAccessKey` отзывает токен (ответ `{}`). После `delete` `getAccessKey` выдаёт новый токен. — проверено
- Ответы с токеном — голый UUID текстом (36 символов, `application/json`, не JSON-строка в кавычках). — проверено
- Ротация и отзыв ломают параллельные CI-пайплайны с тем же токеном; `getAccessKey` безопасен. — проверено

## Интенты

- `POST /intents` (201, тело `IntentData`) создаёт интент; `path` обязан начинаться с `/`, иначе 400 `caila.intents.path_must_start_with_slash`. — проверено
- `GET /intents` возвращает список `IntentSummaryData`: `id`, `path`, `enabled`, `itemsCount`, `stagedPhrases`. `GET /intents/{id}` возвращает `IntentData`: `id`, `path`, `description`, `answer`, `customData`, `enabled`, `phrases`, `patterns`, `slots`, а также фактические `shared`, `priority`, `classificationRules`. — проверено
- `POST /intents/{id}/recursive-update` (200, `updatedIntent`, `affectedRecords`) требует `id` в теле, совпадающий с путём (иначе 400 `caila.intents.intent_id_in_path_differs_from_body_id`). Это полная замена: непереданные поля сбрасываются в `null`/значения по умолчанию (`priority: 0`, `classificationRules: {"refs": []}`); `shared` read-only. — проверено
- `PUT`/`PATCH`/`POST /intents/{id}` и `DELETE /intents/{id}` → 405. Удаление — `POST /intents/delete-multiple` (тело — массив id, 204) и `POST /intents/delete-multiple-by-paths` (массив путей, 204). — проверено
- `GET /intents/get-by-paths?paths=...` принимает повторяющиеся query `paths`; тело-массив игнорируется. — проверено
- `POST /intents/search` (тело `IntentsSearchCriteria`: `path`, `description`, `answer`, `phrases`, `slots`, все необязательные) → `IntentSummaryData[]`. — проверено
- `GET /intents/export-file` → `application/octet-stream`, pretty-printed JSON-массив интентов; `POST /intents/import?strategy=...` — multipart `file`, `strategy` из `overwrite|merge|unresolved|cleanwrite|skipwrite`, ответ — `IntentSummaryData[]`. — проверено

## Сущности и записи словарей

- `GET /entities?withRecordsCount=bool`, `POST /entities` (201), `GET/PUT /entities/{entityId}` (`PUT` требует `id` в теле, равный пути, и принимает writable-поля `NamedEntityData`: `name`, `type`, `enabled`, `priority`, `noSpelling`, `noMorph`, `phoneticSearch`, `fuzzySearch`, `client`), `POST /entities/delete-multiple`, `POST /entities/delete-multiple-by-name`, `GET /entities/get-by-names?names=...`, `GET /entities/all-names`. — проверено
- Ответ сущности содержит фактические `shared`, `hidden`, `itemsCount` (`hidden` и `shared` read-only; `itemsCount` — число записей в списке и `null` в карточке). — проверено
- Записи по id: `GET/POST/PUT /entities/{entityId}/records` (`GET` — `{"paging", "records"}`, `POST` — 201, `PUT` заменяет весь список), `PUT /entities/{entityId}/records/{recordId}`, `POST /entities/{entityId}/records/delete-multiple`, `POST /entities/{entityId}/records/upload?type=zb-csv` (multipart `file`). — проверено
- HTTP-тела записей: создание/обновление одной записи — `{"data": {"type", "rule", "value"}, "clientId"?: ...}`; замена всех записей — `{"data": [{"type", "rule", "value"}, ...], "clientId"?: ...}`. Доменная модель полей записи в HTTP всегда внутри `data`, не на верхнем уровне. — проверено (спецификация и проба)
- Ответ записи: `{"type": "synonyms|pattern", "rule": [...], "value": ..., "id": ..., "clientId": ...}`. — проверено
- По имени: `GET /entities-by-name/{name}` (`entity` + `records`), `GET/POST /entities-by-names/{name}/records`, `POST /entities-by-names/{name}/records/delete-multiple`, `PUT /entities-by-names/{name}/records/{recordId}`. Замена всех записей — `PUT /entities-by-name/{name}/records` (singular, 200), plural даёт 405. — проверено (кроме `PUT .../{recordId}` по имени — требует проверки)

## Обучение

- `POST /nlu/train?incremental=bool` → 200 `{}`; `GET /nlu/status` возвращает `trainingStatus` (`NONE`, `TRAINING`, `READY`, `FAILED`), `lastError`, `lastChangeInIntents`, `lastChangeInEntities`, `lastModelTrainStart`, `lastModelTrainTime`, `cachedModelTrainStart`, `cachedModelTrainTime`. — проверено
- Время в статусе — epoch-мс (`0` означает отсутствие); `lastModelTrainTime`/`cachedModelTrainTime` — длительность в мс (например, 119–144), а не дата. — проверено
- Сразу после `POST /nlu/train` статус — промежуточный `TRAINING` (наблюдалось 55–294 мс до `READY`, в зависимости от `incremental`). Устаревший `READY` в выборке не наблюдался. — проверено

## Экспорт, импорт и словарь опечаток

- `POST /export` и `POST /import` — JSON `ProjectExportImportData`: `project` (`id` — строка, `name`, `folder`), `settings` (совпадает с `ProjectSettings`), `intents`, `entities` (в экспорте `intent.id` и `entity.id` равны `null`), `enabledSystemEntities`, `spellerDictionary`, `systemEntities`, `faq`, `skills` (вне спецификации). Round-trip `export → import` возвращает 200. — проверено
- `GET /speller` → `text/plain` TSV `word\tfrequency` (пустой ответ для пустого словаря); `POST /speller` — multipart `file`, возвращает обновлённый TSV; `PUT /speller` → 405; `text/tab-separated-values` вне multipart → 415. — проверено

## Разбор фраз

- `GET /nlu/markup?query=` → `{"source", "correctedText", "words": [...]}`. — проверено
- `GET /nlu/inference?query=...` → `{"intent": {...}|null, "confidence", "weights": {"patterns", "phrases"}, "slots", "debug", "content", "classificationRules"}`; без обученной модели/совпадений поля `null`. — проверено
- `POST /nlu/inference` (тело `InferenceRequestData`) → `{"phrase", "variants": [{"intent", "confidence", "slots", "debug", ...}], "spelledWords"}`; после обучения на фразах интента confidence `1.0`, путь интента в `intent.path`. — проверено
- `POST /nlu/inference-multiple` → массив таких же объектов; `POST /nlu/analyze` → `{"markup", "entitiesLookup", "inference"}`; `GET /nlu/entities?query=&showAll=bool` → `PhraseMarkupData`. — проверено
- `GET /nlu/conform?text=&number=` и `GET /nlu/inflect?text=&tags=...` → `text/plain`; `POST /nlu/detectlanguage` (`{"documents": [...]}`) → массив кодов языков. — проверено

## clientId и заголовки времени

- Query `clientId`: `GET /nlu/inference`, `GET /nlu/entities`, `GET .../records` (по id и по имени), `POST .../records/delete-multiple` (по id и по имени). — требует проверки (по спецификации; на облаке отдельно не проверялось)
- Тело: `POST /nlu/inference` (`clientId` в `InferenceRequestData`), `POST /nlu/analyze` (внутри `data.clientId`), `POST .../records` и `PUT .../records/{recordId}`, `PUT .../records` (замена всех записей). — требует проверки (по спецификации)
- `POST /nlu/inference-multiple` не имеет поля `clientId`. — требует проверки (по спецификации)
- `POST /nlu/inference`, `/nlu/inference-multiple`, `/nlu/analyze` принимают только заголовочные `Z-timezone`/`Z-refTime`; query `clientId` у них нет. Заголовки на облаке не проверялись. — требует проверки

## Расхождения спецификации и облака

- Спецификация неполна: `IntentData` в облаке содержит `shared`, `priority`, `classificationRules`; экспорт проекта содержит `project`, `faq`, `skills` сверх описанного. — проверено
- `GET /entities` отдаёт фактические `hidden`, `shared`, `itemsCount`; в `PUT /entities/{id}` read-only поля не требуются и не сохраняются как запись. — проверено
- `recursive-update` интента сбрасывает непереданные `priority`/`classificationRules`, поэтому клиент шлёт их обратно, если они были в прочитанном интенте. — проверено

## Разрушительные операции

- `NlpProjectService.import_data` заменяет NLU-данные проекта; `SpellerService.upload` заменяет словарь; `NlpTokenService.create`/`delete` отзывают действующий токен. Предупреждать пользователя до вызова. — проверено
