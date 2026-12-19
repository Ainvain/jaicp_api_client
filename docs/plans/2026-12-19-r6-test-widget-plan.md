# R6. Тестовый чат-виджет: тестовая публикация и диалог — план

- Статус: done
- Дата: 2026-12-19
- Ревизия: 2 (по ревью плана: конверты history/uploadError в T7, лимит 4096 в T5, проверка шаблона chatbot.yaml и tms в T6/T12, scope chat)
- Ревьювер: ревьювер планов (субагент)
- Ревью кода: approved (2026-12-19, отдельный субагент)
- Вердикт: approved (2026-12-19, ревизия 2)
- Ветка: `feat/r6-test-widget` (правки на месте, в корне репозитория)
- Базовая ветка: `main`
- Дизайн: `docs/plans/2026-12-19-r6-test-widget-design.md`
- Команда тестов: `uv run pytest -m "not e2e" -q`

## Цель

Реализовать `WebClient.test_widget` (`TestWidgetService`): `publish` для тестовой
публикации проекта в тестовом чат-виджете с автотестами и без них, `open_chat`
для новой тестовой сессии и `TestWidgetChat` (`start`, `send`, `receive`,
`ask`, `aclose`) для диалога через `messaging-api`. Добавить изолированный
транспорт для хоста виджета, типизированную ошибку таймаута, модели, экспорты,
документацию, базу знаний и E2E. Вне рамок: голосовой виджет, встраивание в
страницу, история/состояние виджета, файлы/TTS/opengraph, передача `data`,
публикация в боевой канал (R4), Chat API (R9), отчёты (R7), аккаунты (R8), MCP
(R10), новые зависимости; версия остаётся `0.0.1`.

## Влияние на публичный API

Новые экспорты `jaicp_api_client`: `TestWidgetService`, `TestWidgetChat`,
`TestWidget`, `TestWidgetMessage`, `TestWidgetTimeoutError`. Аддитивно:
`WebClient.test_widget`, `HttpTransport.derive`, `errors.TestWidgetTimeoutError`,
`validation.validate_test_widget_script_url`, реэкспорты в
`jaicp_api_client.web`. R0–R5 по поведению не переписываются; `DeploySyntaxError`,
`DeployTestsFailedError` и парсеры R4 переиспользуются без изменения контрактов.
Записи — в `[Unreleased]` `CHANGELOG.md`.

## Архитектура (кратко)

- `validation.py` — `validate_test_widget_script_url`: абсолютный `http(s)` URL
  скрипта с путём `/chatwidget/{token}/justwidget.js`.
- `http/transport.py` — `derive(...)`: транспорт с другим `base_url`; при
  `client=None` создаёт отдельный изолированный `httpx.AsyncClient` из
  конфигурации (пустой cookie jar, владеет им), без веб-авторизации и
  `Product: botadmin`; при переданном `client` не владеет им.
- `web/models.py` — `TestWidget` (скрытый `script_url`) и `TestWidgetMessage`
  (скрытые `text`/`error_stacktrace`/`model_extra` в `repr`/`str`).
- `web/test_widget.py` — `TestWidgetService` (`publish`, `open_chat` как
  `@asynccontextmanager`) и `TestWidgetChat` (POST/GET `messaging-api`, дедлайн,
  пропуск служебных конвертов `state`/`empty`/`heartbeat`/`history`/`uploadError`,
  `aclose`/контекст).
- `errors.py`, `web/client.py`, `web/__init__.py`, `__init__.py` — ошибка
  таймаута, привязка сервиса и экспорты.
- Документация — `docs/knowledge/test-widget.md`, `platform.md`,
  `knowledge/README.md`, `README.md`, `CHANGELOG.md`, `roadmap.md`.

## Задачи

### T1. Ошибка таймаута тестового виджета

- Файлы: `src/jaicp_api_client/errors.py`, `tests/unit/test_errors.py`
- Шаги: 1) падающие тесты: `TestWidgetTimeoutError` наследуется от `JaicpError`,
  принимает `message` и keyword-only `timeout`, хранит `exc.timeout`, не
  добавляет таймаут в `str(exc)`/`repr(exc)`; 2) реализация класса рядом с
  `DeployTimeoutError` с русским docstring; без экспорта в корне (экспорт — T9).
