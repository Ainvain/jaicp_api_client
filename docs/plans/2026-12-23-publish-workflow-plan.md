# Публикация в PyPI по тегу — план

- Статус: done
- Ревью кода: approved (2026-12-23, независимый субагент)
- Дата: 2026-12-23
- Дизайн: `docs/plans/2026-12-23-publish-workflow-design.md` (review, ревизия 2)
- Ветка: `chore/publish-workflow` (правки на месте, в корне репозитория)
- Базовая ветка: `main`
- Команда проверки: `uv run pytest -m "not e2e" -q`
- Следующий этап: -

## Цель

Добавить `.github/workflows/publish.yml` для публикации в PyPI по тегу
`vX.Y.Z` через Trusted Publishing с ручным подтверждением environment
`pypi`, покрыть его тестом конфигурации и обновить документацию.

## Задачи

### Task 1: Тест конфигурации publish-workflow

**Файлы:**
- изменить `tests/unit/test_project_config.py`

**Тест сначала:** `test_publish_workflow_is_safe` с
`if not HAS_REPO_CONFIG: pytest.skip("конфигурация репозитория отсутствует в sdist")`:
- файл `.github/workflows/publish.yml` существует;
- триггер на `push.tags` с `"v*"`;
- `permissions: contents: read` на верхнем уровне и `id-token: write` в
  publish-job;
- `environment: pypi` и `id-token: write` — в блоке job `publish`;
  `persist-credentials: false` — в блоке job `build`;
- все `uses:` закреплены на 40-символьный SHA (число `uses:` совпадает с
  числом совпадений);
- нет обращений к secrets и токенов PyPI в workflow;
- есть `pytest -m "not e2e"`, `uv build`, `--trusted-publishing always` или
  `--trusted-publishing=always`, проверка версии тега и содержимого
  артефактов.

**Проверка:** `uv run pytest tests/unit/test_project_config.py::test_publish_workflow_is_safe -q`
(сначала падает: файла нет).

**Готово, когда:** тест падает по причине отсутствия workflow.

### Task 2: Publish-workflow

**Файлы:**
- создать `.github/workflows/publish.yml`

**Шаги:**
1. Workflow по дизайну: jobs `build` (Python 3.12, SHA-пины ниже) и
   `publish` (установка uv, download-artifact, attest-action, uv publish).
   SHA-пины:
   - `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1` # v7.0.1
   - `astral-sh/setup-uv@1db35dd8eee11c5894872e0b383ae6c406cf738d` # v10.4.0
   - `actions/upload-artifact@043fb46d1a93c77aae656e7c1c64a875d1fc6a0a` # v7.0.1
   - `actions/download-artifact@3e5f45b2cfb9172054b4087a40e8e0b5a5461e7c` # v8.0.1
   - `astral-sh/attest-action@feb3cb0c981e24ce823147a4d0027be06c8276d5` # v0.0.8
2. Inline-скрипты в workflow:
   - сверка тега: `tag = os.environ["GITHUB_REF_NAME"]`, `version` из
     `pyproject.toml`; при `tag != f"v{version}"` — `SystemExit`; проверить
     локально `GITHUB_REF_NAME=v0.0.1` (код 0) и `GITHUB_REF_NAME=v9.9.9`
     (ненулевой код);
   - проверка артефактов: wheel содержит только `jaicp_api_client/`,
     `mcp_server/` и `.dist-info/`; sdist не содержит `docs/`, `.github/`,
     `AGENTS.md`, `CHANGELOG.md`, среди `.md` только `README.md`, есть
     `src/jaicp_api_client/`, `mcp_server/`, `tests/`; проверить локально на
     `uv build` во временном каталоге вне репозитория (`mktemp -d`);
   - smoke-импорт: `uv run --isolated --no-project --with dist/*.whl python -c "import jaicp_api_client"`
     и то же для `dist/*.tar.gz`; проверить локально.
3. Проверка:
   - `uv run pytest tests/unit/test_project_config.py::test_publish_workflow_is_safe -q`;
   - `uv run pre-commit run check-yaml --files .github/workflows/publish.yml`;
   - локальные прогоны inline-скриптов из п. 2 (вывод приложить).

**Готово, когда:** тест, `check-yaml` и локальные прогоны скриптов проходят.

### Task 3: Документация и статусы

**Файлы:**
- изменить `README.md`, `docs/manual/getting-started.md`,
  `docs/conventions/git.md`, `CHANGELOG.md`, `docs/plans/roadmap.md`,
  шапку плана/дизайна.

**Шаги:**
1. Заменить «публикация в PyPI отложена» на описание релиза по тегу
   `vX.Y.Z` через Trusted Publishing и environment `pypi`; в README указать
   требования к полям Trusted Publisher (owner `Ainvain`, repository
   `jaicp_api_client`, workflow `publish.yml`, environment `pypi`,
   deployment tags `v*`) и что первый релиз подтверждается вручную.
2. В `docs/conventions/git.md` дополнить раздел «Релизы» цепочкой: поднять
   версию и CHANGELOG → тег `vX.Y.Z` на `main` → push тега запускает
   `publish.yml` → подтверждение environment `pypi` → пакет в PyPI.
3. Добавить запись в `CHANGELOG.md` (`Unreleased` → `Added`).
4. В `docs/plans/roadmap.md` отметить R11 как «частично готов» (CI и
   публикация по тегу есть; TestPyPI/автоматизация релиза — вне объёма),
   обновить строку про отложенную публикацию и поле «Обновлён» на дату выполнения задачи.
5. Обновить статусы плана и дизайна.

**Проверка:** `uv run pytest -m "not e2e" -q`, `uv run ruff format --check .`,
`uv run ruff check .`, `uv run mypy`, `uv run pre-commit run --all-files`
(на ветке).

**Готово, когда:** все проверки зелёные, документация согласована.

### Task 4: Ревью кода и завершение

**Шаги:**
1. Новый субагент-ревьювер проверяет дифф относительно `main`.
2. Исправить Important, получить `APPROVE`, обновить статус плана на `done`.
3. Слить в `main` squash-коммитом после решения пользователя.

**Готово, когда:** `APPROVE` ревьюера и зелёные проверки на ветке.
