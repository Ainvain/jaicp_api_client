# Тестовый чат-виджет: проверенные факты

Проверено на облачном инстансе 2026-12-19 (временные проекты, веб-сессия с
`Product: botadmin` и HTTP-запросы к хосту виджета). Сырые ответы с токенами и
идентификаторами остались вне репозитория. На on-prem 2026.1/2026.2 не
проверялось. Статусы: `проверено`, `требует проверки`.

## Публикация тестового виджета

- `POST /restapi/botconfig/testwidget/{shortName}/publish` — без тела запроса,
  query `forceDeploy=<bool>` и `skipTests=<bool>`; в `{shortName}` передаётся
  short name проекта (как в `editorbe`). — проверено
- Успешный ответ — `200 application/json`, но тело не JSON, а HTML-фрагмент
  `<script src="http(s)://<widget-host>/chatwidget/<token>/justwidget.js" async></script>`
  (длина ~126 байт). Токен в пути содержит `:`; URL скрипта не содержит query и
  fragment. — проверено
- Повторная публикация того же проекта возвращает тот же URL скрипта (токен
  стабилен); `forceDeploy=true/false` и повторная публикация после
  `content.push` дают актуальный код. — проверено
- Тестовый виджет не создаёт основной публичный канал: после публикации
  `ChannelService.list(project.id)` пуст; платформа использует служебный канал
  `TEST_WIDGET`. — проверено
- `skipTests=true` пропускает автотесты, но синтаксис всё равно проверяется;
  `skipTests=false` запускает тесты синхронно. При проходящих или отсутствующих
  тестах — `200` с URL скрипта. — проверено
- Провал автотестов при `skipTests=false` — `500` (`ServerError`) с текстом в
  теле, несмотря на `Content-Type: application/json`: строки вида `test.xml ->`,
  `Error in test-case '<id>' at line <n>: <сообщение>`,
  `FAILED. <k> errors over <n> test cases. ...`, `DEPLOY FAILED.` (формат R4). —
  проверено
- Синтаксическая ошибка — `500` с текстом вида
  `src/main.sc:<line>:<col> <сообщение>` и `DEPLOY FAILED!`; `skipTests=true` от
  неё не спасает. — проверено
- `ApiError.body` ограничено `MAX_BODY_LENGTH = 4096` символов, поэтому `output`
  в ошибках публикации может быть обрезан. — проверено
- Скрипт (`justwidget.js`) содержит `JustWidgetAccountId`, равный `accountId`
  веб-сессии, и `JustWidgetToken`, равный сегменту пути URL; в тестовом режиме
  включены `testMode: true` и `sendStartAlways: true`. — проверено (облако; для
  on-prem требует проверки)

## Расход лицензии

- До и после диалога через тестовый виджет с новым `uid` запрос
  `GET /restapi/billing/accountTariff/{accountId}/wastedState` вернул те же
  числовые счётчики (в том числе `limitsData.uniqueUsers.usedLimit`,
  `optionsData.currentUniqueUsers`, `optionsData.currentChannel`; различий — 0). —
  проверено (облако, 2026-12-19); другие тарифы и on-prem — требует проверки

## Протокол чата (`messaging-api`)

- Базовый адрес чата вычисляется из URL скрипта: часть до
  `/chatwidget/<token>/justwidget.js` (схема, хост и возможный префикс пути);
  в облаке префикса нет. В URL скрипта нет `accountId` — он берётся из текущей
  веб-сессии. — проверено
- Запросы: `GET` (подписка/long polling) и `POST` (отправка) на
  `{widget-base}/messaging-api/{accountId}/chatwidget/{token}/` с query
  `sid=<id сессии>&cid=<id соединения>&uid=<id пользователя>&tms=<epoch-мс>. —
  проверено
- `sid`, `uid`, `cid` — произвольные непустые идентификаторы (в пробе —
  UUID-строки); `sid` задаёт сессию диалога, новый `sid` начинает новую сессию. —
  проверено
- `POST` с заголовком `Content-Type: application/json;charset=UTF-8` и телом
  `{"message": {...}, "JustWidgetRawParams": {"resetSession": false}}` отвечает
  `200 text/plain;charset=UTF-8` с пустым телом. — проверено
- Обычное сообщение: `message = {"textRequest": {"text": "<текст>"}}`. Скрытый
  старт: `message = {"textRequest": {"text": "/start", "hiddenMessage": "true"}}`;
  в истории такой запрос не сохраняется. — проверено
- `GET` отвечает `200 application/json;charset=UTF-8` одним из конвертов:
  `{"state": {...}}`, ответ бота `{"text": {...}}`, `{"empty": {...}}`,
  heartbeat `{"heartbeat": {...}}` после ~30.8–31.0 с простоя,
  `{"history": {...}}` после `historyRequest`. Поля ответа `text`: `text`,
  `timestamp` (epoch-мс), `markup`, `hiddenMessage`, `buttons`, `debugData`,
  `errorStacktrace`, `channelId` и др.; `channelId` совпадает с токеном
  виджета. — проверено
- `stateRequest` (`{"stateRequest": {"isOpen": true}}`) возвращает `state` с
  последними сообщениями; `historyRequest` требует непустой `dateTo` (без него
  платформа отвечает `500` с внутренней ошибкой). В R6 история и состояние не
  входят. — проверено

## Ограничения и безопасность

- Метаданные запроса (`data`) протокол не передаёт: клиент отправляет только
  `message` и `JustWidgetRawParams`. Виджет технически доступен во всех
  проектах, но сценарии, завязанные на `data`, работают некорректно — это
  ограничение применимости сценария, а не ошибка API; для таких сценариев нужен
  тестовый канал. — следствие проверенной формы запросов (облако, 2026-12-19)
- Токен находится в URL/пути и в поле `channelId`; `httpx` на уровне INFO
  логирует полный URL запроса — поднять логгер `httpx` до `WARNING`.
  `model_dump()`/`model_dump_json()` раскрывают значения (включая `channelId` и
  текст сообщений), поэтому дампы и диалоги не логировать. — проверено
- Веб-endpoints `testwidget/*` и `messaging-api` недокументированы; на on-prem
  2026.1/2026.2 не проверялись (возможны отличия хоста/префикса URL скрипта,
  `accountId` и служебных конвертов). — требует проверки
