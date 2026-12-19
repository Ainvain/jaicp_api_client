# R5. Логи: поток серверных логов с курсором — дизайн

- Статус: approved
- Дата: 2026-12-19
- Ревьювер: ревьювер планов (субагент)
- Вердикт: approved (2026-12-19, ревизия 2)
- Ревизия: 2 (уточнения по ревью планов: внутренняя задача запроса и `aclose`, семантика дедлайна и пауза после пустой пачки, формат пути ошибки, скрытие/упоминание `log_stream_url`, детали E2E и переноса фактов)
- Уточнение: E2E-сценарий и пороги уточнены планом ревизии 3–4 (`docs/plans/2026-12-19-r5-logs-plan.md`, T10–T11): `idle_timeout=10.0` для повторного чтения, непрочитанные записи первого деплоя допустимы; найденное ограничение отменённого long-poll зафиксировано в `docs/knowledge/logs.md`.
- Ветка: `feat/r5-logs` (правки на месте, в корне репозитория)
- Базовая ветка: `main`

## Цель

Дать клиенту чтение серверных логов проекта через недокументированный веб-API
`/restapi/serverLogs/*`: запуск потока (`watch`) и асинхронный итератор записей с
серверным курсором, таймаутом простоя и закрытием на стороне клиента. Итератор
отдаёт только новые записи в рамках одного потока, штатно завершается, если новых
записей нет дольше `idle_timeout`, а повторный запуск с сохранённым
`logStreamUrl` продолжает с серверного курсора.

## Границы (что не входит)

- Фильтры веб-интерфейса логов (выбор логгеров, уровней, очистка префиксов):
  endpoint их не поддерживает в описанном виде; клиент отдаёт записи как есть.
- Устаревший `GET /api/editorbe/.../server-logs` (зависит от Graylog и может
  отвечать 500) — не используется.
- Закрытие потока на сервере: API закрытия отсутствует (проверено); закрытие —
  только на стороне клиента (остановка опроса и отмена активного запроса).
- Локальное хранение курсора в файле/БД: курсор хранится на сервере; вызывающий
  код сам сохраняет `logStreamUrl`, если хочет продолжить позже.
- Отчёты (R6), выбор аккаунта (R7), Chat API (R8), MCP (R9).
- Новые runtime-зависимости и новые классы ошибок; версия остаётся `0.0.1`.

## Проверенные факты

Проверено на облачном тестовом инстансе 2026-12-19 веб-сессией (`WebClient`,
заголовок `Product: botadmin`) на временных проектах; сырые ответы с
идентификаторами и токенами остались вне репозитория.

### Запуск потока (`watch`)

- `GET /restapi/serverLogs/watch?projectId={shortName}` → `200 application/json`,
  объект с полями `logStreamUrl`, `botId`, `clientId`, `emptyClient`. — проверено
- `logStreamUrl` — относительный путь вида
  `/restapi/serverLogs/v2/{accountId}:{streamId}` (не абсолютный URL; без query). — проверено
- `botId` и `clientId` — строка или `null`; `emptyClient` — логическое значение. — проверено
- Каждый вызов `watch` возвращает новый `logStreamUrl` (новый `streamId`). Для
  несуществующего `projectId` платформа всё равно отвечает `200` с новым
  `logStreamUrl` и `botId: null`, `clientId: null` — валидации проекта на этом
  шаге нет. — проверено
- Bearer на `/restapi/*` не подходит (401 по `docs/knowledge/platform.md`);
  используется веб-сессия. — проверено

### Чтение потока

- `GET {logStreamUrl}` без параметров → `200 application/json`:
  `{"commonLogs": [...], "newRuntimeLogs": [...]}`. Элемент обоих списков —
  `{"timestamp": "<ISO-8601 UTC, например YYYY-MM-DDTHH:MM:SS.sssZ>", "message": "..."}`. — проверено
- `commonLogs` содержит строки botserver и сообщения `log()` из ES5-скрипта
  (`script:`); `newRuntimeLogs` содержит строки рантайма `external-js`, в том
  числе `log()` из `scriptEs6` (наблюдались оба списка с одинаковой формой
  элементов; `newRuntimeLogs` часто пустой). — проверено
