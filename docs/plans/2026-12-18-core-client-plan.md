# План этапа: ядро клиента

- Статус: done
- Дата: 2026-12-18
- Ревьювер: субагент-ревьювер планов
- Вердикт: approved
- Дизайн: `docs/plans/2026-12-18-core-client-design.md`
- Ветка: `feat/core-client` (правки на месте, в корне репозитория)
- Базовая ветка: `main`
- Команда тестов: `uv run pytest -m "not e2e" -q`

## Цель

Реализовать ядро: `JaicpConfig`, иерархию ошибок, `BearerAuth`, `WebSessionAuth`, `HttpTransport` с ретраями и перелогином, публичные экспорты, README/CHANGELOG/базу знаний и E2E-набор. Доменные методы, MCP и CLI вне рамок.

## Архитектура

- `version.py` — `__version__` без циклических импортов.
- `errors.py` — `JaicpError` и наследники, `mask_url`, `api_error_from_response`.
- `config.py` — `JaicpConfig`, `from_env`, валидация URL/таймаутов/CA.
- `http/auth.py` — `Auth`, `BearerAuth`, `WebSessionAuth` (логин, XSRF, refresh, logout).
- `http/transport.py` — `HttpTransport`: URL, заголовки, ретраи, 401-повтор, ошибки, `request_json`.
- Поток: вызов → `auth.ensure_session` → `build_request` → `auth.apply` → send → при 401 `auth.refresh` → пересборка запроса.

---

### T1. Модуль версии

- Файлы: `src/jaicp_api_client/version.py`, `src/jaicp_api_client/__init__.py`, `tests/unit/test_package.py`
- Шаги:
  1) В `tests/unit/test_package.py` добавить тест `test_version_module_matches_package`: `from jaicp_api_client import version` и `assert version.__version__ == __version__`; запуск → падение `ImportError`.
  2) Вынести `__version__` в `version.py` (логика `importlib.metadata` как в текущем `__init__.py`), в `__init__.py` импортировать его.
  3) Проверка.
- Проверка: `uv run pytest tests/unit/test_package.py -q`
- Готово, когда: `2 passed`.
- Коммит: `chore: extract version module`

### T2. Ошибки и mask_url

- Файлы: `src/jaicp_api_client/errors.py`, `tests/unit/test_errors.py`
- Шаги:
  1) Тесты:
     - `mask_url("https://jaicp.example/api?token=secret#frag")` → без `secret` и `frag`, путь сохранён; `mask_url("https://<user>:<password>@jaicp.example/x")` → без учётных данных; URL без query не меняется.
     - `ApiError(..., status_code=400, method="GET", url="https://jaicp.example/x?key=secret", body="raw-body")`: `exc.url` замаскирован, `str(exc)` не содержит `raw-body` и `secret`; `body` обрезается до 4096 символов.
     - `api_error_from_response` для 401/403 → `AuthenticationError`, 404 → `NotFoundError`, 429 → `RateLimitError` с `retry_after` из числового `Retry-After` (`"3"` → `3.0`, `"Wed, 21 Oct 2026 07:28:00 GMT"` → `None`), 500/503 → `ServerError`, 302 → `ApiError`, 400 → `ApiError`; у всех `status_code`, `method`, замаскированный `url`.
     - `TransportError("...", method="GET", url="...?x=1")`: маскирует `url`; `ResponseDecodeError` — наследник `JaicpError`.
  2) Реализация в `errors.py`: `JaicpError`; `ConfigurationError`; `TransportError(message, *, method, url)`; `ResponseDecodeError(message, *, method, url)`; `ApiError(message, *, status_code, method, url, body=None, headers=None)` (маскирует `url`, обрезает `body`, `body` не в `str`); наследники `AuthenticationError`, `NotFoundError`, `RateLimitError(retry_after)` (из `Retry-After`), `ServerError`; `mask_url`; `api_error_from_response(response: httpx.Response, *, method: str) -> ApiError` с русским сообщением `f"HTTP {status} для {method} {masked_url}"`.