- Проверка: `uv run pytest tests/unit/test_errors.py -q`
- Готово, когда: тесты зелёные, прежние ошибки не изменены.
- Коммит: `feat(chat): add test widget timeout error`

### T2. Проверка URL скрипта тестового виджета

- Файлы: `src/jaicp_api_client/validation.py`, `tests/unit/test_validation.py`
- Шаги: 1) падающие тесты `validate_test_widget_script_url`:
  - валидные значения возвращаются как есть:
    `https://widget.example/chatwidget/acct:tok/justwidget.js`,
    `http://widget.example/prefix/chatwidget/token/justwidget.js`;
  - отклоняются с `ConfigurationError` без значения: не-строка, пустая
    строка/пробелы, строка с пробелом/`\n`/`\x00`, относительный URL,
    URL без хоста, `ftp://`, userinfo `user:pass@`, query `?x=1`,
    fragment `#x`, обратный слэш, `%`, путь без
    `/chatwidget/{token}/justwidget.js`, пустой токен, токен `.`/`..`,
    лишние `/` в префиксе/токене, завершающий `/` после `justwidget.js`;
  2) реализация: проверка типа/пробелов/управляющих символов,
  `urlsplit` (`scheme in {"http","https"}`, непустой `netloc` без `@`, нет
  query/fragment), путь начинается с `/`, разбивается на сегменты; последние
  два — `justwidget.js` и непустой токен (без `\`, `%`, `?`, `#`, не `.`/`..`),
  предпоследний перед токеном — `chatwidget`, в префиксе нет пустых сегментов,
  `.`/`..`; вернуть исходную строку.
- Проверка: `uv run pytest tests/unit/test_validation.py -q`
- Готово, когда: тесты зелёные, прежние проверки валидации не изменены.
- Коммит: `feat(chat): validate test widget script url`

### T3. Модели тестового виджета

- Файлы: `src/jaicp_api_client/web/models.py`,
  `tests/unit/test_web_test_widget_models.py`
- Шаги: 1) падающие тесты через `parse_into`:
  - `TestWidget`: разбирает `{"scriptUrl": "https://widget.example/chatwidget/acct:tok/justwidget.js"}`
    в `script_url`; недопустимый/отсутствующий/не-строковый `scriptUrl` →
    `ModelDecodeError` без значения (валидатор поля перехватывает
    `ConfigurationError` и поднимает `ValueError(...) from None`);
    `repr`/`str` не содержат `script_url`/токен;
  - `TestWidgetMessage`: разбирает `text`, `timestamp` epoch-мс
    (`1797680964799` → UTC `datetime`), `markup`, `hiddenMessage`,
    `errorStacktrace`; отсутствие `timestamp`/`markup`/`errorStacktrace` → `None`,
    `timestamp: 0` → `None`; неизвестные поля (`channelId`, `buttons`, `debugData`)
    сохраняются в `model_extra`; не-строковый или отсутствующий `text`,
    `bool`/строка/`nan`/`inf` в `timestamp`, не-`bool` в `hiddenMessage` →
    `ModelDecodeError` без значений; `repr`/`str` не содержат `text`,
    `error_stacktrace`, `model_extra`, `channelId`;
  2) реализация моделей в `web/models.py` с валидаторами
  (`epoch_ms_to_datetime` для `timestamp`, строгий `bool` для
  `hiddenMessage`, переопределённые `__repr__`/`__str__`).
- Проверка: `uv run pytest tests/unit/test_web_test_widget_models.py -q`
- Готово, когда: тесты зелёные, `TestWidgetMessage` не раскрывает содержимое в
  `repr`/`str`.
- Коммит: `feat(chat): add test widget models`

### T4. Изолированный транспорт `HttpTransport.derive`

