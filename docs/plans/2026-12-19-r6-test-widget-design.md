# R6. Тестовый чат-виджет: тестовая публикация и диалог — дизайн

- Статус: approved
- Дата: 2026-12-19
- Ревьювер: ревьювер планов (субагент)
- Вердикт: approved (2026-12-19, ревизия 2)
- Ревизия: 2 (по ревью планов: изоляция cookie отдельным клиентом, подтверждение расхода лицензии, классификация `500`, уточнения по `httpx`-логам, accountId и валидации)
- Ветка: `feat/r6-test-widget` (правки на месте, в корне репозитория)
- Базовая ветка: `main`

## Цель

Дать клиенту прохождение диалога с ботом через платформенный тестовый чат-виджет
(«Тестировать бота») во время агентской разработки: тестовая публикация проекта
без создания основного канала и без запуска боевого чата, с автотестами и без
них, затем отправка сообщений и получение ответов бота через протокол виджета.

Публичный API — `WebClient.test_widget` (`TestWidgetService`):
- `publish(project_short_name, *, skip_tests=False, force_deploy=False) -> TestWidget`
  — опубликовать код в тестовом виджете и получить URL скрипта виджета;
- `open_chat(widget)` — асинхронный контекстный менеджер
  (`async with web.test_widget.open_chat(widget) as chat:`), открывающий новую
  тестовую сессию (`TestWidgetChat`) для опубликованного виджета или
  сохранённого URL скрипта и закрывающий её транспорт при выходе;
- `TestWidgetChat`: `start()`, `send(text)`, `receive(timeout=...)`,
  `ask(text, timeout=...)` — скрытый `/start`, отправка сообщения, ожидание
  ответа бота и удобный вопрос-ответ.

Ограничение этапа: через тестовый виджет нельзя передать метаданные (`data`
запроса). Виджет технически доступен во всех проектах, но сценарий, завязанный
на `data`, будет работать некорректно — это ограничение применимости сценария,
а не отказ API; оно документируется, но не превращается в проверку проекта или
типизированную ошибку «неподдерживаемый проект».

## Границы (что не входит)

- Голосовой тестовый виджет (`/restapi/botconfig/voicetestwidget/...`) — только
  текстовый чат-виджет.
- Встраивание виджета в веб-страницу, браузерная автоматизация, всплывающие
  окна, темы, загрузка файлов (`fileRequest`/`uploadError`), TTS, opengraph.
- История переписки (`historyRequest`) и сохранение состояния виджета
  (`stateRequest`): для диалога достаточно `textRequest` и потока ответов;
  история и состояние — в этапе Chat API (R9). При необходимости проверенный
  факт о `dateTo` фиксируется в базе знаний.
- Передача метаданных запроса (`data`): протокол тестового виджета их не
  передаёт; для сценариев, зависящих от `data`, используется тестовый канал.
- Публикация в боевой канал (R4), Chat API (R9), отчёты (R7), выбор аккаунта
  (R8), MCP-сервер (R10).
- Новые runtime-зависимости; версия остаётся `0.0.1`, записи — в `[Unreleased]`
  `CHANGELOG.md`.

## Проверенные факты

Проверено на облачном тестовом инстансе 2026-12-19 веб-сессией (`WebClient`,
заголовок `Product: botadmin`) и HTTP-запросами к хосту виджета на временных
проектах; сырые ответы с токенами и идентификаторами остались вне репозитория.

### Публикация тестового виджета

- `POST /restapi/botconfig/testwidget/{projectId}/publish` — без тела запроса,
  query `forceDeploy=<bool>` и `skipTests=<bool>`; в `{projectId}` передаётся
  short name проекта (как в `editorbe`). — проверено
- Успешный ответ — `200`, `Content-Type: application/json`, но тело не JSON, а
  HTML-фрагмент `<script src="http(s)://<widget-host>/chatwidget/<token>/justwidget.js" async></script>`
  (длина ~126 байт). Токен в пути содержит `:`; URL скрипта не содержит query и
  fragment. — проверено
- Повторная публикация того же проекта возвращает тот же URL скрипта (токен
  стабилен); `forceDeploy=true/false` и повторная публикация после
  `content.push` дают актуальный код. — проверено
- Тестовый виджет не создаёт основной публичный канал: после публикации
  `ChannelService.list(project.id)` пуст; платформа использует служебный канал
  `TEST_WIDGET`. — проверено
- Расход лицензии не увеличился: до и после диалога через тестовый виджет с
  новым `uid` запрос `GET /restapi/billing/accountTariff/{accountId}/wastedState`
  вернул те же числовые счётчики (в том числе
  `limitsData.uniqueUsers.usedLimit`, `optionsData.currentUniqueUsers`,
  `optionsData.currentChannel`; различий — 0). — проверено на облаке
  2026-12-19; на других тарифах и on-prem — требует проверки
