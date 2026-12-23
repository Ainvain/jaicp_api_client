# R10. MCP-сервер — план

- Статус: done
- Ревью кода: approved (2026-12-21, независимый субагент)
- Дата: 2026-12-21
- Дизайн: `docs/plans/2026-12-21-r10-mcp-server-design.md` (approved, ревизия 5)
- Ветка: `feat/r10-mcp-server` (правки на месте, в корне репозитория)
- Базовая ветка: `chore/release-prep`
- Команда проверки: `uv run pytest -m "not e2e" -q`
- Предыдущий этап: `docs/plans/2026-12-21-release-prep-plan.md`

## Цель

Реализовать MCP-сервер `mcp_server/` поверх публичного API `jaicp_api_client`:
stdio/streamable-HTTP, сессионный `Runtime`, безопасную сериализацию/ошибки,
рабочий набор инструментов по доменам, extra `mcp>=1.30,<2`, CLI `jaicp-mcp`,
тесты и документацию. Вне рамок: полный адаптер всех методов, аутентификация
HTTP-транспорта, публикация PyPI, изменение публичного API ядра.

## Архитектура

- `mcp_server/config.py` — `MCPSettings.from_env()` (env, секреты, NLP-пара,
  `JAICP_CHAT_UNIFIED`), `repr` без секретов.
- `mcp_server/serialization.py` — `to_jsonable`, `tool_error`,
  `validate_model`/`validate_type`, `mask_sensitive_text`.
- `mcp_server/clients.py` — `ClientFactory`, `DefaultClientFactory`.
- `mcp_server/runtime.py` — сессионный `Runtime`: кэш клиентов под
  `asyncio.Lock`, реестр `stream_id`, чувствительные значения, `aclose`.
- `mcp_server/server.py` — `SafeFastMCP`, `create_server(..., host, port)`,
  lifespan создаёт `Runtime` на сессию, вспомогательный запуск транспорта.
- `mcp_server/cli.py`, `__main__.py`, `__init__.py` — CLI без импорта `mcp`
  на верхнем уровне (`main(argv)` в `cli.py`), понятная ошибка без extra,
  `raise SystemExit`.
- `mcp_server/tools/` — `projects.py`, `channels.py`, `settings.py`, `nlp.py`,
  `deploy.py`, `logs.py`, `reports.py`, `chat.py`, `__init__.py`.
- Тесты — `tests/unit/test_mcp_*.py` с `pytest.importorskip("mcp")` и
  `create_connected_server_and_client_session`.

## Задачи

### Task 0: Ветка и фиксация плана

- Ветка `feat/r10-mcp-server` от `chore/release-prep`.
- Закоммитить этот план: `docs(plans): add r10 mcp server plan`.

### Task 1: Конфигурация и безопасная сериализация

**Файлы:**
- создать `mcp_server/__init__.py`, `mcp_server/config.py`,
  `mcp_server/serialization.py`
- создать `tests/unit/test_mcp_config.py`,
  `tests/unit/test_mcp_serialization.py`

**Тест сначала** (примеры):
```python
import pytest
pytest.importorskip("mcp")

def test_settings_parse_env_and_hide_secrets(monkeypatch):
    monkeypatch.setenv("JAICP_BASE_URL", "https://<host>")
    monkeypatch.setenv("JAICP_TOKEN", "<token>")
    monkeypatch.setenv("JAICP_CHAT_UNIFIED", "yes")
    settings = MCPSettings.from_env()
    assert "<token>" not in repr(settings)
    assert settings.chat_unified == "yes"  # сырое значение, разбор в фабрике

def test_tool_error_hides_url_body_and_last_error():
    exc = ApiError("HTTP 403 для GET https://<host>/restapi/serverLogs/v2/1:2",
                   status_code=403, method="GET", url="https://<host>/restapi/serverLogs/v2/1:2",
                   body="<secret>")
    err = tool_error(exc)
    assert "serverLogs" not in str(err) and "<secret>" not in str(err)
```
Тесты: env/`repr` (секреты не раскрываются), обязательный
`JAICP_BASE_URL`, сырые значения `JAICP_NLP_TOKEN`/`JAICP_NLP_PROJECT`/
`JAICP_CHAT_UNIFIED` сохраняются без проверки в `MCPSettings` (проверка
ленивая — в `DefaultClientFactory.nlp/chat`, см. Task 2/7), `to_jsonable` (Secret → `"<secret>"`, `model_extra`
не выводится, `Channel.custom_data` строка → `"<скрыто>"`, `output`/
`payload`/`error`/`last_error`/`file_url` исключены, даты/Enum), `tool_error`
(`ApiError` без url/body, `DeploySyntaxError` — `issues`,
`DeployTestsFailedError` — `test_errors`, `NlpTrainingError` без `last_error`,
`ConfigurationError` маскируется `mask_sensitive_text`, `ValidationError` без
`input_value`, неожиданное исключение без значений), `validate_model`/
`validate_type` для `list[AnalyticsFilter]`/`list[EntityRecordInput]`.