- Файлы: `src/jaicp_api_client/http/transport.py`, `tests/unit/test_transport.py`
- Шаги: 1) падающие тесты:
  - `derived = parent.derive(base_url="https://widget.example")`: запрос уходит
    на новый хост, `Authorization`/`Cookie` родителя не применяются, заголовки
    по умолчанию только базовые (`User-Agent`/`Accept`, без `Product: botadmin`);
  - при `client=None` создаётся отдельный клиент через `_create_client`
    (в тесте подменить `HttpTransport._create_client`, чтобы вернуть
    `httpx.AsyncClient` с `MockTransport`): у родителя заполнен cookie jar
    (`client.cookies.set("session", "secret")`) и тот же хост — запрос derived
    не содержит `Cookie`/`Product`; ответ derived с `Set-Cookie: widget=1` не
    меняет cookie jar родителя; `await derived.aclose()` закрывает собственный
    клиент; запрос родителя после этого по-прежнему несёт его cookie;
  - при переданном `client` используется он и не закрывается `aclose()`;
  - наследуются и добавляются `sensitive_url_values`: при 404 на
    `/messaging-api/.../chatwidget/tok-1/` в `exc.url`/`str(exc)` нет `tok-1`;
  - невалидный `base_url` → `ConfigurationError`; `auth` по умолчанию `None`,
    при явном `auth` применяется;
  2) реализация `derive`:
  ```python
  def derive(
      self,
      *,
      base_url: str,
      auth: Auth | None = None,
      default_headers: Mapping[str, str] | None = None,
      sensitive_url_values: Sequence[str] = (),
      client: httpx.AsyncClient | None = None,
  ) -> HttpTransport:
  ```
  проверяет `base_url` и возвращает новый `HttpTransport` с `config=self._config`,
  `sleep=self._sleep`, объединёнными `sensitive_url_values`, переданными
  `auth`/`default_headers`/`client`; `client=None` создаёт собственный клиент
  через конструктор (`owns_client=True`), `client` переданный — внешний
  (`owns_client=False`). Конструктор `HttpTransport` не меняет поведение.
- Проверка: `uv run pytest tests/unit/test_transport.py -q`
- Готово, когда: тесты зелёные, все прежние тесты транспорта проходят.
- Коммит: `feat(http): add isolated transport derive`

### T5. Публикация тестового виджета

- Файлы: `src/jaicp_api_client/web/test_widget.py`,
  `tests/unit/test_web_test_widget.py`
- Шаги: 1) падающие тесты через `HttpTransport` + `MockTransport`:
  - `TestWidgetService(transport, AccountResolver(...))`; `publish("demo-project")`
    шлёт `POST /restapi/botconfig/testwidget/demo-project/publish` с query
    `forceDeploy=false`, `skipTests=false`, без тела; принимает
    `skip_tests=True`, `force_deploy=True` (строки `"true"`/`"false"`);
    short name со спецсимволами кодируется `validate_path_segment`; не-строка/
    пустой/пробельный short name и не-`bool` флаги → `ConfigurationError` без
    запроса (в `publish` сначала `isinstance(project_short_name, str)`, иначе
    `validate_path_segment` упадёт `AttributeError`);
  - `200` с телом `<script src="https://widget.example/chatwidget/acct:tok/justwidget.js" async></script>`
    → `TestWidget` с этим `script_url`; `200` без скрипта/с `src` без кавычек →
    `ResponseDecodeError` без сырого тела; найденный недопустимый URL →
    `ModelDecodeError`;
  - `500` с телом
    `"test.xml -> \n\tError in test-case 'fail' at line 1: Missed answer: \n\nFAILED. 1 errors over 1 test cases.\n\nDEPLOY FAILED."`
    → `DeployTestsFailedError` с `test_errors` (файл `test.xml`, case `fail`),
    `output` содержит тело, `str(exc)`/`repr(exc)` его не содержат;
  - `500` с телом `"src/main.sc:1:1 Theme must be specified\nDEPLOY FAILED!"`
    → `DeploySyntaxError` с `issues` (файл `src/main.sc`, строка/колонка 1),
    `output` содержит тело, `str(exc)`/`repr(exc)` его не содержат;
  - `500` с телом `"foo.sc:2:3 not a deploy error"` (нет маркеров R4) →
    `ServerError`; `400`/`404`/сетевая ошибка пробрасываются транспортом;
  - `500` с телом длиннее `MAX_BODY_LENGTH = 4096` и маркером R4 (например,
    `"FAILED. " + "x" * 5000`) → `DeployTestsFailedError` с
    `len(exc.output) == 4096` и разбором по `exc.body` (обрезанному телу), а не
    по полному ответу;
  2) реализация `TestWidgetService.__init__` (поля транспорта, резолвера,
  `chat_transport_factory`, `monotonic`/`sleep`/`timeout` по умолчанию),
  `publish` и внутренний `_raise_publish_error`: маркеры
  `Error in test-case '`/`FAILED.` → `DeployTestsFailedError` с
  `output=exc.body` и `test_errors=parse_deploy_test_errors(exc.body or "")`,
  иначе `DEPLOY FAILED!` → `DeploySyntaxError` с `output=exc.body` и
  `issues=parse_deploy_syntax_issues(exc.body or "")`, иначе исходный
  `ServerError`. Извлечение `src` регулярным выражением
  `<script[^>]*\bsrc="([^"]+)"[^>]*></script>` (как в JS интерфейса).