- `skipTests=true` пропускает автотесты; `skipTests=false` запускает их
  синхронно. При проходящих/отсутствующих тестах — `200` с URL скрипта. — проверено
- Провал автотестов при `skipTests=false` — `500` (транспорт видит `ServerError`)
  с текстом в теле, несмотря на `Content-Type: application/json`: строки вида
  `test.xml ->`, `Error in test-case '<id>' at line <n>: <сообщение>`,
  `FAILED. <k> errors over <n> test cases. ...`, `DEPLOY FAILED.`. Это тот же
  формат, что разбирают парсеры R4. — проверено
- Синтаксическая ошибка — `500` с текстом вида
  `src/main.sc:<line>:<col> <сообщение>` и `DEPLOY FAILED!`; `skipTests=true`
  от синтаксической ошибки не спасает. — проверено
- Скрипт виджета (`justwidget.js`) содержит `JustWidgetAccountId`, равный
  `accountId` веб-сессии, и `JustWidgetToken`, равный сегменту пути URL скрипта;
  в тестовом режиме включены `testMode: true` и `sendStartAlways: true`. —
  проверено на облаке (для on-prem — требует проверки)

### Протокол чата тестового виджета (`messaging-api`)

- Базовый адрес чата вычисляется из URL скрипта: часть до
  `/chatwidget/<token>/justwidget.js` (схема, хост и возможный префикс пути);
  в облаке префикса нет. — проверено
- Запросы: `GET` (подписка/long polling) и `POST` (отправка) на
  `{widget-base}/messaging-api/{accountId}/chatwidget/{token}/` с query
  `sid=<id сессии>&cid=<id соединения>&uid=<id пользователя>&tms=<epoch-мс>`. —
  проверено
- `sid`, `uid`, `cid` — произвольные непустые идентификаторы (в пробе —
  UUID-строки); `sid` задаёт сессию диалога, новый `sid` начинает новую сессию.
  — проверено
- `POST` с заголовком `Content-Type: application/json;charset=UTF-8` и телом
  `{"message": {...}, "JustWidgetRawParams": {"resetSession": false}}` отвечает
  `200 text/plain;charset=UTF-8` с пустым телом. — проверено
- Обычное сообщение: `message = {"textRequest": {"text": "<текст>"}}`. Скрытый
  старт (как в браузерном виджете): `message = {"textRequest": {"text": "/start", "hiddenMessage": "true"}}`;
  в истории такой запрос не сохраняется. — проверено
- `GET` отвечает `200 application/json;charset=UTF-8` одним из конвертов:
  начальный/запрошенный `{"state": {...}}`, ответ бота `{"text": {...}}`,
  пустой ответ `{"empty": {...}}`, heartbeat `{"heartbeat": {...}}` после ~30.8–31.0 с
  простоя, `{"history": {...}}` после `historyRequest`. Поля ответа `text`:
  `text`, `timestamp` (epoch-мс), `markup`, `hiddenMessage`, `buttons`,
  `debugData`, `errorStacktrace`, `channelId` и др.; `channelId` совпадает с
  токеном виджета. — проверено
- `stateRequest` (`{"stateRequest": {"isOpen": true}}`) возвращает `state` с
  последними сообщениями; `historyRequest` требует непустой `dateTo` (без него
  платформа отвечает `500` с внутренней ошибкой). — проверено
- Метаданные запроса (`data`) в протоколе отсутствуют: клиент отправляет только
  `message` и `JustWidgetRawParams`. Сценарии, завязанные на `data`, через
  виджет работают некорректно. — следствие проверенной формы запросов

## Варианты и выбор

1. **Набор API: только публикация, только низкоуровневый чат или сервис с
   диалогом.** Выбран `TestWidgetService` с `publish()` и `open_chat()`, где
   `TestWidgetChat` инкапсулирует протокол `messaging-api` (`start`, `send`,
   `receive`, `ask`). Вариант «только `publish`» не закрывает критерий диалога;
   вариант «один высокоуровневый `run_test(project, messages)`» скрывает
   несколько ответов, таймауты и переиспользование сессии и хуже подходит
   агенту. Низкоуровневые конверты наружу не выставляются (YAGNI).