- Поток работает как long polling: при наличии новых записей ответ приходит,
  когда они появляются (в пробах ~1.5–4 с); если записей нет, сервер держит
  запрос около 30 с и отвечает `200` с пустыми списками
  `{"commonLogs":[],"newRuntimeLogs":[]}` (в пробе ~30.3 с). — проверено
- Стрим может «залипнуть» без данных дольше серверного окна; API закрытия стрима
  отсутствует, поэтому таймаут нужен на стороне клиента
  (`docs/knowledge/platform.md`). — проверено
- Недействительный/чужой `streamId` отвечает `403` с телом `{"error": null}`
  (существующий транспорт R0 маппит 403 в `AuthenticationError`). — проверено
- Сырые `message` могут содержать токены и служебные идентификаторы (например,
  токены каналов/классификатора в строках запросов botserver), поэтому записи
  логов считаются чувствительными данными. Встроенная обфускация платформы
  маскирует фразы клиента/бота по правилам проекта, но не делает произвольные
  серверные строки безопасными для логирования. — проверено

### Курсор и повторный запуск

- Курсор хранится на сервере для каждого `streamId`: повторный `GET` по тому же
  `logStreamUrl` отдаёт только записи после предыдущего ответа, без повторов. — проверено
- Тот же `logStreamUrl` продолжает работу после выхода/повторного входа в
  веб-сессию (новый вход, тот же путь): курсор не привязан к cookie-сессии. — проверено
- Новый `watch` создаёт новый поток, первый опрос которого отдаёт записи с начала
  доступного серверу буфера, включая возникшие до `watch`; поэтому новый `watch`
  может повторно вернуть старые записи. Продолжение без повторов — только через
  сохранённый `logStreamUrl`. — проверено
- `content.push` с уникальным сообщением коммита и последующий деплой дают в
  `commonLogs` строки запроса botserver с этим сообщением (`revisionComment`). — проверено
- Остановка итератора посреди уже полученной пачки теряет необработанные записи
  этой пачки: сервер уже сдвинул курсор на весь отданный ответ. — следствие
  проверенного поведения курсора; фиксируется в документации.

## Варианты и выбор

1. **Явные `watch()` + `iter_logs(stream, idle_timeout)` против одного
   `stream_logs(project)`.** Выбраны явные `watch()` и `iter_logs()`: `watch()`
   создаёт поток и возвращает `ServerLogStream` с `log_stream_url`, а
   `iter_logs(stream)` принимает этот объект или сохранённую строку URL и
   продолжает с серверного курсора. Одноходовый `stream_logs(project)` каждый
   раз делал бы новый `watch` и терял курсор, поэтому он не добавляется (YAGNI).
2. **Поведение при простое.** По решению пользователя итератор штатно завершается
   (`StopAsyncIteration`) по истечении `idle_timeout`; отдельная ошибка
   таймаута для логов не вводится. Отсутствие новых записей — не ошибка.
3. **Механизм таймаута простоя.** Выбран `asyncio.timeout(remaining)` вокруг
   одного long-poll запроса в паре с `HttpTransport.timeout_with_read(remaining + 5.0)`:
   event-loop таймаут срабатывает раньше HTTP read-таймаута и отменяет запрос;
   расчёт на то, что httpx при отмене закрывает соединение (это поведение httpx,
   а не проверенный факт платформы; если соединение доживёт до серверного окна
   ~30 с, контракт клиента не нарушается). Транспорт не ретраит отменённый
   запрос, HTTP read-таймаут не конфликтует с серверным ожиданием ~30 с, а
   `connect`/`write`/`pool` остаются из `JaicpConfig`. Альтернатива —
   полагаться на `httpx.ReadTimeout` — отклонена: транспорт ретраит
   идемпотентные GET и заворачивает таймаут в `TransportError`, из-за чего
   простой не отличить от сетевой ошибки без изменения поведения R0.
   После пустого `200`-ответа итератор делает короткую инжектируемую паузу
   (`min(1.0, remaining)`), чтобы быстрые пустые ответы сервера не давали
   холостой цикл запросов до дедлайна.
