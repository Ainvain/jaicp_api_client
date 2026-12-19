# Веб-API JAICP: проверенные факты

Проверено на облачном инстансе 2026-12-18–19 веб-сессией (`WebSessionAuth`) с заголовком `Product: botadmin`. Эндпоинты не входят в публичную документацию и могут меняться между сборками.

## Общие правила

- `accountId` доступен из `GET /api/accountsadmin/c/authorization/check-authorized`: `userData.accountId`, список доступных аккаунтов — `userData.accounts[].accountId`. — проверено
- В путях `editorbe` и `integrationadapter` в сегменте `{projectId}` можно передавать `shortName` проекта (например, `demo-project`). — проверено
- Мутирующие методы требуют `x-xsrf-token` из cookie `XSRF-TOKEN` и `Product: botadmin` (это уже делает веб-сессия ядра). — проверено

## Аккаунты и переключение (accountsadmin)

- `GET /api/accountsadmin/c/authorization/check-authorized`: `userData.accounts[]` содержит элементы с `accountId` (int), `accountShortName` (str), `accountOwner` (bool), `accountVerificationStatus` (str), `countryIsoCode` (str), `permissions` (массив строк), `features` (массив строк), `groups` (массив; форму элементов на тестовом аккаунте проверить не удалось — был пуст). — проверено (облако, 2026-12-19)
- `POST /api/accountsadmin/c/authorization/select-account`: тело `{"accountId": <int>, "product": "<строка>"}`, нужен `x-xsrf-token`. Для веб-приложения JAICP в облаке `product` — `"jaicp"`. Успех — `200` с пустым телом и обновлением cookie `SELECTED_ACCOUNT`; повторный выбор текущего аккаунта возвращает `200` и не меняет активный. — проверено (облако, 2026-12-19)
- Неверный `product` или недоступный аккаунт: `403` с `accountsadmin.user.access.forbidden`, сессия остаётся на прежнем аккаунте. — проверено (облако, 2026-12-19)
- Переход на **другой** доступный аккаунт (смена `userData.accountId` после `select-account`) на облаке не проверялся: в тестовой учётной записи один аккаунт. On-prem 2026.1/2026.2 и значение `product` на on-prem — требует проверки.

## Переменные среды проекта (editorbe)

- `GET /api/editorbe/accounts/{accountId}/projects/{projectShortName}/envvars` — JSON-массив переменных (не конверт). Элемент: `accountId: int`, `projectId: str` (shortName), `envVarName: str`, `envVarValue: str` (открытым текстом), `creationDate: int` (epoch мс), `updateDate: int` (epoch мс), `lastUserId: str`, `exported: bool`, `published: bool`, `toDelete: bool`. — проверено
- `POST /api/editorbe/accounts/{accountId}/projects/{projectShortName}/envvars/{envVarName}` — создать переменную; тело `{"envVarValue": "<значение>", "isExported": true|false}`. Поле `isExported` включает переменную в архив при экспорте. Поле называется именно `isExported`, другие варианты (`exported`, `includeInExport`, `exportToArchive`) игнорируются. Повторное создание — 400 `editorbe.envvar.env_var_already_exists`. — проверено
- `PUT /api/editorbe/accounts/{accountId}/projects/{projectShortName}/envvars/{envVarName}` — изменить значение; тело `{"envVarValue": "<значение>", "isExported": ...}`. Если `isExported` не передать, платформа сбрасывает флаг в `false`, поэтому клиент сохраняет текущее значение. — проверено
- `DELETE /api/editorbe/accounts/{accountId}/projects/{projectShortName}/envvars/{envVarName}` — помечает переменную `toDelete: true`; из списка она исчезает только после применения изменений. — проверено
- `PUT /api/editorbe/accounts/{accountId}/projects/{projectShortName}/envvars/apply` — применить накопленные изменения: созданные и изменённые переменные получают `published: true`, помеченные к удалению исчезают. Без `apply` изменения не опубликованы. — проверено
- Ошибка валидации тела — 400 `{"error": "BAD_REQUEST"}` без подробностей. — проверено

## Секреты проекта (integrationadapter)

- `GET /api/integrationadapter/v1/accounts/{accountId}/projects/{projectShortName}/secrets` — JSON-массив метаданных секретов: `accountId: int`, `projectId: str` (shortName), `secretName: str`, `creationDate: str` и `updateDate: str` (ISO-8601 с датой и временем, не epoch), `lastUserId: str`; значения не возвращаются. — проверено
- `POST .../secrets/{secretName}` — создать секрет; тело `{"secretValue": "<значение>"}`; ответ `{}`. — проверено
- `PUT .../secrets/{secretName}` — изменить значение (ротация); тело `{"secretValue": "<значение>"}`; ответ `{}`. — проверено
- `DELETE .../secrets/{secretName}` — удалить секрет; ответ `{}`, секрет сразу исчезает из списка. — проверено
- Существуют `GET .../secrets/{projectShortName}/reveal-secrets` и `GET /api/integrationadapter/v1/reveal-secrets-batch` (из веб-клиента), в разведке не вызывались. — требует проверки

## Экспорт и импорт проекта (editorbe)

- `GET /api/editorbe/accounts/{accountId}/projects/{projectShortName}/content/export` — архив zip в теле ответа (`application/octet-stream`). Заголовок `Accept: application/json` (по умолчанию у ядра) даёт 406 `NOT_ACCEPTABLE`; нужен `Accept: */*` или `application/octet-stream`. — проверено
- Архив содержит `descriptor.json` (`contentDirectory`, `environmentVariables`) и каталог `project/` с файлами бота и `nlu.json`. В `environmentVariables` попадают только переменные с `isExported: true`. — проверено
- `POST /api/editorbe/accounts/{accountId}/projects/{projectShortName}/content/import?commit={bool}` — импорт архива, multipart с полем `file`. Ответ 200 `{}`. Переменные среды из `descriptor.json` появляются в проекте с `exported: true`, `published: true`. — проверено

## Git-интеграция

- Создание проекта с внешним репозиторием доступно через публичный `POST /api/v1/projects` (`gitRepository`: `url`, `login`, `password`, `authType`, `justAiKey`; `gitIntegration`). — по спецификации, не проверено  # pragma: allowlist secret
- Веб-список проектов `GET /api/editorbe/accounts/{accountId}/projects` отдаёт поля `projectId` (shortName), `externalRepository`, `gitIntegration`, `branch`, `refType`, `refValue`, `secretKey`. — проверено
- В веб-клиенте есть `integrationadapter`: `GET /api/integrationadapter/v1/accounts/{accountId}/git/repositories?integrationId=...`, `GET .../git/repository/branches?integrationId=...&repositoryUri=...`, `GET .../git/projects?integrationId=...&workspaceId=...`, `GET .../git/workspaces?integrationId=...`, `GET /api/integrationadapter/accounts/{accountId}/git/user-credentials?integrationId=...`, `POST /api/integrationadapter/accounts/{accountId}/git/repository/create?integrationId=...&repositoryName=...&isPrivate=...`, OAuth `GET /api/integrationadapter/v1/accounts/{accountId}/oauth-authentication/github`. — из веб-клиента, не проверено
- `GET /api/integrationadapter/v1/accounts/{accountId}/integrations/by-project?projectShortName=...` возвращает список интеграций проекта; на тестовом проекте — `[]`. — проверено