Run: `uv run pytest tests/unit/test_mcp_config.py tests/unit/test_mcp_serialization.py -q`
→ expect FAIL (модулей нет).

**Реализация:** реализовать `config.py`, `serialization.py` по дизайну;
`mask_sensitive_text`; `OMIT_FIELDS`; `MCPSettings` frozen dataclass хранит
сырые значения env без валидации пары NLP и булева парсера (они проверяются
в `DefaultClientFactory.nlp/chat` при первом вызове); `to_jsonable` не
вызывает `reveal()`.
`mcp_server/__init__.py` без импорта `mcp`.

Run: те же тесты → PASS.

**Коммит:** `feat(mcp): add settings and safe serialization`

---

### Task 2: Клиенты и сессионный Runtime

**Файлы:**
- создать `mcp_server/clients.py`, `mcp_server/runtime.py`
- создать `tests/unit/test_mcp_runtime.py`

**Тест сначала:**
```python
pytest.importorskip("mcp")

async def test_nlp_token_project_mismatch_rejected_before_network():
    settings = make_settings(nlp_token=Secret("<token>"), nlp_project="a")
    factory = DefaultClientFactory(settings.config, settings)
    with pytest.raises(ConfigurationError):
        await factory.nlp_token("b")
```
Контракт `ClientFactory`: `public()`, `web()`, `nlp_token(project)` (возвращает
токен с проверкой пары и проекта до сети), `nlp_client(token)`, `chat()`;
`Runtime` кэширует токен и клиенты под `asyncio.Lock`.
Тесты: кэш `PublicClient`/`WebClient`/`ChatClient`, `nlp_token(project)` + `nlp_client(token)` с парой
`JAICP_NLP_TOKEN`+`JAICP_NLP_PROJECT` и ошибка при несовпадении проекта или
неполной паре (лениво, до сети), получение токена через web `nlp_token.get`,
кэш по `(project, token)`, `chat()` с неверным `JAICP_CHAT_UNIFIED` и без
`JAICP_CHAT_TOKEN`/`JAICP_TOKEN` (ленивые `ConfigurationError`),
`add_sensitive`/`mask`, регистрация секретов, `asyncio.Lock` (параллельные
вызовы создают один клиент), `aclose` закрывает созданные и очищает, `logs`
реестр `stream_id` → stream, потоковый URL не выводится.

Run: `uv run pytest tests/unit/test_mcp_runtime.py -q` → expect FAIL.

**Реализация:** `ClientFactory` (Protocol) с `public/web/nlp_token/nlp_client/chat`;
`DefaultClientFactory` (ленивая проверка env-токенов, `ConfigurationError`);
`Runtime` с кэшами под `asyncio.Lock`, `add_sensitive`, `register_stream`,
`get_stream`, `aclose`. Фейковые клиенты для тестов создаются в тесте.

Run: PASS.

**Коммит:** `feat(mcp): add lazy client factory and session runtime`

---

### Task 3: Сервер, SafeFastMCP, lifespan и CLI

