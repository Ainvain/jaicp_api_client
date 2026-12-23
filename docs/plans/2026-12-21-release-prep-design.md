# Подготовка репозитория к публикации — дизайн

- Статус: approved
- Ревизия: 3 (по ревью кода: строгий разбор URL через urlsplit;
  hatchling принудительно включает .gitignore в sdist — принято и
  задокументировано; статус плана)
- Дата: 2026-12-21
- Ревьювер: ревьювер планов (субагент)
- Ревью кода: approved (2026-12-21, после исправлений)
- Вердикт: approved (2026-12-21, ревизия 3)

## Цель

Закрыть пункты аудита готовности к публикации до реализации R10: подставить
реальный URL репозитория в установку и метаданные, выровнять версию Ruff,
вести `uv.lock`, исключить markdown-документацию из sdist, оставив в нём
запускаемые тесты, добавить CI и стандартные файлы публичного проекта.

## Границы (что не входит)

- Реализация MCP-сервера — следующий этап R10; его метаданные в
  `pyproject.toml` (`description`, `keywords`, extra `mcp`) и упоминания
  `mcp_server/` в `AGENTS.md`/`docs/conventions/development.md` остаются до
  R10: после реализации R10 они станут правдой. Если публикация случится
  раньше R10, эти строки нужно будет поправить отдельно.
- Публикация в PyPI и релизные workflow не входят: по решению пользователя
  PyPI через GitHub Actions будет после реализации MCP. В этом этапе
  добавляется только CI для проверок.
- История коммитов не переписывается: авторство и email остаются по решению
  пользователя.
- Публичный хост `app.jaicp.com` в `docs/knowledge/public-api.md` остаётся:
  пользователь подтвердил допустимость.
- Внутренние процессные документы (`AGENTS.md`, `docs/conventions/agents.md`,
  `docs/conventions/review-lessons.md`) остаются в репозитории по решению
  пользователя.

## Изменения

### URL репозитория и метаданные пакета

- Публичный URL: `https://github.com/Ainvain/jaicp_api_client` (по `origin`).
- Заменить `<repo-url>` на этот URL в:
  - `README.md` (установка);
  - `docs/manual/getting-started.md` (pip/uv);
  - `docs/manual/ci-recipes.md` (установка в CI).
- Обновить `tests/unit/test_manual_examples.py`: проверка URL в блоках
  кода должна явно разрешать точный публичный URL
  `https://github.com/Ainvain/jaicp_api_client` (и `git+https://...` в
  командах установки), но по-прежнему отклонять любой другой реальный хост.
  Добавить unit-тест самой проверки: публичный URL проходит, посторонний
  `https://github.com/other/repo` и `https://internal.example.org`
  отклоняются.
- В `README.md` ссылки на документацию и community-файлы сделать
  абсолютными GitHub-URL (`https://github.com/Ainvain/jaicp_api_client/...`),
  чтобы они работали в sdist и на PyPI, где `docs/` и относительные файлы
  отсутствуют; относительные ссылки в `docs/` остаются как есть.
- В `pyproject.toml` добавить:
  ```toml
  [project.urls]
  Homepage = "https://github.com/Ainvain/jaicp_api_client"
  Repository = "https://github.com/Ainvain/jaicp_api_client"
  Issues = "https://github.com/Ainvain/jaicp_api_client/issues"
  Changelog = "https://github.com/Ainvain/jaicp_api_client/blob/main/CHANGELOG.md"
  ```

### Ruff и lock-файл

- В `pyproject.toml` зафиксировать `ruff==0.17.8` в группе `dev` (текущая
  версия в окружении и `uv.lock`).
- В `.pre-commit-config.yaml` поднять `ruff-pre-commit` до `rev: v0.17.8`
  (тег соответствует закреплённой версии; проверить `pre-commit run
  --all-files`, при отсутствии тега остановиться и сообщить).
- Удалить `uv.lock` из `.gitignore`, выполнить `uv lock` и добавить
  `uv.lock` в индекс, чтобы `uv sync --frozen` был воспроизводимым.

### Состав sdist

- Настроить `[tool.hatch.build.targets.sdist]` в `pyproject.toml`:
  - включить: `src/`, `mcp_server/` (после R10), `tests/`, `README.md`,
    `LICENSE`, `pyproject.toml`, `uv.lock`;
  - исключить: `docs/` (вся markdown-документация), `AGENTS.md`,
    `CHANGELOG.md`, `.pre-commit-config.yaml`, `.secrets.baseline`,
    `.github/`. Hatchling принудительно добавляет корневой `.gitignore` в
    sdist (VCS exclusion-файл) независимо от `exclude` — это принято: файл
    не содержит секретов, только правила игнорирования.
  - `README.md` остаётся в sdist как обязательные метаданные `pyproject.toml`
    (`readme = "README.md"`), без него не собрать wheel из sdist.