2. **Транспорт для хоста виджета.** Хост чата берётся из URL скрипта и может
   отличаться от `base_url`/`web_base_url`; `JAICP_CHAT_BASE_URL` для R6 не
   требуется. Выбран новый аддитивный метод
   `HttpTransport.derive(base_url=..., auth=None, default_headers=None,
   sensitive_url_values=(), client=None)`: при `client=None` он создаёт новый
   изолированный `httpx.AsyncClient` из той же `JaicpConfig` (TLS, CA, прокси,
   таймауты) с пустым cookie jar и владеет им (`owns_client=True`; закрывается
   `aclose()`). Запросы к виджету не несут cookie и `Product: botadmin` веб-сессии,
   а `Set-Cookie` виджета не меняют cookie jar веб-сессии даже при совпадении
   хостов. Если `client` передан (тесты/нестандартный транспорт), производный
   транспорт его не закрывает (`owns_client=False`). Авторизация производного
   транспорта по умолчанию отсутствует, токен маскируется в URL. Отклонены:
   переиспользование клиента родителя (`httpx` подмешивает cookie из общего jar
   в каждый запрос и сохраняет `Set-Cookie` в тот же jar), абсолютные URL в
   существующем `request()` (смешивает контуры и тянет веб-авторизацию),
   отдельный клиент без инъекции (не работает с тестовым `MockTransport`).
3. **Ошибки публикации.** Для `skipTests=false` платформа отвечает `500` с
   текстом в формате R4. Выбран переиспользовать существующие
   `DeploySyntaxError`/`DeployTestsFailedError` и парсеры
   `parse_deploy_syntax_issues`/`parse_deploy_test_errors`, но классифицировать
   `500` только по проверенным маркерам формата: провал тестов — наличие
   `Error in test-case '` или `FAILED.` в теле (поднимается
   `DeployTestsFailedError` с `output`, `test_errors`); синтаксическая ошибка —
   наличие `DEPLOY FAILED!` в теле (поднимается `DeploySyntaxError` с `output`,
   `issues`); иной `500` (даже если строка похожа на `file:line:col`) остаётся
   `ServerError`. Тело `ApiError.body` уже ограничено `MAX_BODY_LENGTH = 4096`
   символов, поэтому `output` в этих ошибках может быть обрезан. Это не создаёт
   второй иерархии ошибок и совпадает с режимами R4. Ошибки входа
   `400/401/403/404` и сетевые остаются ошибками транспорта.
4. **Ожидание ответа.** `receive(timeout)` делает `GET` с long polling и
   возвращает первое сообщение `text`, пропуская служебные конверты `state`,
   `empty`, `heartbeat` (и известные неиспользуемые `history`/`uploadError`);
   общий дедлайн `timeout` ограничивает ожидание, по истечении — новая
   `TestWidgetTimeoutError`. `ask(text, timeout)` = `send` + `receive`.
   `start()` отправляет скрытый `/start` явно, без автоматического ожидания:
   иначе сессия зависела бы от наличия ответа на `/start`. Альтернатива —
   итератор сырых конвертов — протекает нестабильный формат платформы наружу.
5. **Сессии и закрытие.** `open_chat()` — асинхронный контекстный менеджер
   (`async with web.test_widget.open_chat(widget) as chat:`) с новыми
   `sid`/`uid`/`cid` (UUID); повторное открытие — новый диалог. При выходе из
   контекста `TestWidgetChat.aclose()` закрывает производный транспорт (если он
   владеет клиентом); у чата также есть идемпотентный `aclose` и
   `__aenter__`/`__aexit__`. Отдельного метода сброса через
   `resetSession`/`stateRequest` в R6 нет.
6. **Ограничение `data`.** Только документация (README и
   `docs/knowledge/test-widget.md`): проверить зависимость сценария от `data`
   автоматически нельзя, а API виджета работает во всех проектах. Для таких
   сценариев рекомендуется тестовый канал, а не typed-ошибка.

## Влияние на публичный API

- Новые экспорты `jaicp_api_client`: `TestWidgetService`, `TestWidgetChat`,
  `TestWidget`, `TestWidgetMessage`, `TestWidgetTimeoutError`.
- `WebClient` получает `test_widget: TestWidgetService` (транспорт веб-контура +
  `AccountResolver`).
- `HttpTransport` получает аддитивный метод `derive(...)`.
- `errors.py`: новая `TestWidgetTimeoutError(JaicpError)` с `timeout`.
- `validation.py`: новая `validate_test_widget_script_url`.
- Реэкспорты: сервис, чат, модели — в `jaicp_api_client.web`; все перечисленные
  имена, включая ошибку, — в корневом `jaicp_api_client.__init__`.
- Изменения аддитивные; поведение R0–R5 не переписывается. Новых зависимостей
  нет; версия остаётся `0.0.1`.

## Архитектура

