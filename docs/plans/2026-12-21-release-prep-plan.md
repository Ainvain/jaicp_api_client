# Подготовка к публикации — план

- Статус: done
- Дата: 2026-12-21
- Дизайн: `docs/plans/2026-12-21-release-prep-design.md` (approved)
- Ветка: `chore/release-prep` (правки на месте, в корне репозитория)
- Базовая ветка: `main`
- Команда проверки: `uv run pytest -m "not e2e" -q`
- Следующий этап: `docs/plans/2026-12-21-r10-mcp-server-plan.md`

## Цель

Закрыть пункты аудита публичной готовности: реальный URL установки и
`[project.urls]`, закреплённый Ruff и `uv.lock`, sdist без markdown-документации
с запускаемыми тестами, CI и файлы сообщества. Вне рамок: MCP-сервер,
публикация в PyPI, переписывание истории.

## Архитектура

- `pyproject.toml`: `[project.urls]`, `ruff==0.17.8`, настройки
  `[tool.hatch.build.targets.sdist]`.
- `.pre-commit-config.yaml`: `ruff-pre-commit` v0.17.8; `.gitignore` без
  `uv.lock`, сам `uv.lock` в индексе.
- `tests/unit/test_manual_examples.py`: allowlist публичного URL и общий
  тест проверки; `test_manual_reference.py`/`test_manual_examples.py` —
  `skipif` без `docs/manual`.
- `.github/workflows/ci.yml`, `CONTRIBUTING.md`, `SECURITY.md`,
  `CODE_OF_CONDUCT.md`; `tests/unit/test_project_config.py` проверяет
  ключевые настройки/файлы.

## Задачи

### Task 0: Ветка и фиксация плана

- Ветка `chore/release-prep` от `main`, дизайн и план закоммичены
  (`docs(plans): add release prep and r10 mcp designs` / план).
- Базовая проверка: `uv run pytest -m "not e2e" -q` → `1585 passed, 24 deselected`.

### Task 1: Реальный URL репозитория и метаданные

**Файлы:**
- изменить `tests/unit/test_manual_examples.py`
- изменить `README.md`
- изменить `docs/manual/getting-started.md`
- изменить `docs/manual/ci-recipes.md`
- изменить `pyproject.toml`

**Тест сначала** (`tests/unit/test_manual_examples.py`):
```python
PUBLIC_REPO_URL = "https://github.com/Ainvain/jaicp_api_client"

def _is_allowed_code_url(url: str) -> bool:
    # urlsplit: scheme=https, без userinfo/порта; hostname — точный
    # github.com + путь /Ainvain/jaicp_api_client(.git), example-домен или
    # placeholder <...>; посторонние хосты и обходы через .evil/@ отклоняются.

def test_public_repo_url_allowlist() -> None:
    assert _is_allowed_code_url("git+https://github.com/Ainvain/jaicp_api_client")
    assert _is_allowed_code_url("https://github.com/Ainvain/jaicp_api_client")
    assert not _is_allowed_code_url("https://github.com/other/repo")
    assert not _is_allowed_code_url("https://github.com/Ainvain/jaicp_api_client.git.evil.org")
    assert not _is_allowed_code_url("https://<host>@evil.org/x")
```
В `test_no_local_paths_or_real_hosts` использовать `_is_allowed_code_url(url)`
вместо локальной проверки `host_part.startswith(...)`.

Run: `uv run pytest tests/unit/test_manual_examples.py::test_public_repo_url_allowlist -q`
→ expect FAIL `NameError`/`ImportError` (функции нет).

**Реализация:**
- Добавить helper и тест в `test_manual_examples.py`.
- Заменить `<repo-url>` на `https://github.com/Ainvain/jaicp_api_client` в
  README, `getting-started.md` (`pip`/`uv`), `ci-recipes.md`.
- В `pyproject.toml` добавить `[project.urls]`: Homepage, Repository, Issues,
  Changelog на `https://github.com/Ainvain/jaicp_api_client` (и `/issues`,
  `/blob/main/CHANGELOG.md`).
- В `README.md` ссылки на `docs/manual/...`, `docs/README.md`, `LICENSE`,
  `CONTRIBUTING.md`, `SECURITY.md`, `CHANGELOG.md` сделать абсолютными
  GitHub-URL; внешний URL платформы uv/JAICP оставить.

Run: `uv run pytest tests/unit/test_manual_examples.py -q` → PASS; `wc -l
README.md` ≤ 150 (сейчас 84); `uv run pytest -m "not e2e" -q` → PASS.

**Коммит:** `docs(readme): use public repository url and project links`

---

### Task 2: Ruff одной версии и uv.lock в индексе

