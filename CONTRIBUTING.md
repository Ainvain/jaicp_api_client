# Участие в разработке

Спасибо за интерес к проекту. Ниже — минимальные правила, чтобы изменение
было легко проверить и принять.

## Окружение

Нужны Python 3.12+ и [uv](https://docs.astral.sh/uv/). Установка зависимостей
и extra `mcp`:

```bash
git clone https://github.com/Ainvain/jaicp_api_client
cd jaicp_api_client
uv sync --all-extras --frozen
```

## Проверки перед PR

```bash
uv run ruff format .
uv run ruff check .
uv run mypy
uv run pytest -m "not e2e"
uv run pre-commit run --all-files
```

E2E-тесты требуют доступ к экземпляру JAICP и переменные `JAICP_*`:
без них они штатно пропускаются. Подробные соглашения — в
[`docs/conventions/development.md`](https://github.com/Ainvain/jaicp_api_client/blob/main/docs/conventions/development.md)
и
[`docs/conventions/git.md`](https://github.com/Ainvain/jaicp_api_client/blob/main/docs/conventions/git.md).

## Pull request

- Ветка от `main`, короткоживущая; коммиты — Conventional Commits 1.0,
  заголовки на английском до 72 символов.
- В описании PR — что изменено, зачем, как проверено (команды и результат) и
  риски/обратная совместимость.
- Публичный API расширяйте аддитивно; ломающие изменения — только через
  дизайн/ADR и повышение версии по SemVer.
- Документация и тесты меняются в том же PR, что и поведение.

## Безопасность и данные

Не коммитьте токены, пароли, cookie, HAR, `.env`, локальные пути и реальные
идентификаторы аккаунтов/проектов. В примерах и тестах используйте заглушки
(`<token>`, `<host>`, `example.invalid`). Об уязвимостях сообщайте по
[SECURITY.md](https://github.com/Ainvain/jaicp_api_client/blob/main/SECURITY.md),
а не в публичный issue.
