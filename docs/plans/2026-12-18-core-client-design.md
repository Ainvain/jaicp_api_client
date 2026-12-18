# Дизайн этапа: ядро клиента

- Статус: approved
- Дата: 2026-12-18
- Ревьювер: субагент-ревьювер планов
- Вердикт: approved

## Цель

Минимальный фундамент для доменных сервисов и MCP-сервера: конфигурация, HTTP-транспорт с таймаутами и ретраями, два контура авторизации (Bearer и веб-сессия), иерархия ошибок.

## Границы (что не входит)

- Доменные методы и pydantic-модели API; MCP-сервер; CLI; чтение секретов из файлов.
- OAuth PKCE, хранение сессии на диске, refresh-токены.
- Автoвыбор контура по пути: транспорт создаётся с явным адресом и auth.

## Влияние на публичный API

Новый экспорт в `jaicp_api_client.__all__`: `JaicpConfig`, `HttpTransport`, `Auth`, `BearerAuth`, `WebSessionAuth`, `JaicpError`, `ConfigurationError`, `TransportError`, `ApiError`, `AuthenticationError`, `NotFoundError`, `RateLimitError`, `ServerError`, `ResponseDecodeError`, `mask_url`. Версия не меняется, запись — в `CHANGELOG.md` `[Unreleased]`; README дополняется примером и переменными окружения `JAICP_WEB_BASE_URL`, `JAICP_CHAT_BASE_URL`.

## Варианты и выбор

- **Форма API — транспорт + два auth-объекта без фасадов доменов**: `PublicClient`/`WebClient` появятся на этапах доменов и соберутся из ядра. Отклонены единый `JaicpClient` и фасады-заглушки.
- **Авторизация — два хука транспорта, а не `httpx.Auth`.** `Auth.ensure_session(client)` готовит сессию до сборки запроса (логин ставит cookie в jar), `Auth.apply(request)` ставит заголовки, `Auth.refresh(client, generation)` обновляет сессию после 401. `httpx.Auth.auth_flow` неудобен: логин — отдельный запрос, нужны `asyncio.Lock` и защита от параллельных перелогинов.
- **Ретраи — в `HttpTransport`**: только `GET`, `HEAD`, `OPTIONS`, `PUT`, `DELETE`; только `httpx.TransportError` и статусы 502/503/504; задержка `retry_backoff * 2**attempt`, `sleep` инжектируется, после последней попытки не спит; `POST` не ретраится.

## Модули

```text
src/jaicp_api_client/
  __init__.py        # __all__, NullHandler, __version__
  version.py         # __version__ (без циклических импортов)
  config.py          # JaicpConfig
  errors.py          # JaicpError и наследники, mask_url
  http/auth.py       # Auth, BearerAuth, WebSessionAuth
  http/transport.py  # HttpTransport
  http/__init__.py   # реэкспорт
```

`config` и `errors` не импортируют `http`. Логгер `jaicp_api_client` получает `NullHandler` в `__init__`.

## Интерфейсы

### Конфигурация

```python
@dataclass(frozen=True, slots=True)
class JaicpConfig:
    base_url: str
    web_base_url: str | None = None          # None → base_url
    chat_base_url: str | None = None         # None → чат-контур недоступен
    ca_bundle: Path | None = None
    proxy: str | None = field(default=None, repr=False)  # может содержать user:password
    connect_timeout: float = 10.0
    read_timeout: float = 30.0
    write_timeout: float = 10.0
    pool_timeout: float = 10.0
    max_retries: int = 2
    retry_backoff: float = 0.5

    def __post_init__(self) -> None: ...      # нарушение → ConfigurationError
    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> JaicpConfig: ...
```

Валидация: абсолютные `http(s)`-URL без query, fragment и `userinfo` (для `base_url`, `web_base_url`, `chat_base_url` креды из URL запрещены — `ConfigurationError`, чтобы не попали в `repr`; `proxy` может содержать `user:password` и скрыт из `repr`); таймауты и backoff > 0; `max_retries >= 0`; `ca_bundle` — существующий файл. `from_env` читает `JAICP_BASE_URL`, `JAICP_WEB_BASE_URL`, `JAICP_CHAT_BASE_URL`, `JAICP_CA_BUNDLE`; секреты (`JAICP_TOKEN`, `JAICP_EMAIL`, `JAICP_PASSWORD`) в конфиг не попадают — их читает вызывающий код. Параметра отключения TLS-проверки нет.

