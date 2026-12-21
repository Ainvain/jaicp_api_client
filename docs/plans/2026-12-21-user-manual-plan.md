# Пользовательский manual — план 1: каркас, главы и README

- Статус: done
- Ревизия: 4 (по ревью плана: URL в блоках python/bash только с заглушками,
  внешние markdown-ссылки на публичную документацию разрешены; уточнены
  red-прогон Task 13 и проверка относительных ссылок)
- Дата: 2026-12-21
- Ревьювер: ревьювер планов (субагент)
- Ревью кода: approved (2026-12-21, независимый субагент)
- Вердикт: approved (2026-12-21, ревизия 4)
- Дизайн: `docs/plans/2026-12-21-user-manual-design.md` (approved, ревизия 4)
- Ветка: `docs/user-manual` (правки на месте, в корне репозитория)
- Базовая ветка: `main`
- Команда проверки: `uv run pytest -m "not e2e" -q`
- План 2 (справочник): `docs/plans/2026-12-21-user-manual-plan-2.md`

## Цель

Создать тест примеров, каркас `docs/manual/`, все тематические главы с
примерами, сократить `README.md` до обзора со ссылками на manual и обновить
индексы/соглашения. Справочник методов и моделей — в плане 2. Вне рамок:
изменения кода библиотеки, новые зависимости, MCP-сервер, публикация в PyPI.

## Архитектура

- `docs/manual/README.md` — индекс глав и справочника.
- `docs/manual/<глава>.md` — 11 тематических глав, каждая ≤ 150 строк.
- `tests/unit/test_manual_examples.py` — проверка python-примеров: компиляция,
  импорты, сигнатуры/поля моделей, заглушки, ссылки, лимит строк.
- `README.md`, `docs/README.md`, `AGENTS.md`, `docs/conventions/docs.md`,
  `CHANGELOG.md` — обзор и индексы.

## Задачи

### Task 1: Каркас manual и тест примеров

**Файлы:**
- создать `tests/unit/test_manual_examples.py`
- создать `docs/manual/README.md`

**Тест сначала** (`tests/unit/test_manual_examples.py`):
```python
from __future__ import annotations

import ast
import re
from pathlib import Path

import jaicp_api_client

MANUAL_DIR = Path(__file__).resolve().parents[2] / "docs" / "manual"
MAX_LINES = 150


def _manual_files() -> list[Path]:
    return sorted(MANUAL_DIR.rglob("*.md"))


def _python_blocks(text: str) -> list[str]:
    return re.findall(r"```python\n(.*?)^```", text, re.MULTILINE | re.DOTALL)


def test_manual_index_exists() -> None:
    assert (MANUAL_DIR / "README.md").is_file()


def test_all_files_fit_line_limit() -> None:
    for path in _manual_files():
        lines = path.read_text(encoding="utf-8").splitlines()
        assert len(lines) <= MAX_LINES, f"{path}: {len(lines)} строк"


def test_python_blocks_compile_and_imports_resolve() -> None:
    # для каждого блока: compile(block, "<manual>", "exec");
    # from jaicp_api_client[.модуль] import X — имя есть в __all__ модуля
    # (если он задан) либо в корневом/models/nlp/web __all__ и как атрибут
    ...


def test_example_calls_match_signatures_and_models() -> None:
    # отслеживание типов: x = Client(...), async with Client(...) as x,
    # x = Client.from_transport(...), x = client.service (get_type_hints),
    # x = await service.method(...) и async with service.method(...) as x
    # с раскрытием AsyncIterator/AsyncGenerator/Iterator/AbstractAsyncContextManager;
    # inspect.signature для методов/функций; model_fields/dataclasses.fields
    # для конструкторов моделей (алиасы допустимы, обязательные поля заданы)
    ...


def test_no_local_paths_or_real_hosts() -> None:
    # абсолютные пути /home/, /Users/, /mnt/, C:\ запрещены в любом тексте;
    # в блоках python и bash URL http(s):// — только с заглушками <host>,
    # <...-host>, <...-url> (например, <repo-url>) или example.invalid/com;
    # внешние markdown-ссылки [t](https://...) разрешены и не проверяются
    ...


def test_secret_literals_are_placeholders() -> None:
    # имена token/password/secret, аргументы BearerAuth/WebSessionAuth/Secret,
    # параметры token/password/secret: только <...>, example.invalid/com или
    # os.environ/os.getenv
    ...


def test_relative_links_resolve() -> None:
    # [текст](target) в docs/manual/**/*.md и README.md: относительные цели
    # ведут на существующий файл; http(s)://, mailto: и #якоря пропускаются
    ...
```

Реализацию пяти проверок написать полностью (без `...`): обход AST,
`inspect`/`pydantic`/`dataclasses`, проверка ссылок относительно файла.
Константы: `CLIENT_FACADES = {PublicClient, WebClient, NlpDirectClient,
ChatClient, HttpTransport}`, публичные подмодули перечислены в дизайне.