```text
src/jaicp_api_client/
    errors.py               # + TestWidgetTimeoutError
    validation.py           # + validate_test_widget_script_url
    http/transport.py       # + HttpTransport.derive
    web/
        models.py           # + TestWidget, TestWidgetMessage
        test_widget.py      # TestWidgetService, TestWidgetChat
        client.py           # + self.test_widget
        __init__.py         # + реэкспорт R6
    __init__.py             # + публичные экспорты R6
tests/
    unit/test_validation.py, test_transport.py, test_web_test_widget_models.py,
    test_web_test_widget.py, test_web_client.py, test_package.py
    e2e/test_r6_e2e.py
README.md                   # раздел «Тестовый чат-виджет»
CHANGELOG.md
docs/
    knowledge/test-widget.md # проверенные факты R6
    knowledge/platform.md    # ссылка на test-widget.md в разделе «Чат»
    knowledge/README.md      # + строка индекса
    plans/roadmap.md         # статус R6
```

`WebClient._bind_services` создаёт
`TestWidgetService(self._transport, self._account, ...)`. `publish()` работает
через веб-транспорт (`POST /restapi/botconfig/testwidget/...`, веб-сессия и
`Product: botadmin`). `open_chat()` — асинхронный контекстный менеджер:
разрешает `accountId` через `AccountResolver`, разбирает URL скрипта на
`widget_base` и `token`, создаёт производный транспорт (по умолчанию
`self._transport.derive(base_url=widget_base, auth=None,
sensitive_url_values=(token,))` с новым изолированным HTTP-клиентом; для
тестов/нестандартного транспорта фабрика `chat_transport_factory`
инжектируется в `TestWidgetService`) и отдаёт `TestWidgetChat` с путём
`/messaging-api/{accountId}/chatwidget/{token}/` и сгенерированными ID.
`TestWidgetChat` отправляет POST и опрашивает GET через производный транспорт;
веб-cookie, cookie jar веб-сессии и заголовок `Product: botadmin` на хост
виджета не попадают. При выходе из контекста чат закрывает свой транспорт.
При нестандартном транспорте фабрика `chat_transport_factory` задаётся при
создании `TestWidgetService`; `WebClient`/`WebClient.from_transport`
используют фабрику по умолчанию (новый изолированный клиент из конфигурации).

## Интерфейсы

### Модели (веб-контур)

```python
class TestWidget(ApiModel):
    script_url: str   # абсолютный URL скрипта виджета; скрыт в repr/str

class TestWidgetMessage(ApiModel):
    text: str
    timestamp: datetime | None = None       # epoch-мс -> UTC, 0/None -> None
    markup: str | None = None
    hidden_message: bool = False
    error_stacktrace: str | None = None     # ошибка сценария в testMode
```

- `TestWidget.script_url` проверяется `validate_test_widget_script_url`;
  невалидное значение → `ModelDecodeError` без значения (валидатор поля
  перехватывает `ConfigurationError` и поднимает `ValueError(...) from None`).
  `__repr__`/`__str__` не содержат `script_url` (и токен).
- `TestWidgetMessage.text` обязателен (строка, может быть пустой).
  `timestamp` принимается как epoch-мс (`int|float`, не `bool`) или `None`;
  `epoch_ms_to_datetime` даёт UTC. `hiddenMessage` — только `bool`, иначе
  ошибка валидации; `markup`/`errorStacktrace` — строка или `None`.
  Неизвестные поля (`channelId`, `buttons`, `debugData` и др.) сохраняются в
  `model_extra`. `__repr__`/`__str__` показывают только `timestamp` (без
  `text`, `error_stacktrace`, `model_extra`): сообщения могут содержать
  пользовательские данные, а `channelId` в `model_extra` совпадает с токеном
  виджета; `model_dump()`/`model_dump_json()` раскрывают значения — дампы не
  логировать.

### Валидация

```python
def validate_test_widget_script_url(value: str) -> str:
    """Проверить абсолютный URL скрипта тестового виджета."""
```

- Принимает только `str`; абсолютный `http(s)`-URL без учётных данных, query и
  fragment; пробелы, управляющие символы, `\` и `%` запрещены; путь оканчивается
  на `/chatwidget/{token}/justwidget.js`, где `{token}` — один непустой сегмент
  (не `.`/`..`, без `/`, `\`, `%`, `?`, `#`), перед ним допустим префикс пути
  без пустых сегментов и `.`/`..`. Возвращает исходную строку. Ошибка →
  `ConfigurationError` с общим сообщением без значения.

### Сервис и чат