**Файлы:**
- создать `mcp_server/server.py`, `mcp_server/cli.py`,
  `mcp_server/__main__.py`, `mcp_server/tools/__init__.py`
- создать `tests/unit/test_mcp_server.py`

**Тест сначала:**
```python
pytest.importorskip("mcp")

async def test_two_sequential_sessions_get_fresh_runtime():
    server = create_server(settings, factory=fake_factory)
    # две сессии через create_connected_server_and_client_session;
    # после завершения первой фабрика создала новый Runtime для второй,
    # aclose вызван у каждого; общий Runtime не переиспользуется.

def test_cli_without_mcp_extra(tmp_path):
    (tmp_path / "mcp.py").write_text("raise ImportError('No module named mcp')")
    env = {**os.environ, "PYTHONPATH": str(tmp_path)}
    result = subprocess.run([sys.executable, "-m", "mcp_server"],
                            cwd=ROOT, env=env, text=True, capture_output=True)
    assert result.returncode == 2
    assert "mcp" in result.stderr.lower()
```
Тесты: две последовательные/две параллельные сессии (каждая со своим
`Runtime`, `aclose`), `create_server(host/port)` в FastMCP settings,
`SafeFastMCP.call_tool` санитизирует FastMCP ValidationError с секретом и
не ломает безопасный ToolError с похожим текстом, CLI `--help`, ошибка
`JAICP_BASE_URL` код 2, `python -m mcp_server` без extra (stub-модуль),
`list_tools` пока пуст/регистрация вызывается, `import jaicp_api_client`
не содержит `mcp`.

Run: `uv run pytest tests/unit/test_mcp_server.py -q` → expect FAIL.

**Реализация:**
- `SafeFastMCP(FastMCP)` с переопределённым `async call_tool`: вызывает
  `super().call_tool`; ловит `ToolError`, проверяет цепочку
  `__cause__`/`__context__` на `ValidationError`, fallback по тексту
  (`Input should`, `validation error`, `input_value=`), возвращает
  безопасный `ToolError`; безопасные ошибки инструментов не искажает.
- `create_server(settings=None, factory=None, *, host="127.0.0.1",
  port=8000) -> SafeFastMCP`: `FastMCP` с `log_level="WARNING"`,
  `lifespan` создаёт `Runtime` и отдаёт его в `lifespan_context`, на
  выходе `await runtime.aclose()`; фиксирует уровни логгеров `httpx`,
  `httpcore`, `mcp.server.lowlevel.server`, `mcp.server.fastmcp`, `mcp` на
  `WARNING`; вызывает `register_tools(server)` (инструменты
  получают runtime через `ctx`).
- `get_runtime(ctx)` helper в `runtime.py`/`server.py`.
- `cli.py`: argparse, ленивый импорт `mcp_server.server`; при ImportError —
  сообщение в stderr и `return 2`; `main(argv=None)`.
- Stub-модуль для проверки отсутствия extra поднимает
  `ModuleNotFoundError("No module named 'mcp'")` (его перехватывает и CLI, и
  `pytest.importorskip` в pytest 9.2).
- `__main__.py`: `raise SystemExit(main())`; `__init__.py` без mcp.
- `tools/__init__.py` — заглушка `register_tools(mcp)` (функции добавляются в
  Task 4–7) и `get_runtime` импорт.
- Логи только stderr; не вызывать `print` в stdout.

Run: PASS.

**Коммит:** `feat(mcp): add server lifecycle and cli`

---

### Task 4: Инструменты проектов, каналов, переменных и секретов

**Файлы:**
- создать `mcp_server/tools/projects.py`, `channels.py`, `settings.py`
- изменить `mcp_server/tools/__init__.py`
- создать `tests/unit/test_mcp_tools_projects.py`,
  `tests/unit/test_mcp_tools_settings.py`