- Проверка: `uv run pytest tests/unit/test_web_test_widget.py -q`
- Готово, когда: тесты зелёные, ошибки не раскрывают тело/токен, `output`
  ограничен 4096 символами.
- Коммит: `feat(chat): add test widget publish service`

### T6. Открытие сессии и отправка сообщений

- Файлы: `src/jaicp_api_client/web/test_widget.py`,
  `tests/unit/test_web_test_widget.py`
- Шаги: 1) падающие тесты:
  - `open_chat(widget)` — асинхронный контекстный менеджер: принимает
    `TestWidget` и строку URL (валидация; иное → `ConfigurationError` при входе
    в контекст); разрешает `accountId` через `AccountResolver`
    (`check-authorized` при отсутствии явного id); разбирает URL на
    `widget_base` (схема+хост+префикс до `/chatwidget/{token}/justwidget.js`,
    без завершающего `/`) и `token`; вызывает `chat_transport_factory`
    `(widget_base, (token,))` (по умолчанию `transport.derive(base_url=widget_base,
    auth=None, sensitive_url_values=(token,))`); создаёт `TestWidgetChat` с
    UUID-строками `sid`/`uid`/`cid`; при выходе из контекста вызывает
    `aclose()` транспорта чата (проверить через фабрику и через подмену
    `_create_client`, что созданный клиент закрыт; при внешнем клиенте — не
    закрыт); `aclose()` идемпотентен;
  - `TestWidgetChat.start()` шлёт `POST /messaging-api/1001/chatwidget/acct:tok/`
    с query `sid`, `cid`, `uid`, `tms` (целое) и заголовком
    `Content-Type: application/json;charset=UTF-8`, телом
    `{"message": {"textRequest": {"text": "/start", "hiddenMessage": "true"}}, "JustWidgetRawParams": {"resetSession": false}}`;
  - `TestWidgetChat.send("hello")` шлёт `POST` с телом
    `{"message": {"textRequest": {"text": "hello"}}, "JustWidgetRawParams": {"resetSession": false}}`;
    `sid`/`uid`/`cid` одинаковы в нескольких запросах; `tms` обновляется —
    в тесте подменить `time.time` через `monkeypatch` (например, `100.0` →
    `tms=100000`, затем `101.5` → `tms=101500`) и сравнить конкретные
    значения; пустой/пробельный/нестроковый текст → `ConfigurationError` без
    запроса; ответ `200` с пустым телом не разбирается;
  2) реализация `open_chat` (`@asynccontextmanager`), `_parse_widget_script_url`,
  `TestWidgetChat.__init__`, `start`, `send`, `aclose`/`__aenter__`/`__aexit__`,
  общий `_request_message` для POST; `ask`/`receive` ещё не добавляются.
- Проверка: `uv run pytest tests/unit/test_web_test_widget.py -q`
- Готово, когда: тесты зелёные, токен маскируется в ошибках производного
  транспорта.
- Коммит: `feat(chat): add test widget chat session`

### T7. Приём ответов и вопрос-ответ

- Файлы: `src/jaicp_api_client/web/test_widget.py`,
  `tests/unit/test_web_test_widget.py`