```python
class TestWidgetService:
    def __init__(
        self,
        transport: HttpTransport,
        account: AccountResolver,
        *,
        chat_transport_factory: Callable[[str, Sequence[str]], HttpTransport] | None = None,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        timeout: Callable[[float], AbstractAsyncContextManager[object]] = asyncio.timeout,
    ) -> None: ...

    async def publish(
        self,
        project_short_name: str,
        *,
        skip_tests: bool = False,
        force_deploy: bool = False,
    ) -> TestWidget: ...

    def open_chat(
        self, widget: TestWidget | str
    ) -> AbstractAsyncContextManager[TestWidgetChat]: ...

class TestWidgetChat:
    async def start(self) -> None: ...
    async def send(self, text: str) -> None: ...
    async def receive(self, *, timeout: float = 60.0) -> TestWidgetMessage: ...
    async def ask(self, text: str, *, timeout: float = 60.0) -> TestWidgetMessage: ...
    async def aclose(self) -> None: ...
    async def __aenter__(self) -> TestWidgetChat: ...
    async def __aexit__(self, *exc: object) -> None: ...
```

- `TestWidgetService.__init__`: `chat_transport_factory` — необязательная
  фабрика `(widget_base, sensitive_url_values) -> HttpTransport` для
  тестов/нестандартного транспорта; по умолчанию используется
  `transport.derive(base_url=widget_base, auth=None,
  sensitive_url_values=sensitive_url_values)` (новый изолированный клиент).
- `TestWidgetService.open_chat`: асинхронный контекстный менеджер
  (`@asynccontextmanager`): открывает чат при входе и вызывает `aclose()` при
  выходе (в том числе по исключению), поэтому собственный HTTP-клиент чата не
  остаётся незакрытым. Использование:
  `async with web.test_widget.open_chat(widget) as chat:`.

- `publish`: `project_short_name` проверяется `validate_path_segment`
  (`ConfigurationError` до запроса); `skip_tests`/`force_deploy` — только
  `bool`, иначе `ConfigurationError`. Шлёт `POST` с query `forceDeploy` и
  `skipTests` (`"true"`/`"false"`), без тела. Извлекает `src` из HTML-фрагмента
  ответа регулярным выражением (как в JS веб-интерфейса); если `src` нет или
  ответ не содержит скрипта → `ResponseDecodeError` без сырого тела; URL
  разбирается в `TestWidget` (`ModelDecodeError` при недопустимом URL). При
  `ServerError` классифицирует `body` только по проверенным маркерам R4:
  наличие `Error in test-case '` или `FAILED.` → `DeployTestsFailedError`
  (`output=body`, `test_errors=parse_deploy_test_errors(body)`); иначе наличие
  `DEPLOY FAILED!` → `DeploySyntaxError` (`output=body`,
  `issues=parse_deploy_syntax_issues(body)`); иной `500` пробрасывается как
  `ServerError` (даже если строка похожа на `file:line:col`). `output`
  ограничен длиной `ApiError.body` (`MAX_BODY_LENGTH = 4096`). `str`/`repr`
  ошибок не содержат тела/токена.
- `open_chat`: принимает `TestWidget` или строку URL (проверяется той же
  валидацией; иное → `ConfigurationError` при входе в контекст). Разрешает
  `accountId` через `AccountResolver` (URL скрипта не содержит `accountId`:
  сохранённый URL открывается в текущем аккаунте веб-сессии; для другого
  аккаунта нужен `WebClient` с явным `account_id`), извлекает `widget_base`
  (схема + хост + префикс до `/chatwidget/{token}/justwidget.js`) и `token`,
  создаёт через `chat_transport_factory` производный транспорт с
  `sensitive_url_values=(token,)` и новый `TestWidgetChat` с UUID-строками
  `sid`/`uid`/`cid`.
- `TestWidgetChat.start`: `POST` с телом
  `{"message": {"textRequest": {"text": "/start", "hiddenMessage": "true"}}, "JustWidgetRawParams": {"resetSession": false}}`.
- `TestWidgetChat.send(text)`: проверяет непустую строку (не пробельную), затем
  `POST` с телом
  `{"message": {"textRequest": {"text": text}}, "JustWidgetRawParams": {"resetSession": false}}`.
  Ответ `200` с пустым телом; тело ответа не разбирается.
- Все запросы чата идут на путь
  `/messaging-api/{accountId}/chatwidget/{token}/` с query `sid`, `cid`, `uid`,
  `tms=<int(time.time()*1000)>` и заголовком
  `Content-Type: application/json;charset=UTF-8`; `sid`/`uid`/`cid` не меняются
  в пределах сессии.