### Ошибки

- `JaicpError(Exception)` — база; `ConfigurationError`, `TransportError(message, *, method, url)` с замаскированным `url`, `ResponseDecodeError`.
- `ApiError(message, *, status_code, method, url, body, headers)`; `AuthenticationError` (401/403), `NotFoundError` (404), `RateLimitError` (429, `retry_after: float | None` из числового `Retry-After`), `ServerError` (5xx). Прочие статусы, включая 3xx при `follow_redirects=False`, — `ApiError`.
- `body` (не длиннее 4096 символов) — только атрибут: в `str(exc)` и логи не попадает. `ApiError.url` и `TransportError.url` хранятся уже замаскированными и используются в сообщении.
- Маппинг: `httpx.InvalidURL` и ошибки TLS-конфигурации → `ConfigurationError` без ретраев; сетевые ошибки и таймауты → `TransportError`; неверные учётные данные при логине (401/403) → `AuthenticationError`; сетевой сбой логина → `TransportError`.
- `mask_url(url)`: скрывает userinfo, значения query и fragment; путь не маскируется (токен канала в пути маскирует будущий chat-сервис).

### Авторизация

```python
class Auth(abc.ABC):
    @abc.abstractmethod
    async def ensure_session(self, client: httpx.AsyncClient) -> int | None: ...  # поколение сессии
    @abc.abstractmethod
    def apply(self, request: httpx.Request) -> None: ...
    async def refresh(self, client: httpx.AsyncClient, *, generation: int | None) -> bool:
        """Обновить сессию после 401. True — запрос можно повторить один раз."""
        return False
```

- `BearerAuth(token)`: пустой токен → `ConfigurationError`; `ensure_session` → `None`; `apply` ставит `Authorization: Bearer <token>`; `repr` без токена.
- `WebSessionAuth(email, password, *, login_path=..., logout_path=...)`: пути по умолчанию — из `docs/knowledge/platform.md`; пустые учётные данные → `ConfigurationError`; `repr` без email и пароля.
  - `ensure_session`: под `asyncio.Lock`, если сессии нет — `POST` на `client.base_url.join(login_path)` с JSON `{"email", "password"}` через клиент транспорта (клиент несёт базовый URL и таймауты из конфига, без ретраев); `base_url` клиента обязателен, иначе `ConfigurationError`; cookie остаются в jar клиента; возвращает номер поколения. Ошибка входа маппится по статусу (401/403 → `AuthenticationError`, 404 → `NotFoundError`, 429 → `RateLimitError`, 5xx → `ServerError`, прочее → `ApiError`), сеть → `TransportError`.
  - `apply`: для `POST`/`PUT`/`PATCH`/`DELETE` ставит `x-xsrf-token` из cookie `XSRF-TOKEN`, если она есть. **Имя cookie — гипотеза со статусом «требует проверки»**, в `platform.md` его нет; проверяется E2E-пробой, при расхождении правится код и база знаний.
  - `refresh(generation)`: под `asyncio.Lock`; если текущее поколение уже больше переданного — просто `True` (параллельный 401 не логинится повторно); иначе сбрасывает сессию, логинится и увеличивает поколение. Ошибка входа: 401/403 → `AuthenticationError`, сеть → `TransportError`.
  - `logout(client)`: `POST` на `logout_path` с XSRF, затем очистка локального состояния и cookie только хоста `client.base_url` (на общем клиенте чужие cookie не трогаются).
  - `is_authenticated` — локальный флаг, без запроса на сервер.

### Транспорт