**Тест сначала:**
```python
pytest.importorskip("mcp")

async def test_projects_list_and_create(...): ...
async def test_envvars_json_like_secret_stays_string(...):
    # вызов через ClientSession.call_tool("envvars_create",
    # {"project_short_name":"p","name":"JSON","value":'{"a": 1}'})
    # фейковый WebClient получает Secret('{"a": 1}'), в ответе нет значения
async def test_wrong_type_secret_not_echoed(...):
    # value={"token": "<secret>"} -> result.isError=True, текст без <secret>
```
Тесты: `list_tools` содержит `projects_*`, `channels_*`, `envvars_*`,
`secrets_*` с описаниями/аннотациями; ошибки проверяются через
`ClientSession.call_tool` (`result.isError` и текст `content`, не
исключение клиента); успешные вызовы через ClientSession с фейками;
JSON-строка в `value` и `access_token` сохраняется; неверный тип
`value`/`access_token`/`payload` не раскрывает значение; `projects_create`
маппит `template_name` → `ProjectTemplate`, словари — в модели;
`channels_create/update` передают `Secret`, пустой `access_token` = не
менять; `envvars_update` передаёт `is_exported`/`auto_apply`; новые секреты
регистрируются в `Runtime.add_sensitive`; результаты не содержат Secret,
`custom_data: str` → `"<скрыто>"`, `model_extra` не выводится; удаление
идемпотентно/`destructiveHint`.

Run: FAIL (инструментов нет).

**Реализация:** числовые параметры используют `StrictInt`/`StrictFloat`
(`BeforeValidator` отклоняет `bool`); инструменты по дизайну с
`Annotated[str, Field(...)]` для
`value`/`access_token` (sentinel `""` для необязательного `access_token`) и
для всех необязательных строковых параметров, которые могут быть
произвольным текстом (`channel_name`, `description`, `template_name`,
`sort_by` (предварительно проверяется на член `ProjectSortField`; пустая
строка = `None`), `default_branch`, `content_directory`, `bot_channels_type`,
`operator_channel_id`, `jaicf_channel_id`): пустая строка означает «не
передано» и нормализуется в `None`, чтобы FastMCP не перепарсивал
JSON-подобный текст; у каждого параметра `Field(description=...)`;
`Annotated[dict[str, Any], Field(...)]` для словарей; `ctx: Context` →
`get_runtime(ctx)`; `project`/`channel` сервисы из runtime; валидация
моделей; `to_jsonable`; `runtime.add_sensitive` при записи секретов; тест
`description='{"a": 1}'` сохраняет строку.
`register_tools` вызывает модули.

Run: PASS.

**Коммит:** `feat(mcp): add project, channel and settings tools`

---

### Task 5: Инструменты NLU

**Файлы:**
- создать `mcp_server/tools/nlp.py`
- изменить `mcp_server/tools/__init__.py`
- создать `tests/unit/test_mcp_tools_nlp.py`

**Тест сначала:**
```python
pytest.importorskip("mcp")

async def test_nlp_token_uses_project_and_mismatch_rejected(...): ...
async def test_entities_get_requires_exactly_one(...):
    # entity_id и name одновременно / оба None -> ToolError до вызова сервиса
```
Тесты через ClientSession с фейковым NLP-клиентом: все `intents_*`,
`entities_*`, `entity_records_*`, `training_*`, `inference_*`,
`entities_lookup`; ошибки — через `result.isError`/`content`; несовпадение
проекта с `JAICP_NLP_PROJECT` — ошибка до фабрики; `training_status` не
содержит `last_error`; `entities_get` — ровно один из `entity_id`/`name`;
необязательные строковые параметры (`search_query`, `client_id`, `timezone`)
— `Annotated[str, Field(...)] = ""`, JSON-подобная строка сохраняется;
удаление/списки возвращают безопасные словари; аннотации
destructive/readOnly.

Run: FAIL.

**Реализация:** `nlp.py` по дизайну; `DefaultClientFactory.nlp(project)`;
валидация payload моделями `IntentCreate/Update`, `IntentSearchCriteria`,
`NamedEntityCreate/Update`, `EntityRecordInput`, `InferenceRequest`,
`AnalyzeRequest`; `training_status` через `to_jsonable` (с исключением
`last_error`); `register_tools` подключает.