- `TestWidgetChat.receive(timeout)`: при вызове корутины (до первого запроса)
  проверяет конечное `timeout > 0` (`int|float`, не `bool`, `nan`/`inf`
  запрещены, `OverflowError` при переводе в `float` тоже даёт
  `ConfigurationError`, как в R5). Дедлайн `monotonic() + timeout`; в цикле,
  пока `remaining > 0`, шлёт
  `GET` на тот же путь с `timeout_with_read(remaining + 5.0)` внутри
  инжектируемого `timeout(remaining)` (по аналогии с R5). `TimeoutError` →
  `TestWidgetTimeoutError(timeout=timeout)`. Ответ должен быть JSON-объектом:
  - есть ключ `text` → `parse_into(TestWidgetMessage, data["text"])` и возврат;
  - есть один из служебных ключей `state`, `empty`, `heartbeat`, `history`,
    `uploadError` → пропустить и продолжить ожидание (после служебного ответа
    при положительном `remaining` — короткая инжектируемая пауза, чтобы
    быстрые пустые ответы не давали холостой цикл);
  - иначе → `ModelDecodeError` без сырых значений.
  Сетевые ошибки и HTTP-ошибки транспорта пробрасываются; токен в URL
  маскируется производным транспортом.
- `TestWidgetChat.ask(text, timeout)`: при вызове корутины проверяет аргументы
  (`text` непустой/непробельный, `timeout` — как в `receive`) до первого
  запроса, затем `send` + `receive`; возвращает первое сообщение `text`.
- `TestWidgetChat.aclose()`: идемпотентно закрывает производный транспорт
  (`HttpTransport.aclose()`); если транспорт создан с внешним клиентом, клиент
  не закрывается. `__aenter__`/`__aexit__` вызывают `aclose` при выходе.
- `HttpTransport.derive(*, base_url, auth=None, default_headers=None,
  sensitive_url_values=(), client=None)`: валидирует `base_url`, создаёт
  транспорт с тем же `config` и `sleep`, новой авторизацией (по умолчанию без
  auth), заголовками по умолчанию (если не заданы — только базовые
  `User-Agent`/`Accept`, без `Product: botadmin` родителя) и унаследованными +
  новыми `sensitive_url_values`. При `client=None` создаёт новый изолированный
  `httpx.AsyncClient` из `config` (TLS, CA, прокси, таймауты; пустой cookie
  jar; `owns_client=True`, закрывается `aclose()`); при переданном `client`
  использует его как внешний (`owns_client=False`, не закрывает).

## Ошибки и граничные случаи

- `ConfigurationError` до первого запроса (при выполнении корутины): недопустимый
  `project_short_name` в `publish`; не-`bool` `skip_tests`/`force_deploy`;
  недопустимый `widget` в `open_chat`; недопустимый `timeout` в `receive`/`ask`
  (включая `OverflowError` при `float(timeout)`); пустой/пробельный/нестроковый
  `text` в `send`/`ask`; недопустимый `base_url`/аргументы `derive`.
- `ResponseDecodeError`: `200` публикации без распознаваемого `<script src=...>`.
- `ModelDecodeError` (без значений): недопустимый `scriptUrl` в `TestWidget`;
  ответ `receive` не объект, неизвестный конверт, неверная форма `text` или
  полей `TestWidgetMessage` (включая `timestamp`/`hiddenMessage`).
- `DeployTestsFailedError`/`DeploySyntaxError` при `500` публикации только с
  проверенными маркерами (`Error in test-case '`/`FAILED.`; `DEPLOY FAILED!`);
  `ServerError` с оригинальными `status_code`/`body` для прочих `500`;
  `ApiError`/`AuthenticationError`/`NotFoundError` и сетевые `TransportError` —
  как у транспорта. `output` в `DeployError` — из `ApiError.body`, поэтому
  ограничен `MAX_BODY_LENGTH = 4096` символов.
- `TestWidgetTimeoutError`: истёк общий `timeout` ожидания ответа
  (включая случай, когда пришли только служебные конверты).
- Безопасность:
  - `script_url`/токен виджета не входят в `repr`/`str` `TestWidget`;
    производный транспорт маскирует токен в собственных debug-логах,
    `ApiError.url` и текстах ошибок. `httpx` 0.29 на уровне INFO пишет полный
    URL запроса (с токеном) — в README и базе знаний предупреждение поднять
    логгер `httpx` до `WARNING` (как для NLP-токена).
  - Изоляция cookie: производный транспорт создаётся с отдельным
    `httpx.AsyncClient` и пустым cookie jar; cookie веб-сессии и
    `Product: botadmin` не уходят на хост виджета, `Set-Cookie` виджета не
    меняет cookie jar веб-сессии. При явном `client` ответственность за
    изоляцию его cookie jar лежит на вызывающем коде (тесты/нестандартный
    транспорт).
  - `TestWidgetMessage.text`, `error_stacktrace` и `model_extra` (включая
    `channelId`) скрыты из `repr`/`str`, но доступны атрибутами и
    `model_dump()` — дампы и диалоги не логировать. Тело ответа
    публикации/ошибки не включается в `str`/`repr` исключений (`output`,
    `test_errors`, `issues` — только атрибуты).