Run: `uv run pytest tests/unit/test_manual_examples.py -q` → expect FAIL:
`AssertionError: assert ...('README.md').is_file()`.

**Реализация** (`docs/manual/README.md`) — каркас индекса:
```markdown
# Руководство пользователя

Пакет `jaicp-api-client` — Python-клиент для платформы JAICP. Здесь описаны
реализованные возможности пакета с примерами.

## Главы

Пока пусто: главы добавляются следующими задачами.
```
Таблицу глав и раздел «Справочник» со ссылкой на `reference/README.md`
дополнять по мере создания файлов (Task 2–12 и план 2), чтобы все ссылки
в индексе вели на существующие файлы.

Run: `uv run pytest tests/unit/test_manual_examples.py -q` → expect PASS.

**Коммит:** `test(docs): add manual example checker and skeleton`

---

### Task 2: Глава getting-started.md

**Файлы:**
- создать `docs/manual/getting-started.md`
- изменить `docs/manual/README.md` (ссылка на главу)

**Содержание:** установка без клонирования (`pip install
"git+https://<repo-url>"` / `uv add "git+https://<repo-url>"`) и для
разработки (`git clone` + `uv sync --all-extras`), требование Python 3.12+,
`JaicpConfig`: `base_url`, `web_base_url`, `chat_base_url`, `ca_bundle`,
таймауты, прокси; таблица
переменных окружения: `JAICP_BASE_URL`, `JAICP_WEB_BASE_URL`,
`JAICP_CHAT_BASE_URL`, `JAICP_CA_BUNDLE` (читает `JaicpConfig.from_env()`),
а также `JAICP_TOKEN`, `JAICP_EMAIL`, `JAICP_PASSWORD` (читает вызывающий
код); `from_env()` и явное создание;
два контура (`BearerAuth`, `WebSessionAuth`), `Secret` и маскирование;
`HttpTransport` для прямых запросов с заглушками `<host>`, `<token>`;
asyncio и context manager; логирование (`jaicp_api_client` без обработчика,
`httpx` на INFO логирует URL — поднять до WARNING); типизированные ошибки
вкратце со ссылкой на `errors.md`.

**Проверка:** `uv run pytest tests/unit/test_manual_examples.py -q` → PASS;
`wc -l docs/manual/getting-started.md` ≤ 150. URL установки — с заглушкой
`<repo-url>`, разрешённой тестом.

**Коммит:** `docs(manual): add getting started chapter`

---

### Task 3: Глава projects-channels.md

**Файлы:**
- создать `docs/manual/projects-channels.md`
- изменить `docs/manual/README.md`

**Содержание:** `PublicClient`; `projects.list` с `Pagination`/`ProjectSortField`
и `get_by_short_name`; `create` из шаблона и с Git-настройками, `clone`,
`update`, `delete`; `channels.list`/`get`/`get_by_bot_id`, `create` для
`CHAT_API`/`TEST_WIDGET`/вебхука, `update`, `delete`, `repository_reference`,
`is_auto_deploy`; модели `Project`, `Channel` (безопасный `repr` секретов).
Примеры с заглушками `proj-1`, `<token>`, `<host>`.

**Проверка:** `uv run pytest tests/unit/test_manual_examples.py -q` → PASS;
`wc -l` ≤ 150.

**Коммит:** `docs(manual): add projects and channels chapter`

---

### Task 4: Глава web-settings.md

**Файлы:**
- создать `docs/manual/web-settings.md`
- изменить `docs/manual/README.md`

**Содержание:** `WebClient` (`WebSessionAuth`, `auto_apply_envvars`,
`from_transport`, `Product: botadmin`); `envvars` (`list`, `create`, `update`,
`delete`, `apply`); `secrets` (`list` только имена, `create`, `update`,
`delete`, `SecretMetadata`); `accounts.list()`/`switch()` с предупреждением
про параллельную работу пользователя, `AccountSwitchError`, запрет `switch`
при явном `account_id`; `backup.export_project`/`export_to_file`/
`import_project` с предупреждением о разрушительности импорта;
`content.tree`/`read_file`/`write_file`/`delete_file`/`push`; `nlp_token`.
Недокументированность веб-endpoints и риск изменения между сборками.

**Проверка:** `uv run pytest tests/unit/test_manual_examples.py -q` → PASS;
`wc -l` ≤ 150.

**Коммит:** `docs(manual): add web settings chapter`

---

### Task 5: Глава nlp.md

**Файлы:**
- создать `docs/manual/nlp.md`
- изменить `docs/manual/README.md`

