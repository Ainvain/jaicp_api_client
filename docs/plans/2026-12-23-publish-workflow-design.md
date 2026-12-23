# Публикация в PyPI по тегу — дизайн

- Статус: approved
- Ревизия: 2 (по ревью плана: исключение test_publish_workflow_is_safe
  из sdist через skip-guard, установка uv в publish-job, раздел
  «Альтернативы», обновление порядка релиза в git.md, конкретные SHA и
  проверяемые команды, Python 3.12 в build-job, SKIP=no-commit-to-branch)
- Дата: 2026-12-23
- Ревьювер: ревьювер планов (субагент)
- Ревью кода: approved (2026-12-23, независимый субагент)
- Вердикт: approved (2026-12-23, ревизия 2)

## Цель

Добавить workflow GitHub Actions, который публикует пакет в PyPI по тегу
`vX.Y.Z` через Trusted Publishing (OIDC) без API-токенов PyPI, с ручным
подтверждением релиза через environment `pypi` и закреплёнными на SHA
действиями.

## Границы (что не входит)

- Создание тега, GitHub Release и первая фактическая публикация — ручные
  действия после слияния ветки.
- Настройка репозитория и PyPI в веб-интерфейсе (rulesets, environment
  `pypi`, Trusted Publisher, secret scanning) — ручные действия владельца;
  workflow должен совпадать с выбранными полями: owner `Ainvain`,
  repository `jaicp_api_client`, workflow `publish.yml`, environment `pypi`,
  deployment tags `v*`.
- Workflow публикации в TestPyPI, автообновление версии/CHANGELOG и
  подпись тегов не входят.
- Существующий `.github/workflows/ci.yml` не меняется.

## Решение

- Новый файл `.github/workflows/publish.yml`:
  - триггер — `push` тегов `v*`; на первом шаге сборки тег сверяется с
    `project.version` из `pyproject.toml` (ожидается `v<version>`), иначе
    job падает до сборки и публикации;
  - `permissions: contents: read` на уровне workflow;
  - job `build` без доступа к OIDC: Python 3.12 (минимальная поддерживаемая
    версия; 3.13 проверяется в `ci.yml` на `main`), checkout с
    `persist-credentials: false`, установка uv (`version: latest-known`,
    `require-checksums: true`, `enable-cache: false`),
    `uv sync --all-extras --frozen`, `ruff format --check`, `ruff check`,
    `mypy`, `pytest -m "not e2e"`, `pre-commit` с
    `SKIP=no-commit-to-branch`, `uv build`, проверка содержимого wheel и
    sdist (нет `docs/`, `.github/`, `AGENTS.md`, `CHANGELOG.md`; среди
    markdown только `README.md`; в wheel только пакеты
    `jaicp_api_client` и `mcp_server` и `.dist-info`; в sdist есть
    `src/jaicp_api_client`, `mcp_server`, `tests`), smoke-импорт wheel и
    sdist, выгрузка `dist` артефактом;
  - job `publish` (`needs: build`, `environment: pypi`,
    `permissions: id-token: write`): без checkout, устанавливает uv
    (`version: latest-known`, `require-checksums: true`,
    `enable-cache: false`), скачивает артефакт, генерирует PEP 740
    attestations (`astral-sh/attest-action`) и запускает
    `uv publish --trusted-publishing always`;
  - все `uses:` закреплены на полных SHA с комментарием версии:
    `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1` (v7.0.1),
    `astral-sh/setup-uv@1db35dd8eee11c5894872e0b383ae6c406cf738d` (v10.4.0),
    `actions/upload-artifact@043fb46d1a93c77aae656e7c1c64a875d1fc6a0a` (v7.0.1),
    `actions/download-artifact@3e5f45b2cfb9172054b4087a40e8e0b5a5461e7c` (v8.0.1),
    `astral-sh/attest-action@feb3cb0c981e24ce823147a4d0027be06c8276d5` (v0.0.8);
  - токены PyPI в секретах не используются и не упоминаются.
- `tests/unit/test_project_config.py`: тест `test_publish_workflow_is_safe`
  с `HAS_REPO_CONFIG` skip-guard (как остальные тесты файла; `.github` нет
  в sdist) проверяет наличие и ключевые свойства `publish.yml`: триггер на
  теги `v*`, `contents: read` на верхнем уровне, `id-token: write` именно
  в job `publish`, environment `pypi` в job `publish`,
  `persist-credentials: false` в job `build`, SHA-пины всех `uses:`,
  отсутствие обращений к secrets и токенов PyPI в workflow, наличие проверок,
  сборки и `--trusted-publishing always`/`=always`.
- Документация: README, `docs/manual/getting-started.md`,
  `docs/conventions/git.md` (цепочка релиза: версия и CHANGELOG → тег
  `vX.Y.Z` на `main` → push тега запускает `publish.yml` → подтверждение
  environment `pypi` → пакет в PyPI), `CHANGELOG.md`,
  `docs/plans/roadmap.md` (R11 — «частично готов»), шапка плана/дизайна.

## Влияние на публичный API

Нет: меняются только CI-workflow, тесты конфигурации и документация.

## Альтернативы

- **API-токен PyPI в secret** — отклонён: долгоживущий секрет, который
  нужно ротировать и защищать; Trusted Publishing выдаёт короткоживущий
  OIDC-credential и не требует секретов.
- **`pypa/gh-action-pypi-publish`** — валидный вариант со встроенными
  attestations; отклонён в пользу `uv publish`, потому что проект уже
  использует uv для сборки и проверок и так меньше отдельных инструментов
  в релизном конвейере.
- **Публикация из одного job `build` + `publish` без разделения** —
  отклонена: `id-token: write` получил бы и шаг сборки/тестов, что
  расширяет поверхность supply-chain атаки. Выбран вариант отдельного
  job `publish` с environment `pypi` и ручным подтверждением.

## Риски

- Несовпадение полей Trusted Publisher на PyPI и workflow приведёт к отказу
  публикации; поля перечислены в README-инструкции для владельца.
- Тег на коммите, не прошедшем CI, всё равно требует зелёных проверок в
  job `build`, но дополнительные правила защиты тегов настраиваются в GitHub.
- `astral-sh/attest-action` находится в ранней стадии (`0.0.x`) и может
  менять поведение между версиями; SHA-пин и явная версия снижают риск,
  обновление выполняется отдельным PR.
- `uv publish` и `attest-action` должны поддерживать PEP 740 attestations;
  выбранные версии это поддерживают.

## Критерии успеха

- Тест `test_publish_workflow_is_safe` проходит; полный набор unit-тестов
  зелёный.
- `pre-commit` (включая `check-yaml`) проходит; YAML workflow валиден.
- Workflow содержит только SHA-пины и не использует секреты.
- Документация не утверждает, что публикация отложена.