- Проверка: `uv run pytest tests/unit/test_errors.py -q`
- Готово, когда: все тесты зелёные.
- Коммит: `feat: add error hierarchy and url masking`

### T3. Конфигурация

- Файлы: `src/jaicp_api_client/config.py`, `tests/unit/test_config.py`
- Шаги:
  1) Тесты: значения по умолчанию; `from_env` читает `JAICP_BASE_URL`, `JAICP_WEB_BASE_URL`, `JAICP_CHAT_BASE_URL`, `JAICP_CA_BUNDLE`; без `JAICP_BASE_URL` → `ConfigurationError`; недопустимые URL (относительный, `ftp://`, с query, fragment, `user:pass@`) → `ConfigurationError` для всех трёх URL-полей; неположительные таймауты/backoff, `max_retries < 0`, несуществующий `ca_bundle` → `ConfigurationError`; `repr` не содержит значения `proxy`; объект неизменяем (`FrozenInstanceError`).
  2) Реализация: `@dataclass(frozen=True, slots=True) class JaicpConfig` по дизайну; `proxy: str | None = field(default=None, repr=False)`; `__post_init__` с валидацией; `from_env(env: Mapping[str, str] | None = None)`.
- Проверка: `uv run pytest tests/unit/test_config.py -q`
- Готово, когда: все тесты зелёные.
- Коммит: `feat: add JaicpConfig with validation and env loader`

### T4. Auth: база и BearerAuth

- Файлы: `src/jaicp_api_client/http/auth.py`, `src/jaicp_api_client/http/__init__.py`, `tests/unit/test_auth.py`
- Шаги:
  1) Тесты: `BearerAuth("")` → `ConfigurationError`; `apply` ставит `Authorization: Bearer <token>`; `ensure_session` возвращает `None`; `refresh` возвращает `False`; `repr` не содержит токена.
  2) Реализация: `Auth(abc.ABC)` с `ensure_session`, `apply`, `refresh` (по умолчанию `False`); `BearerAuth` с `__repr__` без токена; `http/__init__.py` реэкспортирует.
- Проверка: `uv run pytest tests/unit/test_auth.py -q`
- Готово, когда: все тесты зелёные.
- Коммит: `feat(auth): add Auth base and BearerAuth`

### T5. Auth: WebSessionAuth

- Файлы: `src/jaicp_api_client/http/auth.py`, `tests/unit/test_auth.py`
- Шаги:
  1) Тесты (клиент `httpx.AsyncClient(transport=MockTransport, base_url="https://jaicp.example")`):
     - пустые email/password → `ConfigurationError`; `repr` без email и пароля;
     - `ensure_session`: один `POST .../login` с JSON `{"email", "password"}`, возвращает поколение `1`; повторный вызов логина не делает; два параллельных вызова (`asyncio.gather`) — ровно один login; `Set-Cookie: XSRF-TOKEN=abc; Path=/` и сессионная cookie сохраняются в jar; `is_authenticated` до входа `False`, после `True`; клиент без `base_url` → `ConfigurationError`;
     - `apply`: для `POST`/`PUT`/`PATCH`/`DELETE` ставит `x-xsrf-token` из cookie `XSRF-TOKEN`; для `GET` не ставит; без cookie заголовка нет;
     - `refresh`: с актуальным поколением перелогинивается и увеличивает поколение; два параллельных `refresh` с одним устаревшим поколением (`asyncio.gather`) дают ровно один login; с устаревшим поколением после чужого refresh — `True` без login;
     - ошибки логина по статусу: 401/403 → `AuthenticationError`, 404 → `NotFoundError`, 429 → `RateLimitError`, 500 → `ServerError`, 400 → `ApiError`; сетевая ошибка → `TransportError`;
     - `logout`: `POST .../logout` с `x-xsrf-token`, очищает локальное состояние (`is_authenticated` → `False`) и cookie хоста клиента, чужие cookie (другого домена) не трогает.
  2) Реализация: `WebSessionAuth` с `asyncio.Lock`, полями `_generation`, `_session_generation`, `is_authenticated`; логин/логаут на `client.base_url.join(path)`; без `base_url` у клиента → `ConfigurationError`; ошибки статусов через `api_error_from_response`.