Run: PASS.

**Коммит:** `feat(mcp): add nlp tools`

---

### Task 6: Инструменты публикации и логов

**Файлы:**
- создать `mcp_server/tools/deploy.py`, `logs.py`
- изменить `mcp_server/tools/__init__.py`
- создать `tests/unit/test_mcp_tools_deploy_logs.py`

**Тест сначала:**
```python
pytest.importorskip("mcp")

async def test_deploy_status_maps_failures_without_output(...): ...
async def test_logs_read_masks_secrets_and_hides_stream_url(...): ...
```
Тесты: `deploy_start` возвращает `request_id` без `wait_for_deploy`;
`deploy_status`: успех → безопасные поля без `output`, `DeployTimeoutError`
→ pending, `DeploySyntaxError` → `issues`, `DeployTestsFailedError` →
`test_errors`; ошибки через `result.isError`/`content`; `logs_watch`
возвращает непрозрачный `stream_id` (URL/`client_id` не в ответе);
`logs_read` маскирует известные секреты (env + созданный инструментом) в
сообщениях, `idle_timeout` ограничен 0<x<=25, закрывает итератор в `finally`
при отмене/ошибке, ошибка 403 не содержит `/restapi/serverLogs`; описание
`logs_read` предупреждает о таймауте; необязательные строковые параметры —
`Annotated[str, Field(...)] = ""`.

Run: FAIL.

**Реализация:** tools вызывают `runtime.public().deploy`, `runtime.web().logs`;
`deploy_status` использует `wait_for_deploy(timeout=1.0, poll_interval=0.2)`;
`logs_watch` сохраняет stream в runtime; `logs_read` использует
`contextlib.aclosing`/`async with iter_logs(...) as iterator`, собирает
`ServerLogEntry` через `to_jsonable` + `mask_sensitive_text`; ошибки через
`tool_error`.

Run: PASS.

**Коммит:** `feat(mcp): add deploy and logs tools`

---

### Task 7: Инструменты отчётов и Chat API

**Файлы:**
- создать `mcp_server/tools/reports.py`, `chat.py`
- изменить `mcp_server/tools/__init__.py`
- создать `tests/unit/test_mcp_tools_reports_chat.py`

**Тест сначала:**
```python
pytest.importorskip("mcp")

async def test_reports_start_daily_requires_date(...): ...
async def test_chat_send_preserves_json_like_query(...):
    # chat_send(client_id="c", query='{"a": 1}') -> фейковый ChatClient
    # получает строку, не dict
```
Тесты: `reports_automation` ISO-даты → `datetime`, фильтры
`list[AnalyticsFilter]`; `reports_start` все kind, daily без `report_date` →
`result.isError` с `ToolError`-текстом, JSON-строки/словари фильтров;
`reports_status` pending/готово, без `file_url`/payload; `reports_download`
требует завершённую задачу, возвращает rows/headers, `parse`;
`reports_list_tasks` без `file_url`; `chat_send/send_async/events/history/
get_state/save_state`; `chat_send` с JSON-подобным `query` сохраняет строку
(sentinel/`Annotated[str]` для опциональных строк `query/event/...`),
`chat_save_state` проверяет JSON-объект; `JAICP_CHAT_TOKEN`/
`JAICP_CHAT_UNIFIED` ошибка при первом chat-вызове до сети (ленивая
проверка в `DefaultClientFactory.chat`); секреты маскируются.

Run: FAIL.

**Реализация:** `reports.py`, `chat.py` по дизайну; для необязательных
строковых параметров, допускающих произвольный текст (`query`, `event` и
т. п.), использовать `Annotated[str, Field(...)] = ""` с нормализацией
пустой строки в `None` (иначе FastMCP перепарсит JSON-подобную строку в
dict); даты/фильтры через `validate_type`/`validate_model`; безопасные
сводки `ReportTask`/`ReportFile`.

Run: PASS.

**Коммит:** `feat(mcp): add reports and chat tools`

---

### Task 8: Упаковка, extra mcp>=1.30 и документация