- Шаги: 1) падающие тесты:
  - `receive(timeout=...)` валидирует `timeout` (конечное `int|float`, не
    `bool`, `> 0`, `nan`/`inf` и огромный `int` с `OverflowError` →
    `ConfigurationError` без запроса);
  - `GET` на путь чата с query `sid`/`cid`/`uid`/`tms` и заголовком
    `Content-Type: application/json;charset=UTF-8`; читает ответы-конверты:
    все пять служебных ключей — `{"state": {...}}`, `{"empty": {...}}`,
    `{"heartbeat": {...}}`, `{"history": {...}}`, `{"uploadError": {...}}` —
    не считаются ответом бота и пропускаются (после каждого служебного ответа —
    инжектируемая пауза `min(0.25, remaining)` до следующего запроса), затем
    `{"text": {...}}` возвращается как `TestWidgetMessage`; тест с
    последовательностью всех пяти служебных конвертов и `text` проверяет
    порядок запросов и единственный возврат `text`;
  - дедлайн: при фейковых `monotonic`/`sleep`/`timeout` (как в R5) и
    `TimeoutError` от инжектируемого таймаута поднимается
    `TestWidgetTimeoutError(timeout=...)` без лишних запросов; в `GET`
    передаётся `timeout_with_read(remaining + 5.0)` (проверить
    `request.extensions["timeout"]` с сохранением `connect`/`write`/`pool`);
  - ответ не объект, неизвестный конверт `{"unknown": {}}`, `text: null`/
    неверная форма `text` → `ModelDecodeError` без значений; HTTP-ошибки
    (`404`, `500`) и `ModelDecodeError` пробрасываются;
  - `ask("hello", timeout=...)` шлёт `send` и возвращает результат `receive`;
    при неверном `text` или `timeout` не отправляет ни одного запроса;
  2) реализация `_validate_timeout` (общая для `receive`/`ask`, с
  `try: float(timeout) except OverflowError`), `receive`, `ask` (валидирует
  аргументы до `send`), пропуск всех пяти служебных ключей (`state`, `empty`,
  `heartbeat`, `history`, `uploadError`, константа `_NON_MESSAGE_KEYS`) и
  `TimeoutError` → `TestWidgetTimeoutError`.
- Проверка: `uv run pytest tests/unit/test_web_test_widget.py -q`
- Готово, когда: тесты зелёные, реальных ожиданий/сети нет.
- Коммит: `feat(chat): add test widget receive and ask`

### T8. Привязка в `WebClient` и реэкспорт в `web`

- Файлы: `src/jaicp_api_client/web/client.py`,
  `src/jaicp_api_client/web/__init__.py`, `tests/unit/test_web_client.py`
- Шаги: 1) падающие тесты: `WebClient.__init__` и `from_transport` привязывают
  `test_widget: TestWidgetService` с тем же транспортом и резолвером
  (`isinstance`; запрос `publish` через `from_transport` с `MockTransport`
  идёт на тот же транспорт); `TestWidgetService`, `TestWidgetChat`,
  `TestWidget`, `TestWidgetMessage` экспортируются из
  `jaicp_api_client.web`; 2) реализация `self.test_widget =
  TestWidgetService(self._transport, self._account)` и реэкспортов в
  `web/__init__.py`.
- Проверка: `uv run pytest tests/unit/test_web_client.py -q`
- Готово, когда: тесты зелёные, прежние сервисы `WebClient` не изменены.
- Коммит: `feat(chat): bind test widget service to web client`

### T9. Публичные экспорты верхнего уровня

- Файлы: `src/jaicp_api_client/__init__.py`, `tests/unit/test_package.py`
- Шаги: 1) падающие тесты: `TestWidgetService`, `TestWidgetChat`,
  `TestWidget`, `TestWidgetMessage`, `TestWidgetTimeoutError` есть в `__all__`
  и доступны из `jaicp_api_client`; четыре сервис/модельных имени есть в
  `jaicp_api_client.web.__all__`; экспорты R0–R5 не потеряны; 2) импорт и
  добавление имён в корневой `__init__.__all__`.
- Проверка: `uv run pytest tests/unit/test_package.py -q`
- Готово, когда: тесты зелёные, прежние экспорты не потеряны.
- Коммит: `feat(chat): export test widget public api`

### T10. База знаний: test-widget.md, platform.md и индекс