4. **Форма записей.** Оба списка (`commonLogs`, `newRuntimeLogs`) разбираются в
   одну модель `ServerLogEntry` (`timestamp`, `message`); итератор отдаёт
   записи обоих списков (сначала `commonLogs`, затем `newRuntimeLogs` в порядке
   сервера внутри пачки). Игнорировать `newRuntimeLogs` нельзя — это логи
   ES6-рантайма.
5. **Проверка `logStreamUrl`.** Строгий относительный путь с префиксом
   `/restapi/serverLogs/v2/` и одним сегментом `{accountId}:{streamId}`:
   защищает от запроса произвольного URL/хоста, если ответ платформы
   подменён/изменён. Некорректный путь в ответе `watch` → `ModelDecodeError`
   без значения; в аргументе `iter_logs` → `ConfigurationError`.
6. **Клиентское закрытие.** Итератор — явный класс `ServerLogIterator` с
   `__aiter__`/`__anext__`/`aclose` и контекстным менеджером (`async with`), а не
   голый async generator: так закрытие идемпотентно, отменяет активный
   long-poll запрос и явно документируется как клиентское (серверного закрытия
   нет).

## Влияние на публичный API

- Новые экспорты `jaicp_api_client`: `ServerLogsService`, `ServerLogIterator`,
  `ServerLogStream`, `ServerLogEntry`.
- `WebClient` получает `logs: ServerLogsService` (транспорт веб-контура; без
  `AccountResolver` — путь `watch` не содержит `accountId`).
- Реэкспорты: сервис, итератор, модели `ServerLogStream`/`ServerLogEntry` — в
  `jaicp_api_client.web` (`web/__init__.py`); все перечисленные имена — в
  корневом `jaicp_api_client.__init__`. Внутренняя модель `ServerLogBatch`
  (разбор ответа потока) не входит ни в `web.__all__`, ни в корневой `__all__`.
- `validation.py`: новая `validate_log_stream_path`.
- `HttpTransport` не изменяется: используется существующий `timeout_with_read`
  из R4 и отмена запроса средствами `asyncio.timeout`.
- Изменения аддитивные; R0–R4 по поведению не переписываются. Новых зависимостей
  и ошибок нет; версия остаётся `0.0.1`, записи — в `[Unreleased]`
  `CHANGELOG.md`.

## Архитектура

```text
src/jaicp_api_client/
    validation.py           # + validate_log_stream_path
    web/
        models.py           # + ServerLogStream, ServerLogEntry, ServerLogBatch
        logs.py             # ServerLogsService, ServerLogIterator
        __init__.py         # + реэкспорт R5
        client.py           # + self.logs
    __init__.py             # + публичные экспорты R5
tests/
    unit/test_web_log_models.py (или общий test_web_logs.py), test_validation.py,
    test_web_client.py, test_package.py
    e2e/test_r5_e2e.py
README.md                   # раздел «Логи»
CHANGELOG.md
docs/
    knowledge/logs.md       # проверенные факты R5
    knowledge/platform.md   # ссылка на logs.md в разделе «Логи»
    knowledge/README.md     # + строка индекса
    plans/roadmap.md        # статус R5
```

`WebClient._bind_services` создаёт `ServerLogsService(self._transport)`;
итератор получает транспорт, проверенный путь потока и часы. `watch()` использует
query `projectId` и `parse_into(ServerLogStream, ...)`; `iter_logs()` валидирует
аргументы синхронно и возвращает `ServerLogIterator`; итератор опрашивает путь
потока и разбирает `ServerLogBatch`.

## Интерфейсы

### Модели (веб-контур)

```python
class ServerLogEntry(ApiModel):
    timestamp: datetime   # UTC; ISO-строка платформы, naive -> UTC, aware -> UTC
    message: str          # в repr/str не входит

class ServerLogStream(ApiModel):
    log_stream_url: str   # валидируется validate_log_stream_path
    bot_id: str | None = None
    client_id: str | None = None
    empty_client: bool = False

class ServerLogBatch(ApiModel):  # внутренняя модель разбора ответа потока
    common_logs: list[ServerLogEntry] = Field(default_factory=list)
    new_runtime_logs: list[ServerLogEntry] = Field(default_factory=list)
```

- `ServerLogEntry.timestamp`: `field_validator(mode="before")` принимает строку
  ISO (`Z`, смещение или без смещения) или `datetime`; числа/bool/`None`
  отклоняются (чтобы pydantic не трактовал число как unix-время); затем
  aware-значение приводится к UTC (`astimezone(UTC)`), naive получает UTC;
  невалидная строка → ошибка валидации (`ModelDecodeError` без значений).