- Тесты в sdist: все `tests/` (unit и e2e). Unit-тесты запускаются на стороне
  клиента; e2e без переменных `JAICP_*` штатно пропускаются. Тесты
  документации (`test_manual_examples.py`, `test_manual_reference.py`)
  помечаются module-level `pytest.mark.skipif(not MANUAL_DIR.exists())`: в
  репозитории они работают, в sdist без `docs/manual/` пропускаются.
- Wheel по-прежнему без тестов и документации; после R10 в wheel попадёт
  `mcp_server/`.
- Проверка: `uv build --out-dir <temp-dir>`, разбор списка файлов sdist/wheel;
  распаковка sdist во временный каталог и прогон
  `uv run pytest -m "not e2e"` (или `pytest` в окружении проекта) — зелёный.

### CI GitHub Actions

- `.github/workflows/ci.yml`:
  - триггеры: `push` в `main`, `pull_request`;
  - `permissions: contents: read`;
  - матрица Python `3.12`, `3.13`; `ubuntu-latest`;
  - `actions/checkout@v4`, `astral-sh/setup-uv@v5` с `python-version` и
    кэшем;
  - `uv sync --all-extras --frozen`;
  - `uv run ruff format --check .`, `uv run ruff check .`, `uv run mypy`,
    `uv run pytest -m "not e2e" -q`;
  - `uv run pre-commit run --all-files --show-diff-on-failure` с
    `SKIP=no-commit-to-branch` (проверка YAML/TOML, detect-secrets и хуков
    Ruff в CI);
  - `uv build` (проверка сборки) без публикации.
- Публикация в PyPI в этот этап не добавляется.

### Файлы публичного репозитория

- `CONTRIBUTING.md` (русский): требования (Python 3.12+, uv), команды
  проверок до PR, ссылки на `docs/conventions/development.md` и
  `docs/conventions/git.md`, правила PR (что/зачем/как проверено/риски),
  запрет секретов и локальных путей, как запускать unit-тесты и что e2e
  пропускаются без окружения.
- `SECURITY.md` (русский): поддерживаемые версии (pre-alpha `0.0.x`),
  сообщение об уязвимостях через GitHub Security Advisories / private
  vulnerability reporting, просьба не публиковать секреты и детали
  эксплуатации в issues, область действия (клиент, MCP-сервер после R10).
- `CODE_OF_CONDUCT.md`: Contributor Covenant 2.1 на русском со ссылкой на
  оригинал; контакт для сообщений — maintainers через GitHub (без реальных
  email/личных данных).
- В `README.md` добавить короткие ссылки на `CONTRIBUTING.md` и
  `SECURITY.md` (в разделе «Разработка»/новом разделе «Участие»), не
  увеличивая файл больше 150 строк (сейчас 84).
- `CHANGELOG.md`: записи в `[Unreleased]` о CI, lock-файле, составе sdist и
  публичных URL/файлах сообщества.

## Влияние на публичный API

Нет изменений кода библиотеки и её экспортов; меняются метаданные пакета,
конфигурация сборки/CI и документация.

## Риски и смягчение

- Тег `v0.17.8` у `ruff-pre-commit` может отличаться — проверить установкой
  хука; при недоступности зафиксировать доступную версию, совпадающую с
  `uv.lock`, и сообщить.
- Исключение `docs/` из sdist ломает тесты документации при запуске в
  распакованном sdist — смягчается `skipif` по отсутствию `docs/manual/`.
- Добавление `uv.lock` в git меняет состав репозитория — ожидаемо, по
  решению пользователя.
- CI workflow не проверяется на GitHub в этом окружении; синтаксис YAML
  проверяется `pre-commit` (`check-yaml`), шаги локально воспроизводимы
  командами из `pyproject.toml`.

## Критерии успеха

- Все ссылки установки используют реальный URL; `[project.urls]` заполнен.
- `uv.lock` в индексе и проходит `uv sync --frozen`; Ruff одной версии в
  `uv` и pre-commit; `pre-commit run --all-files` зелёный.
- sdist не содержит `docs/`, `AGENTS.md`, `CHANGELOG.md` и других md, кроме
  `README.md`; тесты в sdist есть и проходят (`not e2e`) в распакованном
  архиве; wheel чистый.
- Добавлены `.github/workflows/ci.yml`, `CONTRIBUTING.md`, `SECURITY.md`,
  `CODE_OF_CONDUCT.md`; проверки репозитория зелёные.