- Файлы: `docs/knowledge/test-widget.md`, `docs/knowledge/platform.md`,
  `docs/knowledge/README.md`
- Шаги: 1) создать `test-widget.md` (≤150 строк) с проверенными фактами:
  - `POST /restapi/botconfig/testwidget/{shortName}/publish` (`forceDeploy`,
    `skipTests`, без тела; `200 application/json` с HTML `<script src=...>`;
    URL скрипта стабилен; публичный канал не создаётся, используется
    `TEST_WIDGET`; `skipTests=true` пропускает тесты, синтаксис всё равно
    проверяется; при `skipTests=false` провал тестов/синтаксиса — `500` с
    текстом R4; `ApiError.body` до 4096 символов);
  - счётчики `GET /restapi/billing/accountTariff/{accountId}/wastedState` до/после
    диалога с новым `uid` не изменились (облако, 2026-12-19; другие тарифы/on-prem
    — требует проверки);
  - протокол `messaging-api`: URL, query `sid`/`cid`/`uid`/`tms`, POST-тело и
    пустой ответ, скрытый `/start`, GET-конверты `state`/`text`/`empty`/
    `heartbeat` (~31 с), `historyRequest` требует `dateTo`, `stateRequest`
    возвращает `state` (не входит в R6);
  - ограничение: метаданные (`data`) не передаются; виджет работает во всех
    проектах, но сценарии, зависящие от `data`, работают некорректно — это
    ограничение применимости, а не ошибка API; для них нужен тестовый канал;
  - токен в URL/`channelId`, `httpx` логирует URL на INFO (поднять до
    `WARNING`), `model_dump()` раскрывает значения; на on-prem 2026.1/2026.2
    не проверялось;
  2) в `platform.md` в разделе «Чат» добавить ссылку на `test-widget.md` без
  дублирования фактов; 3) в `knowledge/README.md` добавить строку
  `test-widget.md` в индекс.
- Проверка: `uv run pre-commit run --all-files`
- Готово, когда: хуки зелёные, нет реальных хостов/токенов/идентификаторов,
  дублирования между `platform.md` и `test-widget.md` нет.
- Коммит: `docs(knowledge): add test widget knowledge base`

### T11. README и CHANGELOG

- Файлы: `README.md`, `CHANGELOG.md`
- Шаги: 1) раздел README «Тестовый чат-виджет» (после «Логи»): пример
  `widget = await web.test_widget.publish("demo-project", skip_tests=False,
  force_deploy=True)`, `async with web.test_widget.open_chat(widget) as chat:`,
  `await chat.start()`, `reply = await chat.receive(timeout=10)`,
  `answer = await chat.ask("hello", timeout=10)` с доступом к `reply.text`;
  особенности: режимы `skip_tests`, типизированные `DeploySyntaxError`/
  `DeployTestsFailedError`, `TestWidgetTimeoutError`, long polling ~31 с,
  cookie веб-сессии изолированы, `script_url`/токен и `model_dump()` не
  логировать, `httpx` на INFO пишет URL с токеном (поднять логгер до WARNING),
  сохранённый URL открывается в текущем аккаунте, не заменяет R4/R9, голосовой
  виджет/история/файлы не входят, endpoints недокументированы/on-prem не
  проверен; 2) явно описать ограничение по `data`: сценарии, завязанные на
  метаданные запроса, через виджет работают некорректно — использовать тестовый
  канал; 3) записи R6 в `[Unreleased]` `CHANGELOG.md`.
- Проверка: `uv run pre-commit run --all-files`
- Готово, когда: хуки зелёные, примеры соответствуют API, секретов нет.
- Коммит: `docs(chat): document test widget usage`

### T12. E2E-сценарии R6