**Файлы:**
- создать `tests/unit/test_project_config.py`
- изменить `pyproject.toml`
- изменить `.pre-commit-config.yaml`
- изменить `.gitignore`
- добавить `uv.lock` (через `uv lock`)

**Тест сначала** (`tests/unit/test_project_config.py`):
```python
import subprocess
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HAS_REPO_CONFIG = (ROOT / ".pre-commit-config.yaml").is_file()
HAS_GIT = (ROOT / ".git").exists()


def test_ruff_versions_match() -> None:
    if not HAS_REPO_CONFIG:
        pytest.skip("конфигурация репозитория отсутствует в sdist")
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
    dev = pyproject["dependency-groups"]["dev"]
    ruff_spec = next(item for item in dev if item.startswith("ruff"))
    assert ruff_spec.startswith("ruff==")
    version = ruff_spec.split("==", 1)[1]
    pre_commit = (ROOT / ".pre-commit-config.yaml").read_text()
    assert f"rev: v{version}" in pre_commit


def test_uv_lock_is_tracked() -> None:
    if not HAS_GIT:
        pytest.skip("git-метаданные отсутствуют в sdist")
    result = subprocess.run(
        ["git", "ls-files", "--error-unmatch", "uv.lock"],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert result.returncode == 0
```

Run: `uv run pytest tests/unit/test_project_config.py -q` → expect FAIL:
`ruff_spec` не `==` и `test_uv_lock_is_tracked` падает, потому что `uv.lock`
не в индексе git (локальный файл уже существует).

**Реализация:**
- `pyproject.toml`: `ruff==0.17.8` в dev-группе.
- `.pre-commit-config.yaml`: `ruff-pre-commit` `rev: v0.17.8`; проверить
  установку хуков `uv run pre-commit run ruff --all-files` и
  `ruff-format` (тег должен существовать; при ошибке остановиться и
  сообщить).
- `.gitignore`: удалить строку `uv.lock`.
- Выполнить `uv lock`, затем `git add uv.lock` (в коммит задачи).
- При необходимости переформатировать файлы совместимо с обеими версиями
  (теперь версия одна).

Run: `uv run pytest tests/unit/test_project_config.py -q` → PASS; `uv lock
--check` → OK; `uv run pre-commit run --all-files` → Passed.

**Коммит:** `chore(deps): pin ruff and track uv.lock`

---

### Task 3: Sdist без markdown-документации, тесты с skip

**Файлы:**
- изменить `pyproject.toml`
- изменить `tests/unit/test_manual_examples.py`
- изменить `tests/unit/test_manual_reference.py`
- добавить проверку в `tests/unit/test_project_config.py`

**Тест сначала** (`tests/unit/test_project_config.py`):
```python
def test_sdist_config_excludes_docs_but_keeps_tests() -> None:
    cfg = tomllib.loads((ROOT / "pyproject.toml").read_text())
    sdist = cfg["tool"]["hatch"]["build"]["targets"]["sdist"]
    include = sdist["include"]
    exclude = sdist["exclude"]
    assert "/tests" in include
    assert "/src" in include
    assert "/README.md" in include
    assert "/docs" in exclude
    assert "/AGENTS.md" in exclude
    assert "/CHANGELOG.md" in exclude
```
И в `test_manual_examples.py`/`test_manual_reference.py` добавить в начало
после констант:
```python
import pytest

pytestmark = pytest.mark.skipif(
    not MANUAL_DIR.exists(), reason="docs/manual отсутствует в sdist"
)
```
(в `test_manual_reference.py` `MANUAL_DIR = REFERENCE_DIR` или проверять
`REFERENCE_DIR.exists()`).

Run: `uv run pytest tests/unit/test_project_config.py -q` → expect FAIL:
нет `[tool.hatch.build.targets.sdist]`.

**Реализация:**
- `pyproject.toml`:
  ```toml
  [tool.hatch.build.targets.sdist]
  include = ["/src", "/tests", "/README.md", "/LICENSE", "/pyproject.toml", "/uv.lock"]
  exclude = [
    "/docs", "/AGENTS.md", "/CHANGELOG.md", "/.pre-commit-config.yaml",
    "/.secrets.baseline", "/.github",
  ]
  ```
  (после R10 в include добавится `/mcp_server`; отдельной задачей R10).
- Добавить skipif в manual-тесты.
- Проверить упаковку:
  `uv build --out-dir <temp-dir>/release-build`; разбор архива:
  sdist содержит `src`, `tests`, `README.md`, `LICENSE`, `pyproject.toml`,
  не содержит `docs/`, `AGENTS.md`, `CHANGELOG.md`, `*.md` кроме
  `README.md`; hatchling принудительно включает корневой `.gitignore` —
  это допустимо (не является документацией и не содержит секретов); wheel
  содержит только `jaicp_api_client` (+позже `mcp_server`) и
  `*.dist-info`, без тестов/docs.