- Сохранённый URL скрипта не содержит `accountId`: `open_chat` использует
  `accountId` текущей веб-сессии; для URL из другого аккаунта нужен `WebClient`
  с явным `account_id` (актуально для будущего R8).
- Изменения проекта: `publish` запускает тестовую публикацию и может выполнять
  автотесты; E2E работает только на временном проекте `e2e-r6-` и удаляет его в
  `finally`; токены и сырые ответы не печатаются.
- `data`: не передаётся; документируется как ограничение применимости
  сценария, без проверки на стороне клиента.

## Тестирование

Unit (`tests/unit/`, `httpx.MockTransport`, без сети; время/таймаут
инжектируются фейками, реальных ожиданий нет):

- `test_validation.py`: `validate_test_widget_script_url` — валидные `http`/
  `https` URL с токеном с `:` и возможным префиксом пути возвращаются как есть;
  отклоняются не-строка, пустая строка/пробелы, относительный URL, без хоста,
  userinfo, query, fragment, `\`, `%`, управляющие символы, отсутствие
  `/chatwidget/{token}/justwidget.js`, пустой токен, `.`/`..`, лишние `/`,
  пустые сегменты префикса.
- `test_transport.py`: `derive` меняет `base_url`, не применяет auth родителя,
  наследует и добавляет `sensitive_url_values` (токен маскируется в
  ошибках/логах), заголовки по умолчанию без `Product: botadmin`; невалидный
  `base_url` → `ConfigurationError`; при `client=None` создаётся отдельный
  клиент (через подмену фабрики клиента в тесте): у родителя заполнен cookie jar
  и тот же хост — запрос derived не содержит `Cookie` и `Product`, `Set-Cookie`
  ответа не меняет cookie jar родителя, `aclose()` закрывает собственный клиент;
  при переданном `client` он используется и не закрывается (`owns_client=False`).
- `test_web_test_widget_models.py`: `TestWidget` разбирает `scriptUrl`,
  недопустимый URL → `ModelDecodeError` без значения; `repr`/`str` не содержат
  URL/токен. `TestWidgetMessage` разбирает `text`/`timestamp` epoch-мс → UTC
  (`0`/`None` → `None`), `markup`, `hiddenMessage`, `errorStacktrace`,
  сохраняет неизвестные поля в `model_extra`; неверные типы `timestamp`/`text`/
  `hiddenMessage` → `ModelDecodeError`; `repr`/`str` не содержат `text`,
  `error_stacktrace`, `model_extra`, `channelId`.
- `test_web_test_widget.py`: `TestWidgetService.publish` — метод/путь/query
  `forceDeploy`/`skipTests`, кодирование short name, разбор URL из HTML, ошибки
  аргументов без запроса; `200` без скрипта → `ResponseDecodeError`; `500` с
  тестовым выводом → `DeployTestsFailedError` с `test_errors`, `500` с
  синтаксисом → `DeploySyntaxError` с `issues`, прочий `500` (в том числе с
  похожей на синтаксис строкой, но без `DEPLOY FAILED!`) → `ServerError`;
  `open_chat` — контекстный менеджер, `AccountResolver`, URL/префикс хоста,
  маскирование токена, `chat_transport_factory`, `aclose` закрывает собственный
  транспорт и идемпотентен, ошибки невалидного widget; `TestWidgetChat` —
  `start`/`send`/`ask` тела, query `sid`/`cid`/`uid`/`tms`, заголовок,
  стабильность ID, валидация `text`/`timeout` (включая `OverflowError`); `receive`
  пропускает `state`/`empty`/`heartbeat`, возвращает `text`, уважает дедлайн
  (`monotonic`/`sleep`/`timeout` фейки), поднимает `TestWidgetTimeoutError`,
  передаёт `timeout_with_read(remaining + 5.0)`; `ModelDecodeError`/HTTP-ошибки
  пробрасываются; `ask` не отправляет сообщение при неверном `timeout`.
- `test_web_client.py`: `WebClient.test_widget` привязан и использует тот же
  транспорт/резолвер; `test_package.py`: экспорты R6 в корне и `web`, R0–R5 не
  потеряны.

E2E (`tests/e2e/test_r6_e2e.py`, маркер `e2e`, облако; нужны
`JAICP_BASE_URL`, `JAICP_TOKEN`, `JAICP_EMAIL`, `JAICP_PASSWORD`, опционально
`JAICP_CA_BUNDLE`, `JAICP_WEB_BASE_URL`; отдельная тестовая учётная запись;
проекты `e2e-r6-` удаляются в `finally`, токены/сырые ответы не печатаются):

- Подготовить временный проект, записать в `/src/main.sc` сценарий с
  состояниями `Start` (`q!: $regex</start>` → `start-ok`) и `Hello`
  (`q!: $regex<hello>` → `hello-ok`), `content.push`.
- С автотестами: включить `tests.exclude: []`, записать проходящий
  `/test/test.xml` для `hello`, `publish(skip_tests=False, force_deploy=True)`
  → `TestWidget`; проверить URL `script_url`; `async with
  web.test_widget.open_chat(widget) as chat:`; `start()` +
  `receive(timeout=10)` → `start-ok`; `ask("hello", timeout=10)` → `hello-ok`;
  публичные каналы проекта не созданы (`public.channels.list` пуст). — проверено
  на облаке в разведке; сценарий фиксируется E2E
- Без автотестов и ошибки: записать падающий `/test/test.xml`;
  `publish(skip_tests=True, force_deploy=True)` проходит и диалог отвечает;
  `publish(skip_tests=False, force_deploy=True)` → `DeployTestsFailedError` с
  непустыми `test_errors`; записать некорректный `/src/main.sc` и
  `content.push`; `publish(skip_tests=True, ...)` → `DeploySyntaxError` с
  непустыми `issues`.
- Проверить, что после сценариев нет проектов `e2e-r6-`; без переменных
  окружения тесты пропускаются.

## Риски

- **Недокументированные endpoints** `testwidget/publish` и `messaging-api`:
  изолированы в `web/test_widget.py`; проверены на облаке 2026-12-19, на on-prem
  2026.1/2026.2 не проверялись (возможны отличия хоста/префикса URL скрипта,
  accountId и служебных конвертов).
- **500 с текстом вместо JSON** при провале тестов/синтаксисе: классифицируем
  только по проверенным маркерам R4 (`Error in test-case '`/`FAILED.`;
  `DEPLOY FAILED!`); нераспознанный `500` остаётся `ServerError` с телом; при
  изменении формата парсеры могут дать пустые списки, а `output` обрезан
  лимитом `ApiError.body` (4096 символов).