- Файлы: `tests/e2e/test_r6_e2e.py`
- Шаги: 1) хелперы по образцу `tests/e2e/test_r4_e2e.py`/`test_r5_e2e.py`:
  внешний `httpx.AsyncClient`, `WebSessionAuth`, `HttpTransport.from_config(...,
  contour="web", default_headers={"Product": "botadmin"}, client=external_client)`,
  `WebClient.from_transport`, `PublicClient`, временный проект `e2e-r6-` и
  удаление в `finally`, `_require` для `JAICP_BASE_URL`, `JAICP_TOKEN`,
  `JAICP_EMAIL`, `JAICP_PASSWORD`; общий helper `_enable_tests(web, short)`:
  прочитать `/chatbot.yaml` через `content.read_file`, заменить
  `"tests:\n    exclude:\n        - '*.xml'"` на `"tests:\n    exclude: []"`
  (если старого блока нет — `pytest.fail` с сообщением без сырого содержимого),
  записать обратно `write_file(..., force=True)` и проверить чтением; helper
  используется в обоих сценариях с `skipTests=false` и перед падающим тестом;
  2) сценарий с автотестами:
  - записать `/src/main.sc`:
    ```text
    theme: /

        state: Start
            q!: $regex</start>
            a: start-ok

        state: Hello
            q!: $regex<hello>
            a: hello-ok
    ```
    вызвать `_enable_tests(web, short)`; записать проходящий `/test/test.xml`
    `<test><test-case id="ok"><q>hello</q><a text="hello-ok"/></test-case></test>`;
    затем один `content.push` после записи всех файлов;
  - `widget = await web.test_widget.publish(short, skip_tests=False,
    force_deploy=True)`; `script_url` абсолютный, содержит `/chatwidget/` и
    оканчивается `/justwidget.js`; `await public.channels.list(project.id) == []`;
  - `async with web.test_widget.open_chat(widget) as chat:`: `await chat.start()`,
    `reply = await chat.receive(timeout=10.0)`, `assert reply.text == "start-ok"`,
    `answer = await chat.ask("hello", timeout=10.0)`,
    `assert answer.text == "hello-ok"`;
  3) сценарий без автотестов и ошибки (отдельный временный проект с тем же
  `/src/main.sc` и `_enable_tests`):
  - записать падающий `/test/test.xml`
    `<test><test-case id="fail"><q>/start</q><a state="/NoSuchState"/></test-case></test>`,
    `content.push`; `publish(skip_tests=True, force_deploy=True)` проходит,
    `ask("hello", timeout=10.0).text == "hello-ok"`; `publish(skip_tests=False,
    force_deploy=True)` → `DeployTestsFailedError` с непустыми `test_errors`,
    `file` оканчивается `test.xml`, `test_case == "fail"`;
  - записать некорректный `/src/main.sc` (`state: Broken\n    a: @@@ invalid ((('`),
    `content.push`; `publish(skip_tests=True, force_deploy=True)` →
    `DeploySyntaxError` с непустыми `issues`;
  4) отдельный тест проверяет, что после сценариев нет проектов `e2e-r6-`
  (обход списка проектов, как в R4); без переменных окружения тесты
  пропускаются; в assert/сообщениях нет токенов и сырых ответов.
- Проверка: задать переменные окружения `JAICP_*` и выполнить
  `uv run pytest tests/e2e/test_r6_e2e.py -m e2e -q` (полный E2E — в T13).
- Готово, когда: тесты проходят на облаке, временные проекты удалены.
- Коммит: `test(chat): add r6 test widget e2e`

### T13. Финальная проверка и закрытие этапа

- Файлы: `docs/plans/roadmap.md`, `docs/plans/2026-12-19-r6-test-widget-plan.md`
  (правки по замечаниям ревью кода — отдельными коммитами до обновления статуса).
- Шаги: 1) `uv run ruff format --check .`; 2) `uv run ruff check .`; 3)
  `uv run mypy`; 4) `uv run pytest -m "not e2e" -q`; 5) полный E2E
  `uv run pytest tests/e2e -m e2e -q`; 6) `uv run pre-commit run --all-files`;
  7) новое ревью кода отдельным субагентом; 8) после аппрува — статус R6
  «готов» в таблице и разделе `docs/plans/roadmap.md`, статус плана `done`,
  `Ревью кода: approved`.
- Проверка: все команды из шагов 1–6.
- Готово, когда: все проверки зелёные, ревью кода `approved`, план и roadmap
  обновлены.
- Коммит: `docs(plans): mark r6 test widget done` (правки по замечаниям ревью —
  отдельными коммитами `fix(chat): address code review findings`).