**Файлы:**
- изменить `pyproject.toml`
- изменить `README.md`, `docs/manual/README.md`, `CHANGELOG.md`,
  `docs/plans/roadmap.md`, `docs/conventions/development.md` (если нужно)
- создать `docs/manual/mcp-server.md` (при объёме — `mcp-tools.md`)
- создать `tests/unit/test_mcp_packaging.py`

**Тест сначала** (`tests/unit/test_mcp_packaging.py`):
```python
def test_mcp_packaging_metadata() -> None:
    cfg = tomllib.loads((ROOT / "pyproject.toml").read_text())
    assert cfg["project"]["optional-dependencies"]["mcp"] == ["mcp>=1.30,<2"]
    assert cfg["project"]["scripts"]["jaicp-mcp"] == "mcp_server.cli:main"
    assert "/mcp_server" in cfg["tool"]["hatch"]["build"]["targets"]["sdist"]["include"]
    assert "mcp_server" in cfg["tool"]["hatch"]["build"]["targets"]["wheel"]["packages"]
    assert "mcp_server" in cfg["tool"]["mypy"]["files"]
    assert "mcp_server" in cfg["tool"]["ruff"]["src"]
```
Run: FAIL.

**Реализация:**
- `pyproject.toml`: extra `mcp = ["mcp>=1.30,<2"]`; `[project.scripts]`;
  `[tool.hatch.build.targets.wheel] packages = ["src/jaicp_api_client",
  "mcp_server"]`; sdist include `/mcp_server`; `tool.ruff.src` добавить
  `"mcp_server"`; mypy `files = ["src", "mcp_server"]`.
- `uv lock` (обновить lock под mcp>=1.30,<2).
- `docs/manual/mcp-server.md` (≤150 строк): установка с extra, запуск
  stdio/streamable HTTP, конфиг MCP-клиента, env-переменные, таблица
  инструментов, безопасность/таймауты; ссылки из `docs/manual/README.md` и
  абсолютный GitHub-URL в `README.md` (для sdist/PyPI); статус R10 в
  README/roadmap; CHANGELOG.
- Проверить `uv run pytest tests/unit/test_mcp_packaging.py -q` → PASS.
- `uv build --out-dir <temp-dir>/r10-build`: wheel содержит
  `jaicp_api_client` и `mcp_server` (без tests/docs), sdist содержит
  `src/`, `mcp_server/`, `tests/`, `README.md`, `LICENSE`, `pyproject.toml`,
  `uv.lock`, без `docs/`/`AGENTS.md`/`CHANGELOG.md`.
- Распаковать sdist в `<temp-dir>/extracted`, создать `<temp-dir>/stub/mcp.py`
  с `raise ModuleNotFoundError("No module named 'mcp'")` и из корня
  распаковки запустить `<абсолютный путь к корню репозитория>/.venv/bin/python
  -m pytest -m "not e2e" -q` с
  `PYTHONPATH=<temp-dir>/extracted/src:<temp-dir>/stub` → MCP-тесты
  (`test_mcp_*`) и manual-тесты пропущены, остальные проходят.

**Коммит:** `feat(mcp): package mcp server and document it`

---

### Task 9: Финальная проверка

- `uv run ruff format --check .` → clean
- `uv run ruff check .` → clean
- `uv run mypy` → clean
- `uv run pytest -m "not e2e" -q` → PASS
- `uv run pre-commit run --all-files` → Passed
- `uv build --out-dir <temp-dir>/r10-build` + проверка состава wheel/sdist и
  тестов из sdist без extra командой из Task 8
- `uv run python -m mcp_server --help` и (через stub-модуль
  `ModuleNotFoundError`) `uv run python -m mcp_server` даёт код 2
- Независимый субагент-ревьюер проверяет весь дифф этапа R10: соответствие
  дизайну/плану, безопасность сериализации/ошибок/логов, валидацию FastMCP,
  сессионный lifespan, полноту тестов, документацию; `Important` исправить и
  повторить ревью тем же ревьювером.
