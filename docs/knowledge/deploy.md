# Публикация и загрузка кода: проверенные факты

Проверено на облачном инстансе 2026-12-19 (временный проект, тестовый канал
`CHAT_API`, веб-сессия с `Product: botadmin`). Сырые ответы остались вне
репозитория. Статусы: `проверено`, `требует проверки`.

## Публикация через Channel API + Async API (Bearer)

- `POST /api/v1/async/bot-channels/deploy` — тело `DeployBotChannelDto`:
  `projectShortName`, `botId`, `forceDeploy`, `skipNotifications`, `skipTests`,
  `runTestsInBackground`; обязательны `projectShortName` и `botId`, булевы поля
  по умолчанию `false`. — проверено
- Успешный запуск — `200` с пустым телом и заголовками `z-request-id` (UUID),
  `z-is-ok`, `z-is-async-request`, `z-request-time`, `z-response-time`;
  `requestId` в теле ответа отсутствует. — проверено
- `GET /api/v1/async/events?requestId=<uuid>&timeout=<секунды>&startTime=<epoch-мс>` —
  long polling; `timeout` измеряется в секундах (`1` → ~1.4 с, `3` → ~3.1 с;
  `timeout=0` возвращает ответ сразу, ~0.3 с, но не отдаёт даже готовые события;
  для их получения нужен `timeout >= 1` (проверено: пять опросов с `timeout=0` при
  готовом событии вернули `[]`, следующий с `timeout=1` — событие). Ответ —
  `{"response": [...]}`;
  `response` может быть JSON-строкой (`"[]"`), поэтому разбор принимает массив
  и строку с JSON-массивом. — проверено
- Элемент ответа: `isOk: bool`, `requestId: str`, `isAsync: bool`,
  `requestTime`, `responseTime`, `payload`, `error`. Время —
  `YYYY-MM-DD HH:MM:SS.mmm` без смещения; в успешном ответе `isOk: true`,
  `error: null`. — проверено
- Форма непустого `error` на облаке не проверялась. По спецификации Async API
  `error` — объект `ErrorDto` (`error`, `message`, `args`); клиент разбирает
  защитно (словарь/строка, все ключи необязательны). — требует проверки
- `payload` деплоя: `botId`, `taskId` (число — id записи истории деплоя),
  `userId`, `userLogin`, `status`, `refType`, `refValue`, `revisionComment`,
  `revisionHash`, `startDate`/`finishDate` (epoch-мс), `output`. — проверено
- `payload.status`: `ok`, `deployFailed` (ошибка сборки/парсера), `testFailed`
  (провал автотестов). — проверено
- При `skipTests=true` публикация возвращает `status: "ok"`; при
  `skipTests=false` без включённых тестов в `output` встречается
  `No tests to run (check your chatbot config)`, статус `ok`. — проверено
- Синтаксическая ошибка: `isOk: true`, `payload.status: "deployFailed"`,
  `output` содержит строки вида `src/main.sc:1:1 <сообщение>` и завершается
  `DEPLOY FAILED!`. — проверено
- Провал автотестов: `isOk: true`, `payload.status: "testFailed"`, `output`
  содержит `test.xml ->`, затем `Error in test-case '<id>' at line <n>: <сообщение>`,
  итог `FAILED. <k> errors over <n> test cases. ...` и `DEPLOY FAILED.`. — проверено
- `runTestsInBackground=true` с `skipTests=false` принимается, но при падающих
  тестах результат async-события нестабилен: в разных запусках одного сценария
  возвращались и `status: "testFailed"`, и `status: "ok"` (деплой завершается до
  фоновых тестов). Typed-ошибка тестов гарантируется в режиме «сначала тесты»
  (`skipTests=false, runTestsInBackground=false`); в фоновом режиме ошибки
  тестов могут быть доступны только позже/в истории. — проверено (облако,
  2026-12-19)

## Шаблон проекта и загрузка кода (веб-сессия, editorbe)

- `POST /api/v1/projects` в облаке сейчас создаёт проект без канала:
  `ChannelService.list(project.id)` вернул `[]`; канал `CHAT_API` создаётся
  через `ChannelService.create`. — проверено
- Проект из шаблона по умолчанию содержит файлы `/chatbot.yaml`,
  `/src/entryPoint.sc`, `/src/main.sc` (`theme: /`), `/src/params.yaml`,
  `/test/test.xml` (пустой `<test><test-case></test-case></test>`). В
  `/chatbot.yaml` по умолчанию задано `tests:\n    exclude:\n        - '*.xml'`,
  поэтому автотесты не запускаются, пока блок исключения не убран. — проверено
- Для включения тестов в пробе блок заменялся на `tests:\n    exclude: []`, в
  `/test/test.xml` записывался падающий тест
  `<test><test-case id="fail"><q>/start</q><a state="/NoSuchState"/></test-case></test>`;
  после `content/push` и `deploy(skip_tests=false)` вернулся `status: "testFailed"`. — проверено
- `GET /api/editorbe/accounts/{accountId}/projects/{shortName}/content/tree` →
  `{"mainFile", "files": [{"name", "lastModified", "hasLocalChanges"}], "dependencies", "systemDependencies"}`;
  `lastModified` — epoch-мс; `dependencies`/`systemDependencies` — массивы файлов
  той же формы (в пробе `dependencies: []`; лишние поля сохраняются). — проверено
- `GET .../content/file?file={path}` → `{"name", "lastModified", "content"}`;
  `file` обязан начинаться с `/` (иначе 400 `editorbe.validation.file_path_slash`). — проверено
- `POST .../content/file?file={path}&force={bool}` — JSON
  `{"name": "<path>", "lastModified"?: <epoch-мс>, "content": "<строка>"}`;
  ответ 200 с `{"name", "lastModified", "content"}`; `lastModified` можно опустить. — проверено
- `DELETE .../content/file?file={path}` → 200 `{}`; `POST .../content/push` с
  `{"commitMessage": "<сообщение>"}` → 200 `{}`. — проверено
- Загрузка целого архива через `content/import` (`ProjectBackupService.import_project`)
  уже проверена в R2; файловые операции и `push` дополняют локальный сценарий CI. — проверено

## Ограничения и следствия для клиента

- Линтер и `/validate` не входят в публичный API R4: клиент проверяет публикацию
  через сам деплой и разбирает ошибки парсера/тестов из `output`. — по roadmap
- Веб-эндпоинты `content/*` недокументированы и могут меняться между сборками;
  на on-prem 2026.1/2026.2 они не проверялись. — требует проверки
- Формат `output` и непустого `error` может отличаться на других версиях;
  клиент сохраняет сырой `output` в исключении и классифицирует только известные
  статусы, неизвестный статус даёт `DeployPlatformError`. — требует проверки