- `ServerLogEntry.message` обязателен (может быть пустой строкой); неизвестные
  поля сохраняются в `model_extra`. `__repr__` и `__str__` показывают только
  `timestamp` (без `message` и `model_extra`).
- `ServerLogStream`: `log_stream_url` обязателен и проверяется
  `validate_log_stream_path`; валидатор поля перехватывает `ConfigurationError`
  и поднимает `ValueError(...) from None`, чтобы `parse_into` вернул
  `ModelDecodeError` без значения (а не `ConfigurationError` наружу).
  `bot_id`/`client_id` необязательны (`None`), `empty_client` по умолчанию
  `False`. `__repr__` и `__str__` показывают `bot_id` и `empty_client` (без
  `log_stream_url`, `client_id` и `model_extra`).
- `ServerLogBatch`: оба списка необязательны и по умолчанию пустые; элементы
  разбираются как `ServerLogEntry`; ошибка элемента → `ModelDecodeError` с путём
  pydantic-алиаса вида `commonLogs.<i>.<field>` или
  `newRuntimeLogs.<i>.<field>` без значений (списки валидируются моделью
  `ServerLogBatch`, без ручного `parse_list_into`). `__repr__`/`__str__`
  показывают только размеры списков (без сообщений).

### Валидация

```python
def validate_log_stream_path(value: str) -> str:
    """Проверить относительный путь потока логов."""
```

- Принимает только `str`; непустую строку без пробелов по краям; начинающуюся с
  `/restapi/serverLogs/v2/`; остаток — один сегмент `{accountId}:{streamId}`
  (ровно один `:`, обе части непустые).
- Отклоняет: не-строку, абсолютный URL (`http://...`), схему/хост, query `?`,
  fragment `#`, `\`, `%`, пробельные и управляющие символы, лишние `/`,
  сегменты `.`/`..`.
- Возвращает исходную строку. Ошибка → `ConfigurationError` с общим сообщением
  без значения.

### Сервис и итератор

```python
class ServerLogsService:
    def __init__(
        self,
        transport: HttpTransport,
        *,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        timeout: Callable[[float], AbstractAsyncContextManager[None]] = asyncio.timeout,
    ) -> None: ...

    async def watch(self, project_short_name: str) -> ServerLogStream: ...
    def iter_logs(
        self,
        stream: ServerLogStream | str,
        *,
        idle_timeout: float = 60.0,
    ) -> ServerLogIterator: ...

class ServerLogIterator:
    def __aiter__(self) -> ServerLogIterator: ...
    async def __anext__(self) -> ServerLogEntry: ...
    async def aclose(self) -> None: ...
    async def __aenter__(self) -> ServerLogIterator: ...
    async def __aexit__(self, *exc: object) -> None: ...
