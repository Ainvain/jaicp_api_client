# Конфигурация, транспорт и авторизация

Справочник по `JaicpConfig`, `HttpTransport`, классам авторизации и
вспомогательным функциям ядра.

### JaicpConfig

Неизменяемая конфигурация ядра: адреса контуров и параметры HTTP. Секретов
не содержит; `proxy` скрыт из `repr`.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `base_url` | `str` | да | базовый URL публичного API и веб-API |
| `web_base_url` | `str \| None` | нет | отдельный URL веб-контура |
| `chat_base_url` | `str \| None` | нет | отдельный хост Chat API |
| `ca_bundle` | `Path \| None` | нет | PEM-файл корпоративного CA |
| `proxy` | `str \| None` | нет | адрес прокси, скрыт из `repr` |
| `connect_timeout` | `float` | нет | таймаут соединения, по умолчанию `10.0` |
| `read_timeout` | `float` | нет | таймаут чтения, по умолчанию `30.0` |
| `write_timeout` | `float` | нет | таймаут записи, по умолчанию `10.0` |
| `pool_timeout` | `float` | нет | таймаут пула соединений, по умолчанию `10.0` |
| `max_retries` | `int` | нет | число повторов временных сбоев, по умолчанию `2` |
| `retry_backoff` | `float` | нет | пауза между повторами, по умолчанию `0.5` |

- `from_env(env=None) -> JaicpConfig` — собрать конфигурацию из переменных
  `JAICP_BASE_URL`, `JAICP_WEB_BASE_URL`, `JAICP_CHAT_BASE_URL`,
  `JAICP_CA_BUNDLE`; `env` подменяет `os.environ`.

### HttpTransport

Асинхронный HTTP-транспорт одного контура: возвращает `httpx.Response` или
разобранный JSON и переводит статусы в ошибки библиотеки.

- `async request(method, path, *, params=None, json=None, files=None,
  headers=None, timeout=None) -> httpx.Response` — выполнить запрос и вернуть
  ответ 2xx.
- `async request_json(method, path, *, params=None, json=None, files=None,
  headers=None, timeout=None) -> Any` — выполнить запрос и разобрать JSON.
- `from_config(config, *, contour="public", auth=None, default_headers=None,
  client=None, sleep=..., sensitive_url_values=()) -> HttpTransport` —
  собрать транспорт для контура `public`, `web` или `chat`.
- `derive(*, base_url, auth=None, default_headers=None,
  sensitive_url_values=(), client=None) -> HttpTransport` — создать
  изолированный транспорт для другого хоста.
- `add_sensitive_url_values(values) -> None` — добавить значения,
  маскируемые в URL логов и ошибок.
- `async aclose() -> None` — закрыть собственный HTTP-клиент; внешний клиент
  не закрывается.
- `timeout_with_read(read_timeout) -> httpx.Timeout` — вернуть таймаут
  запроса с переопределённой фазой чтения.

### Auth

Абстрактный контракт авторизации для транспорта.

- `async ensure_session(client) -> int | None` — подготовить сессию до
  сборки запроса.
- `apply(request) -> None` — добавить заголовки авторизации к запросу.
- `async refresh(client, *, generation) -> bool` — обновить сессию после
  ответа 401; `True` разрешает один повтор запроса.

### BearerAuth

Статичный Bearer-токен публичного контура `/api/v1/*`.

- `async ensure_session(client) -> int | None` — ничего не делает, возвращает
  `None`.
- `apply(request) -> None` — добавить `Authorization: Bearer <token>`.
- Конструктор `BearerAuth(token)` не принимает пустой токен и обрезает
  пробелы и `\r` по краям.

### WebSessionAuth

Веб-сессия: вход по email и паролю, cookie jar и `x-xsrf-token` на
изменяющих методах.

- `is_authenticated` — свойство: есть ли локально активная сессия без
  проверки на сервере.
- `async ensure_session(client) -> int` — ленивый вход и чтение XSRF-токена
  из cookie текущего хоста.
- `apply(request) -> None` — добавить `x-xsrf-token` к `POST`, `PUT`,
  `PATCH`, `DELETE`.
- `async refresh(client, *, generation) -> bool` — перелогиниться после 401,
  если сессию ещё не обновил другой запрос.
- `async logout(client) -> None` — завершить сессию на сервере и очистить
  локальное состояние и cookie хоста.
- Конструктор `WebSessionAuth(email, password, *, login_path=...,
  logout_path=...)` обрезает пробелы по краям email и пароля.

### Secret

Неизменяемая обёртка, скрывающая значение в `repr` и `str`.

- `reveal() -> str | None` — вернуть исходное значение.

### mask_url

`mask_url(url, *, secrets=()) -> str` — замаскировать URL: скрыть userinfo,
query и fragment; значения из `secrets` заменяются на `***` по всему URL,
длинные раньше коротких.

### __version__

Строка версии установленного пакета.