```python
class HttpTransport:
    def __init__(self, *, base_url: str, config: JaicpConfig, auth: Auth | None = None,
                 default_headers: Mapping[str, str] | None = None,
                 client: httpx.AsyncClient | None = None,
                 sleep: Callable[[float], Awaitable[None]] = asyncio.sleep) -> None: ...

    @classmethod
    def from_config(cls, config: JaicpConfig, *, contour: Literal["public", "web", "chat"] = "public",
                    auth: Auth | None = None) -> HttpTransport: ...

    async def request(self, method: str, path: str, *,
                      params: Mapping[str, str | int | bool] | None = None,
                      json: Any = None,  # Any — граница внешнего JSON
                      headers: Mapping[str, str] | None = None,
                      timeout: float | None = None) -> httpx.Response: ...
    async def request_json(self, method: str, path: str, *,
                           params: Mapping[str, str | int | bool] | None = None,
                           json: Any = None, headers: Mapping[str, str] | None = None,
                           timeout: float | None = None) -> Any: ...
    async def aclose(self) -> None: ...
    async def __aenter__(self) -> HttpTransport: ...
    async def __aexit__(self, *exc: object) -> None: ...
```

- Адрес: `base_url` конструктора авторитарнее конфига. `from_config`: `public` → `base_url`, `web` → `web_base_url или base_url`, `chat` → `chat_base_url`, иначе `ConfigurationError`.
- Каждая попытка: `await auth.ensure_session(client)` → `client.build_request(...)` (cookie из jar попадают в запрос после логина) → `auth.apply(request)` → дубликат запроса при повторе. `path` обязателен и начинается с `/`; `method` нормализуется в верхний регистр; `timeout <= 0` → `ConfigurationError`.
- Заголовки: `default_headers` < заголовки запроса; `User-Agent: jaicp-api-client/<версия>`, `Accept: application/json`.
- 401: один раз `await auth.refresh(client, generation=...)`; `True` → новая попытка с пересборкой запроса (в том числе для POST, т.к. 401 не выполнил операцию), это не расходует бюджет ретраев; повторный 401 → `AuthenticationError`.
- `request_json`: 204 или пустое тело 2xx → `None`; невалидный JSON при 2xx → `ResponseDecodeError`.
- Клиент: создаётся с `base_url=base_url`, `timeout=httpx.Timeout(read_timeout, connect=..., write=..., pool=...)`, `verify=str(ca_bundle)` или `True`, `proxy=config.proxy`, `trust_env=True`, `follow_redirects=False`. Переданный снаружи `client` не пересоздаётся (его `verify`/`proxy`/`base_url`/`timeout` не переопределяются) и не закрывается транспортом; для работы auth он обязан иметь `base_url`, совместимый с контуром. Свой клиент закрывается в `aclose`.
- `debug`-лог: метод, замаскированный URL, статус; без тел и заголовков авторизации.

## Тесты

- Unit (`httpx.MockTransport`, `sleep`-заглушка, без сети): `test_config.py` (валидация, `from_env`, `repr` без proxy), `test_errors.py` (статусы, 3xx, `Retry-After`, `mask_url`, `body` не в тексте), `test_auth.py` (Bearer, repr, ленивый логин, один логин при параллельных вызовах, cookie/XSRF после логина и перелогина, один перелогин при параллельных 401, `logout`, `check_path` нет), `test_transport.py` (URL и заголовки, таймауты, ретраи только для идемпотентных/502-504, нет sleep после последней попытки, POST без ретраев, 401-повтор, 204/невалидный JSON, `TransportError`, `verify`/`proxy`, закрытие только своего клиента, маскирование в ошибках и логах).
- E2E (`@pytest.mark.e2e`, пропуск без `JAICP_*`, отдельная тестовая учётная запись, `logout` в `finally`): Bearer на `/api/v1/projects` → 200 и на веб-контуре → 401; `WebSessionAuth`: login, `check-authorized`, `logout`; проверка имени XSRF-cookie.

## Риски

- Детали веб-сессии (имя XSRF-cookie, формат ответа login) до E2E остаются гипотезами с пометкой «требует проверки».
- `PUT`/`DELETE` идемпотентны по HTTP-семантике, но могут иметь побочные эффекты на платформе; при подтверждении сузим ретраи до `GET`/`HEAD`/`OPTIONS`.
- Нижняя граница `httpx>=0.27` уже задана — параметр `proxy` доступен.

## Критерии успеха

- Публичный API импортируется из `jaicp_api_client`, типизирован под mypy strict, задокументирован.
- Unit-тесты покрывают успех, ошибки, ретраи и перелогин без сети; E2E пропускается без переменных окружения.
- `ruff format`, `ruff check`, `mypy`, `pytest -m "not e2e"` зелёные; README, CHANGELOG и база знаний обновлены.