```

- `watch(project_short_name)`: проверяет непустую не-пробельную строку
  (`ConfigurationError`, до запроса); шлёт `GET /restapi/serverLogs/watch` с
  query `projectId={project_short_name}`; разбирает ответ
  `parse_into(ServerLogStream, ...)`; HTTP-ошибки маппятся транспортом.
- `iter_logs(stream, idle_timeout)`: синхронно проверяет аргументы до запросов:
  `stream` — `ServerLogStream` (повторно проверяется `log_stream_url`) или
  строка пути (та же проверка), иначе `ConfigurationError`; `idle_timeout` —
  конечное число `int|float` (не `bool`), `> 0`, иначе `ConfigurationError`.
  Возвращает `ServerLogIterator`; `monotonic`/`sleep`/`timeout` инжектируются
  в тестах (аналогично `sleep`/`monotonic` в `DeployService`).
- `ServerLogIterator.__anext__`:
  - после `aclose()` — `StopAsyncIteration`;
  - дедлайн `monotonic() + idle_timeout` задаётся в начале ожидания новой пачки
    (первый вызов или момент, когда буфер только что опустел); пока идёт
    ожидание, пустые пачки дедлайн не сдвигают; обработка уже полученных
    записей из буфера дедлайн не запускает и не увеличивает (таймер измеряет
    именно простой ожидания, а не скорость потребителя);
  - пока буфер записей пуст: если `remaining = deadline - monotonic() <= 0` —
    закрывает итератор и поднимает `StopAsyncIteration`; иначе выполняет один
    long-poll запрос `GET {stream_url}` (без параметров) с таймаутом
    `transport.timeout_with_read(remaining + 5.0)` внутри `timeout(remaining)`;
  - запрос выполняется во внутренней задаче `asyncio.Task`, которой владеет
    итератор (`_pending`); это позволяет `aclose()` из другой задачи отменить
    только запрос, не отменяя задачу вызывающего кода;
  - `TimeoutError` от контекстного таймаута (простой истёк) → `aclose()` и
    `StopAsyncIteration`; активный запрос отменяется, соединение закрывается на
    стороне клиента (расчёт на httpx);
  - ответ разбирается `parse_into(ServerLogBatch, ...)`; записи пачки —
    `[*common_logs, *new_runtime_logs]` в порядке сервера; непустая пачка
    кладётся в буфер (дедлайн сбрасывается в `None` до опустошения буфера);
    пустая пачка (сервер вернул пустые списки после ~30 с) продолжает цикл,
    если `remaining > 0`: перед следующим запросом — инжектируемая пауза
    `sleep(min(1.0, remaining))` (защита от холостого цикла при быстрых пустых
    ответах; на проверенном сервере ответ пустой пачки приходит после ~30 с);
  - возвращает следующую запись из буфера.
- `aclose()`: идемпотентно помечает итератор закрытым, очищает буфер, отменяет
  внутреннюю задачу запроса `_pending` (если она активна) и дожидается её
  завершения через `asyncio.gather(..., return_exceptions=True)`; новых запросов
  не делает; серверный поток не закрывается (API нет). `async with` вызывает
  `aclose()` при выходе, в том числе при исключении. При одновременном
  `__anext__`/`aclose` ожидающий `__anext__` завершается `StopAsyncIteration`,
  если итератор закрыт через `aclose`, а не пробрасывает `CancelledError`;
  внешняя отмена задачи вызывающего кода (не через `aclose`) пробрасывает
  `CancelledError`.
- `watch` и `iter_logs` не используют `AccountResolver`; путь потока уже
  содержит `accountId`.

## Ошибки и граничные случаи

- `ConfigurationError` до запросов: `watch` — не-строка, пустой/пробельный
  `project_short_name`; `iter_logs` — не-`ServerLogStream`/не-строка `stream`,
  недопустимый путь `logStreamUrl` (см. `validate_log_stream_path`),
  `idle_timeout` не число/`bool`/`<= 0`/`nan`/`inf`.
- `ModelDecodeError` (без значений в сообщении): ответ `watch` не объект,
  отсутствует/не строка/недопустим `logStreamUrl`, неверные типы
  `botId`/`clientId`/`emptyClient`; ответ потока не объект, `commonLogs`/
  `newRuntimeLogs` не массивы или элемент не соответствует `ServerLogEntry`
  (включая неверный `timestamp`); неверные типы полей.
- HTTP-ошибки: существующие наследники `ApiError` по статусам; недействительный
  `streamId` даёт `403` → `AuthenticationError` (существующее поведение R0);
  `ApiError.body` остаётся атрибутом и не логируется.
- Сетевые ошибки во время опроса (`TransportError`, `ServerError` после ретраев
  транспорта) пробрасываются; таймаут простоя — штатное завершение, не ошибка.
  Общий срок запроса ограничен `asyncio.timeout(remaining)`, поэтому ретраи
  транспорта не продлевают простой дольше `idle_timeout`.
- Таймаут простоя: итератор завершается без исключения и не дольше
  `idle_timeout` от последней полученной пачки/начала итерации; отмена запроса
  закрывает соединение на стороне клиента.
- Закрытие/повторный запуск: `aclose()` идемпотентен; после закрытия
  `__anext__` → `StopAsyncIteration`; повторный `iter_logs` с тем же
  `ServerLogStream`/URL продолжает с серверного курсора; новый `watch` создаёт
  новый поток, первый опрос которого может вернуть уже накопленный буфер
  (включая старые записи); записи, не обработанные из уже полученной пачки при
  закрытии/прерывании, теряются (серверный курсор уже сдвинут) — документируется
  в docstring/README.
- Безопасность данных: `ServerLogEntry.message` может содержать токены и
  персональные данные; `message` не входит в `repr`/`str` модели и не
  логируется библиотекой; `ServerLogStream.log_stream_url`/`client_id` не
  входят в `repr`/`str`; `model_dump()`/`model_dump_json()` раскрывают значения —
  дампы не логировать; в README и `docs/knowledge/logs.md` — предупреждение о
  чувствительности логов. `log_stream_url` содержит идентификатор аккаунта и
  потока и не является секретом, но путь запроса попадает в debug-лог транспорта
  и в `ApiError.url`/`str(ApiError)` (как и пути других API); отдельное
  маскирование `streamId` не вводится, реальные значения не коммитятся в
  публичные документы.
- E2E работает только на временном проекте `e2e-r5-` и удаляет его в `finally`;
  токены и сырые сообщения логов не печатаются.

## Тестирование

Unit (`tests/unit/`, `httpx.MockTransport`, без сети; время и таймаут
инжектируются фейками, реальных ожиданий нет):

- `test_validation.py`: `validate_log_stream_path` — валидный путь
  `/restapi/serverLogs/v2/<account-id>:<stream-id>` возвращается как есть;
  отклоняются не-строка, пустая строка/пробелы, путь без префикса, абсолютный
  URL, `?`, `#`, `\`, `%`, управляющие символы и пробелы, лишние `/`, `.`/`..`,
  отсутствие `:` или пустая часть до/после `:`.