**Содержание:** `NlpDirectClient` с токеном проекта (из `WebClient.nlp_token`
или вручную), контур `/cailapub/api/caila/p/{token}` и маскирование токена;
`intents` (list/create/update/delete/search/import/export, фразы и паттерны);
`entities` (создание, записи, `upload_records_csv`, системные сущности);
`speller` (`get`, `upload`); `training.train`/`wait_for_training`;
`inference.inference`/`analyze`/`simple_inference`; `project.export`/
`import_data`; `NlpTrainingError`.

**Проверка:** `uv run pytest tests/unit/test_manual_examples.py -q` → PASS;
`wc -l` ≤ 150.

**Коммит:** `docs(manual): add nlp chapter`

---

### Task 6: Глава deploy.md

**Файлы:**
- создать `docs/manual/deploy.md`
- изменить `docs/manual/README.md`

**Содержание:** публикация через `DeployService.deploy` (`DeployRequest`:
`project_short_name`, `bot_id`, `force_deploy`, `skip_notifications`,
`skip_tests`, `run_tests_in_background`) и `wait_for_deploy`;
режимы «сначала тесты», «тесты в фоне», «без тестов»; полный путь для
локального кода: `WebClient.content.write_file` → `push` → деплой;
`DeploySyntaxError` (`issues`), `DeployTestsFailedError` (`test_errors`),
`DeployPlatformError`, `DeployTimeoutError`; `AsyncEventService` для статуса.
Предупреждение: линтер вызывается только редактором, клиент получает ошибки
парсера ботсервера.

**Проверка:** `uv run pytest tests/unit/test_manual_examples.py -q` → PASS;
`wc -l` ≤ 150.

**Коммит:** `docs(manual): add deploy chapter`

---

### Task 7: Глава logs.md

**Файлы:**
- создать `docs/manual/logs.md`
- изменить `docs/manual/README.md`

**Содержание:** `ServerLogsService.watch(...)` → `ServerLogStream` →
`iter_logs(..., idle_timeout=...)` → `ServerLogIterator`; асинхронный
`async for`, серверный курсор, long polling (сервер держит запрос до ~30 с
и отвечает `200` с пустыми списками), `idle_timeout` (по умолчанию 60 с)
завершает итератор без исключения; закрытие (`aclose`/`async with`) и
повторный запуск с курсора; пример чтения логов в фоне при деплое.

**Проверка:** `uv run pytest tests/unit/test_manual_examples.py -q` → PASS;
`wc -l` ≤ 150.

**Коммит:** `docs(manual): add logs chapter`

---

### Task 8: Глава test-widget.md

**Файлы:**
- создать `docs/manual/test-widget.md`
- изменить `docs/manual/README.md`

**Содержание:** `TestWidgetService.publish` с режимами тестов;
`open_chat` → `TestWidgetChat.start`/`send`/`receive`/`ask`/`aclose`;
`TestWidgetTimeoutError`; ограничение: метаданные `data` не передаются,
сценарии с `data` требуют Chat API или боевого канала; предупреждение про
логгер `httpx` (токен виджета в URL); отличие от боевой публикации.

**Проверка:** `uv run pytest tests/unit/test_manual_examples.py -q` → PASS;
`wc -l` ≤ 150.

**Коммит:** `docs(manual): add test widget chapter`

---

### Task 9: Глава reports.md

**Файлы:**
- создать `docs/manual/reports.md`
- изменить `docs/manual/README.md`

**Содержание:** `PublicClient.reporter`: отчёты по сессиям, сообщениям и
автоматизации (`automation_report`), `create_*_report` и `wait_for_report`,
`Download` через `WebClient.report_files.download` или Async API;
`parse_report` → `ReportTable` для XLSX/CSV; фильтры (`list_filters`,
`filter_options`, `interval_filter_options`), метки сессий/сообщений,
эксперименты, клиенты, `sessions`/`messages`/`session_stats`/`message_stats`;
типизированные ошибки `Report*`.

**Проверка:** `uv run pytest tests/unit/test_manual_examples.py -q` → PASS;
`wc -l` ≤ 150.

**Коммит:** `docs(manual): add reports chapter`

---

### Task 10: Глава chat-api.md

**Файлы:**
- создать `docs/manual/chat-api.md`
- изменить `docs/manual/README.md`

**Содержание:** channel-режим (`chat_base_url`, токен канала) и unified-режим
(`BearerAuth`, `CHAT-API-TOKEN`); `send`, `send_async`, `get_events` (long
polling, `all=True`, `ts=0`), `history`, `get_state`, `save_state`
(`ChatState.root`); типизированные ошибки `Chat*`; ограничения: unified
`POST .../async` в облаке возвращает пустой ответ (`ResponseDecodeError`),
лимит уникальных пользователей тарифа, текст запросов не логируется, `httpx`
на INFO пишет URL с токеном; `data` передаётся в `ChatRequest`.