- **Расход лицензии**: на облачном тарифе счётчики
  `/restapi/billing/accountTariff/{accountId}/wastedState` после диалога через
  тестовый виджет не изменились (проверено 2026-12-19); на других тарифах и
  on-prem это требует отдельной проверки. E2E не завязывается на биллинговый
  endpoint.
- **Long polling ~31 с**: `receive` ограничен общим дедлайном и отменяет
  запрос через `asyncio.timeout`; heartbeat/empty не считаются ответом.
- **Секреты/PII**: токен в `script_url`/пути и `channelId` в `model_extra`;
  скрыты из `repr`/`str` и маскируются транспортом (собственные логи и ошибки),
  но `model_dump()` и сами сообщения диалога раскрывают значения; `httpx` на
  INFO логирует полный URL с токеном — документация предупреждает поднять
  логгер `httpx` до `WARNING`. Cookie веб-сессии изолированы отдельным
  клиентом; при явном внешнем `client` изоляция его cookie jar — на вызывающем
  коде.
- **Ограничение `data`**: сценарии, зависящие от метаданных запроса, через
  виджет работают некорректно; документируется, для них — тестовый канал.
- **Ложное ощущение замены публикации**: тестовый виджет не заменяет деплой в
  боевой канал (R4) и Chat API (R9).
- **Документация знаний**: факты R6 фиксируются в `docs/knowledge/test-widget.md`,
  в `platform.md` — ссылка без дублирования, `knowledge/README.md` обновляется
  в том же PR.

## Критерии успеха

- `WebClient.test_widget.publish` публикует проект в тестовом виджете с
  `skip_tests=False` и `skip_tests=True`, возвращает валидный `TestWidget`, не
  создаёт публичный канал; провал тестов и синтаксическая ошибка дают
  `DeployTestsFailedError` и `DeploySyntaxError`.
- `TestWidgetService.open_chat` (контекстный менеджер) + `TestWidgetChat`
  (`start`, `send`, `receive`, `ask`, `aclose`) проходят диалог с ботом через
  `messaging-api` без основного канала; `receive` корректно переживает
  `state`/`empty`/`heartbeat` и завершается `TestWidgetTimeoutError` по
  таймауту; клиент виджета не делит cookie jar с веб-сессией.
- На облачном тестовом проекте подтверждено отсутствие основного канала и
  неизменность счётчиков лицензии после диалога (факт в базе знаний); E2E
  проверяет отсутствие публичных каналов.
- Ограничение по `data` явно задокументировано в README и базе знаний; в
  публичных документах нет реальных хостов, токенов и идентификаторов.
- `ruff format`, `ruff check`, `mypy`, `pytest -m "not e2e"`, E2E и
  `pre-commit` зелёные; README, CHANGELOG, `docs/knowledge/test-widget.md`,
  `platform.md`, `knowledge/README.md` и статус плана обновлены.