- Проверка: `uv run pytest tests/unit/test_auth.py -q`
- Готово, когда: все тесты зелёные.
- Коммит: `feat(auth): add WebSessionAuth with login, refresh and logout`

### T6. Транспорт: запросы, заголовки, JSON

- Файлы: `src/jaicp_api_client/http/transport.py`, `src/jaicp_api_client/http/__init__.py`, `tests/unit/test_transport.py`
- Шаги:
  1) Тесты: `from_config` выбирает `public`/`web`/`chat` (web без переопределения → `base_url`, chat без `chat_base_url` → `ConfigurationError`); явный `base_url` конструктора приоритетнее `config.base_url`; `path` без `/` и `timeout <= 0` → `ConfigurationError`; метод нормализуется в верхний регистр; URL `base_url.rstrip("/") + path`; `default_headers` перекрываются заголовками запроса, есть `User-Agent: jaicp-api-client/<версия>` и `Accept: application/json`; `auth.apply` вызывается; `auth.ensure_session` вызывается до сборки запроса, и cookie, полученная при логине, попадает в первый же запрос; собственный клиент получает `verify`, `proxy`, `base_url`, таймаут из конфига; внешний `client` не закрывается `aclose`; собственный клиент закрывается в `aclose` и через async-контекстный менеджер; `request_json`: 200 с JSON → dict, 204 → `None`, пустое тело 2xx → `None`, невалидный JSON → `ResponseDecodeError`; не-2xx → соответствующая ошибка; `ConfigurationError` для `httpx.InvalidURL`; debug-лог содержит замаскированный URL и не содержит токен из query.
  2) Реализация: `HttpTransport.__init__`, `from_config`, `request`, `request_json`, `aclose`, `__aenter__`/`__aexit__`; создание клиента с `httpx.AsyncClient(base_url=..., timeout=httpx.Timeout(read_timeout, connect=..., write=..., pool=...), verify=..., proxy=config.proxy, trust_env=True, follow_redirects=False)`; логгер `jaicp_api_client.http.transport`.
- Проверка: `uv run pytest tests/unit/test_transport.py -q`
- Готово, когда: все тесты зелёные.
- Коммит: `feat(http): add HttpTransport with request and JSON helpers`

### T7. Транспорт: ретраи и повтор после 401

- Файлы: `src/jaicp_api_client/http/transport.py`, `tests/unit/test_transport.py`
- Шаги:
  1) Тесты (`sleep` — запись задержек в список):
     - всего попыток `max_retries + 1`: при `max_retries=2` три попытки и задержки `[retry_backoff, retry_backoff * 2]`, после последней попытки `sleep` не вызывается; при `max_retries=0` одна попытка, повторов и `sleep` нет;
     - `GET`/`HEAD`/`OPTIONS`/`PUT`/`DELETE` ретраятся на `httpx.ConnectError`/таймаут и на 502/503/504; `POST` не ретраится ни на сетевую ошибку, ни на 503;
     - после исчерпания ретраев сетевая ошибка → `TransportError` с замаскированным URL; 503 → `ServerError`;
     - 401: один раз `auth.refresh(client, generation=...)`, запрос пересобирается (новые cookie и XSRF), повтор успешен; повторный 401 → `AuthenticationError`; повтор после 401 не расходует бюджет ретраев и работает для `POST`.
  2) Реализация: цикл попыток в `HttpTransport.request`, классификация `httpx.TransportError`, пересборка запроса на каждой попытке через `_build_and_send`.
- Проверка: `uv run pytest tests/unit/test_transport.py -q`
- Готово, когда: все тесты зелёные.
- Коммит: `feat(http): add idempotent retries and 401 re-auth`

### T8. Публичные экспорты

- Файлы: `src/jaicp_api_client/__init__.py`, `tests/unit/test_package.py`
- Шаги:
  1) Тест: `__all__` содержит все имена из дизайна, каждое импортируется из `jaicp_api_client`, к логгеру `jaicp_api_client` добавлен `NullHandler`.
  2) Реализация: реэкспорт в `__init__.py`, добавление `NullHandler`.