- Проверить тесты из sdist: распаковать sdist в `<temp-dir>`, из корня
  распаковки запустить `<абсолютный путь к корню репозитория>/.venv/bin/python
  -m pytest -m "not e2e" -q` с `PYTHONPATH=<temp-dir>/extracted/src`
  (интерпретатор и dev-зависимости из окружения репозитория) → все тесты
  проходят; manual-тесты и repo-config тесты пропущены (`skipped`), e2e
  пропущены.
- `uv run pytest tests/unit/test_project_config.py -q` → PASS.

Run: `uv run pytest -m "not e2e" -q` → PASS; проверка sdist/wheel выше.

**Коммит:** `build: exclude docs from sdist and keep runnable tests`

---

### Task 4: CI и файлы сообщества

**Файлы:**
- создать `.github/workflows/ci.yml`
- создать `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`
- изменить `README.md`
- изменить `CHANGELOG.md`
- добавить проверки в `tests/unit/test_project_config.py`

**Тест сначала** (`tests/unit/test_project_config.py`):
```python
def test_community_files_and_ci_present() -> None:
    if not HAS_REPO_CONFIG:
        pytest.skip("общественные файлы и CI отсутствуют в sdist")
    for name in ("CONTRIBUTING.md", "SECURITY.md", "CODE_OF_CONDUCT.md"):
        assert (ROOT / name).is_file()
    workflow = ROOT / ".github/workflows/ci.yml"
    assert workflow.is_file()
    text = workflow.read_text(encoding="utf-8")
    for needle in ("ruff format --check", "ruff check", "mypy",
                   "pytest -m \"not e2e\"", "uv sync --all-extras --frozen",
                   "SKIP=no-commit-to-branch pre-commit run --all-files", "uv build"):
        assert needle in text
    assert "publish" not in text.lower()
    assert "pypi" not in text.lower()
```

Run: FAIL (файлов нет).

**Реализация:**
- `.github/workflows/ci.yml`: триггеры push main/pull_request,
  `permissions: contents: read`, matrix Python 3.12/3.13, `ubuntu-latest`,
  checkout@v4, `astral-sh/setup-uv@v5` с `python-version` и cache;
  шаги `uv sync --all-extras --frozen`, ruff format --check, ruff check,
  mypy, pytest -m "not e2e" -q, `SKIP=no-commit-to-branch pre-commit
  run --all-files --show-diff-on-failure`, `uv build`. Без публикации.
- `CONTRIBUTING.md`: требования Python 3.12+/uv, команды проверок, ссылки
  на `docs/conventions/development.md` и `docs/conventions/git.md`, PR
  (что/зачем/как проверено/риски), тесты/e2e, запрет секретов и локальных
  материалов.
- `SECURITY.md`: поддерживаемые версии `0.0.x` (pre-alpha), приватное
  сообщение об уязвимостях через GitHub Security Advisories, не публиковать
  секреты/детали в issues, область (клиент, MCP после R10).
- `CODE_OF_CONDUCT.md`: Contributor Covenant 2.1 на русском, ссылка на
  оригинал, контакт через maintainers в GitHub без реальных email.
- `README.md`: добавить раздел «Участие» со ссылками на `CONTRIBUTING.md` и
  `SECURITY.md` (абсолютные GitHub-URL), сохранить ≤150 строк.
- `CHANGELOG.md`: записи в `[Unreleased]` о CI, lock-файле, sdist,
  community-файлах и реальных URL.

Run: `uv run pytest tests/unit/test_project_config.py -q` → PASS;
`uv run pre-commit run --files .github/workflows/ci.yml` → Passed
(`check-yaml`); `wc -l README.md` ≤ 150.

**Коммит:** `ci: add github actions checks and community files`

---

### Task 5: Финальная проверка плана

- `uv run ruff format --check .` → clean
- `uv run ruff check .` → clean
- `uv run mypy` → clean
- `uv run pytest -m "not e2e" -q` → PASS
- `uv run pre-commit run --all-files` → Passed (на ветке; `no-commit-to-branch`
  проходит, т.к. ветка не main)
- `uv build --out-dir <temp-dir>/release-build` и проверка состава sdist/
  wheel + прогон тестов из распакованного sdist (команда из Task 3)
- `git status --short` → пусто; независимый субагент-ревьювер проверяет дифф
  ветки и даёт вердикт.