**Проверка:** `uv run pytest tests/unit/test_manual_examples.py -q` → PASS;
`wc -l` ≤ 150.

**Коммит:** `docs(manual): add chat api chapter`

---

### Task 11: Глава errors.md

**Файлы:**
- создать `docs/manual/errors.md`
- изменить `docs/manual/README.md`

**Содержание:** иерархия `JaicpError` (транспорт, HTTP, декодирование,
деплой, отчёты, веб, NLP, чат), разбор по `except`-веткам, что лежит в
атрибутах (`status_code`, `body`, `request_id`, `issues`, `test_errors`),
правила логирования (не логировать сырое тело и `ChatError.error_message`,
поднять `httpx` до WARNING), `mask_url`, пример обработки ошибки деплоя и
сети. Ссылки на справочник ошибок.

**Проверка:** `uv run pytest tests/unit/test_manual_examples.py -q` → PASS;
`wc -l` ≤ 150.

**Коммит:** `docs(manual): add errors chapter`

---

### Task 12: Глава ci-recipes.md

**Файлы:**
- создать `docs/manual/ci-recipes.md`
- изменить `docs/manual/README.md`

**Содержание:** сквозной сценарий CI-скрипта: конфигурация из env, создание
или клонирование проекта, переменные и секреты через веб-сессию, обновление
NLU и обучение, загрузка кода через `content`, быстрая проверка в тестовом
виджете, публикация в канал, чтение логов и отчёт; пример пайплайна
GitHub Actions/GitLab CI с заглушками секретов (`${{ secrets.* }}`,
`$JAICP_TOKEN`), без реальных хостов и токенов; чек-лист секретов.

**Проверка:** `uv run pytest tests/unit/test_manual_examples.py -q` → PASS;
`wc -l` ≤ 150.

**Коммит:** `docs(manual): add ci recipes chapter`

---

### Task 13: Сократить README и обновить индексы

**Файлы:**
- изменить `tests/unit/test_manual_examples.py` (добавить `test_readme_is_short`)
- изменить `README.md`
- изменить `docs/README.md`
- изменить `AGENTS.md`

**Тест сначала** (`tests/unit/test_manual_examples.py`):
```python
def test_readme_is_short() -> None:
    readme = MANUAL_DIR.parents[1] / "README.md"
    assert len(readme.read_text(encoding="utf-8").splitlines()) <= MAX_LINES
```
Run: `uv run pytest tests/unit/test_manual_examples.py::test_readme_is_short -q`
→ expect FAIL: `assert 683 <= 150` (текущий README 683 строки).

**README.md:** описание пакета (клиент для JAICP, работает в облаке и
on-prem, без телеметрии), честный статус (реализованы R0–R9; MCP-сервер
запланирован, не реализован; версия pre-alpha 0.0.1, публикация в PyPI
отложена), установка из git, требования, быстрый старт (один пример
`PublicClient`), таблица возможностей со ссылками на главы `docs/manual/`,
переменные окружения кратко со ссылкой на `getting-started.md`, команды
разработки, ссылки на `docs/README.md` и `docs/manual/README.md`, лицензия.
Удалить дублирующие подробные разделы и `pip install jaicp-api-client`.

**docs/README.md:** строка `manual/` в таблице разделов.
**AGENTS.md:** `docs/README.md` и `docs/manual/` в карте.

**Проверка:** `uv run pytest tests/unit/test_manual_examples.py -q` → PASS
(включая `test_readme_is_short` и проверку ссылок); `wc -l README.md` ≤ 150.

**Коммит:** `docs(readme): make README an overview and link the manual`

---

### Task 14: Соглашения и CHANGELOG

**Файлы:**
- изменить `docs/conventions/docs.md`
- изменить `CHANGELOG.md`

**docs/conventions/docs.md:** `docs/manual/` в таблице структуры; раздел
«Пользовательский manual»: главы по модулям/сценариям, справочник в
`manual/reference/`, лимит 150 строк, ссылки из README, правила текста
(конкретика, опора на код и knowledge, без воды и шаблонных зачинов).
**CHANGELOG.md:** запись в `[Unreleased]` (`Added`/`Changed`) о manual и
сокращении README.

**Проверка:** `uv run pre-commit run --files docs/conventions/docs.md CHANGELOG.md`
→ Passed.

**Коммит:** `docs(conventions): document the user manual`

---

### Task 15: Финальная проверка плана 1

- `uv run ruff format --check .` → `... already formatted`
- `uv run ruff check .` → `All checks passed!`
- `uv run mypy` → `Success: no issues found in 51 source files`
- `uv run pytest -m "not e2e" -q` → все тесты прошли
- `SKIP=no-commit-to-branch uv run pre-commit run --all-files` → Passed
- Ревью кода задачи — новым субагентом; при необходимости исправить.
- Открыть `glm-verification-before-completion`, затем перейти к плану 2.