- Модели (`test_web_log_models.py`): `ServerLogStream` разбирает поля и
  сохраняет неизвестные в `model_extra`; недопустимый `logStreamUrl` →
  `ModelDecodeError` без значения (валидатор перехватывает `ConfigurationError`
  и поднимает `ValueError`); `ServerLogEntry` разбирает `Z`/смещение/
  naive-время → UTC, отвергает число/`bool`/невалидную строку без значений,
  `repr`/`str` не содержат `message`; `ServerLogStream` `repr`/`str` не содержат
  `log_stream_url`/`client_id`; `ServerLogBatch` разбирает оба списка, пустые/
  отсутствующие списки → `[]`, неизвестные поля сохраняет, неверные типы →
  `ModelDecodeError` с путём вида `commonLogs.0.message` без значений,
  `repr`/`str` не содержат сообщений.
- `test_web_logs.py` (сервис и итератор): `watch` шлёт `GET
  /restapi/serverLogs/watch` с query `projectId`, кодирует значение, разбирает
  ответ; пустой/пробельный/не-строковый `project_short_name` → ошибка без
  запроса; HTTP-ошибки пробрасываются; `iter_logs` валидирует `stream`/URL/
  `idle_timeout` (`bool`, `0`, отрицательное, `nan`, `inf`, строка) без
  запросов; итератор отдаёт записи `commonLogs`, затем `newRuntimeLogs`,
  несколькими пачками без дублей; пустая пачка продолжает опрос и вызывает
  инжектируемую паузу `min(1.0, remaining)`; дедлайн ожидания не сдвигается
  пустой пачкой, сбрасывается после опустошения буфера (обработка буфера
  дольше `idle_timeout` не завершает итератор до нового ожидания); простой
  (фейковые `monotonic`/`sleep` + `timeout`, поднимающий `TimeoutError`)
  завершает итерацию `StopAsyncIteration` без ошибки; в запрос передаётся
  `timeout_with_read(remaining + 5.0)` с сохранением `connect`/`write`/`pool`
  из конфигурации; `aclose`/`async with` идемпотентны, очищают буфер, отменяют
  внутреннюю задачу активного запроса, не отменяют задачу вызывающего кода и
  после закрытия дают `StopAsyncIteration`; одновременные `__anext__`/`aclose`
  дают `StopAsyncIteration`; внешняя отмена задачи вызывающего кода
  пробрасывает `CancelledError`; `ModelDecodeError`/`TransportError`
  пробрасываются; повторный `iter_logs` с сохранённой строкой URL и с
  `ServerLogStream` работает; невалидный поток не делает запросов.