- Проверка: `uv run pytest tests/unit/test_package.py -q`
- Готово, когда: тест зелёный.
- Коммит: `feat: export core public api`

### T9. Документация этапа

- Файлы: `README.md`, `CHANGELOG.md`, `docs/knowledge/platform.md`
- Шаги:
  1) README: пример создания конфигурации, транспорта и авторизации; переменные `JAICP_BASE_URL`, `JAICP_WEB_BASE_URL`, `JAICP_CHAT_BASE_URL`, `JAICP_TOKEN`, `JAICP_EMAIL`, `JAICP_PASSWORD`, `JAICP_CA_BUNDLE`.
  2) CHANGELOG `[Unreleased] → Added`: ядро клиента и его возможности.
  3) `platform.md`: зафиксировать гипотезы со статусом «требует проверки» — имя cookie `XSRF-TOKEN` и формат ответа login; существующие проверенные факты не переписывать.
- Проверка: `git diff --stat` — изменены только эти три файла; проверки секретов пройдут на коммите (pre-commit `detect-secrets`).
- Готово, когда: три файла обновлены, коммит проходит хуки.
- Коммит: `docs: document core client and record session hypotheses`

### T10. E2E-набор

- Файлы: `tests/e2e/test_core_e2e.py`
- Шаги:
  1) Условия запуска: Bearer-тесты — пропуск без `JAICP_BASE_URL` и `JAICP_TOKEN`; веб-тесты — пропуск без `JAICP_BASE_URL`, `JAICP_EMAIL` и `JAICP_PASSWORD`. Конфигурация — `JaicpConfig.from_env()`, учитывает `JAICP_WEB_BASE_URL` и `JAICP_CA_BUNDLE`. Веб-тесты используют только отдельную тестовую учётную запись (требование из дизайна), `logout` вызывается в `finally`.
  2) Тесты с `@pytest.mark.e2e`:
     - Bearer: `GET /api/v1/projects` → 200 и JSON-ответ;
     - Bearer на `GET /api/accountsadmin/c/authorization/check-authorized` → `AuthenticationError` (401);
     - `WebSessionAuth`: login, `check-authorized` → 200, `logout` в `finally`; проверить наличие cookie `XSRF-TOKEN`.
  3) Проверка без переменных окружения — все тесты skipped, ошибок импорта нет. Если реальный E2E-прогон выполнялся, его вывод о cookie и формате ответа login фиксируется в `docs/knowledge/platform.md` отдельным коммитом `docs(knowledge): update web session facts after e2e`.
- Проверка: `uv run pytest tests/e2e -m e2e -q`
- Готово, когда: без переменных окружения тесты skipped, ошибок импорта нет.
- Коммит: `test: add core client e2e checks`

### T11. Финальная проверка

- Файлы: нет новых; исправления по результатам проверок вносятся в задачи T1–T10 до перехода сюда.
- Шаги: `uv run ruff format .`, `uv run ruff check .`, `uv run mypy`, `uv run pytest -m "not e2e" -q`.
- Проверка: все четыре команды зелёные; обновить статус плана на `done`, коммит `chore: finish core client stage`.
- Готово, когда: вывод четырёх команд приложен в отчёте, план в статусе `done`.

## Отклонения от плана

- `HttpTransport.from_config` получил необязательные `default_headers`, `client`, `sleep` — сверх дизайна, чтобы `from_config` был взаимозаменяем с конструктором и тестируем.
- `pyproject.toml`: отключены `RUF001`–`RUF003` (документация и сообщения на русском) и исключён `docs/` из форматирования ruff (компактные примеры в markdown).
- При ревью кода добавлены: маппинг ошибок TLS/`InvalidURL` в `ConfigurationError`, XSRF-токен берётся из cookie-заголовка собранного запроса (с учётом пути запроса) с запасным значением из jar, `math.isfinite` для `Retry-After`, docstring'и публичных методов, таймауты из конфига в E2E-клиенте.