- `test_web_client.py`: `WebClient.logs` привязан и использует тот же
  транспорт; `test_package.py`: экспорты R5 в корне и `web`, экспорты R0–R4 не
  потеряны.

E2E (`tests/e2e/test_r5_e2e.py`, маркер `e2e`, облако; нужны
`JAICP_BASE_URL`, `JAICP_TOKEN`, `JAICP_EMAIL`, `JAICP_PASSWORD`, опционально
`JAICP_CA_BUNDLE`, `JAICP_WEB_BASE_URL`; отдельная тестовая учётная запись;
временный проект `e2e-r5-` и канал `CHAT_API`, удаление в `finally`, токены и
сырые логи не печатаются):

- Создать проект/канал; `content.push` с уникальным ASCII-маркером и деплой
  (`skip_tests=True, force_deploy=True`); `stream = await web.logs.watch(short)`;
  `log_stream_url` начинается с `/restapi/serverLogs/v2/`; итератор с явным
  `idle_timeout=6.0` собирает записи до штатного завершения по простою; записи
  непусты, `timestamp` в UTC, среди сообщений есть маркер первого деплоя.
- Повторный запуск: сохранить строку `log_stream_url`; второй `content.push` с
  новым маркером и деплой; новый итератор с той же строкой URL и
  `idle_timeout=6.0` собирает пачку до простоя; записи не пересекаются с первой
  пачкой (по `(timestamp, message)`), содержат второй маркер и не содержат
  первый.
- Таймаут простоя: итератор на том же потоке с `idle_timeout=2.0` после
  вычитывания завершается без ошибки; замеренное время завершения меньше 15 с
  (заметно меньше серверного окна удержания ~30 с).
- Новый `watch` возвращает другой `log_stream_url`; при отсутствии переменных
  окружения тесты пропускаются; свой временный проект удаляется в `finally`, и
  отдельно проверяется, что этот проект больше не читается (без глобального
  сканирования чужих `e2e-r5-`).

## Риски

- **Недокументированный `/restapi/serverLogs/*`**: изолирован в
  `web/logs.py`, помечен как нестабильный; проверен на облаке 2026-12-19, на
  on-prem 2026.1/2026.2 не проверялся. Строгая проверка пути `logStreamUrl`
  может потребовать правки, если on-prem изменит формат пути.
- **Изменчивость формы `newRuntimeLogs`**: сейчас наблюдалась та же форма
  `{timestamp, message}`, что у `commonLogs`; модель защитная (`extra="allow"`),
  несоответствие даст `ModelDecodeError` без значений.
- **Залипание потока**: клиентский `idle_timeout` + `asyncio.timeout` отменяют
  зависший запрос и закрывают соединение; серверного закрытия нет.
- **Потеря записей и повторы**: курсор серверный на поток; закрытие посреди
  пачки теряет необработанные записи пачки; новый `watch` может повторить
  накопленный буфер — документируется, для продолжения используется сохранённый
  `logStreamUrl`.
- **Чувствительность логов**: сообщения скрыты из `repr`/`str` и не логируются
  библиотекой, но доступны через `.message` и `model_dump()`; пользователь и CI
  должны хранить выгруженные логи как чувствительные данные.
- **Документация знаний**: факты о логах из `docs/knowledge/platform.md`
  переносятся в новый `docs/knowledge/logs.md` (в `platform.md` остаётся ссылка
  без дублирования), `knowledge/README.md` обновляется в том же PR (строка
  `logs.md` в индексе, `logs.md` убирается из списка «Новые темы»); устаревшие и
  дублирующие пункты не плодятся.

## Критерии успеха

- `WebClient.logs.watch` запускает поток, `iter_logs` отдаёт только новые записи
  в рамках потока, штатно завершается по `idle_timeout` не дольше таймаута и
  закрывается на стороне клиента (`aclose`/`async with`).
- Повторный запуск `iter_logs` с сохранённым `log_stream_url` продолжает с
  серверного курсора без повторов (подтверждено E2E на облаке).
- `ruff format`, `ruff check`, `mypy`, `pytest -m "not e2e"`, E2E и
  `pre-commit` зелёные; README (раздел «Логи»), CHANGELOG,
  `docs/knowledge/logs.md`, `platform.md`, `knowledge/README.md` и статус плана
  обновлены.
