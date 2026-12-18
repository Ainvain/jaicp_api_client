# jaicp-api-client

Python-клиент и MCP-сервер для платформы [JAICP](https://help.cloud.just-ai.com/jaicp/) (Just AI).

## Что покрывает

- Публичный API платформы `/api/v1/*`: проекты, каналы, чат, отчёты.
- API веб-интерфейса (editorbe, restapi): публикация кода, деплой с автотестами, логи. Без него часть операций платформы недоступна.
- MCP-сервер: те же операции как инструменты для AI-агентов.

Клиент рассчитан на облачную JAICP и на on-prem без доступа в интернет: адрес платформы, CA-бандл, прокси и таймауты настраиваются, телеметрии нет.

## Статус

Pre-alpha (0.0.1): зафиксированы соглашения и каркас проекта. Планы этапов — в `docs/plans/`, принятые решения — в `docs/adr/`.

## Установка

```bash
pip install jaicp-api-client
```

Публикация в PyPI запланирована после первого рабочего релиза.

## Разработка

Нужны Python 3.12+ и [uv](https://docs.astral.sh/uv/).

```bash
uv sync --all-extras
uv run ruff format .
uv run ruff check .
uv run mypy
uv run pytest -m "not e2e"
```

E2E-тесты обращаются к реальному инстансу и включаются переменными `JAICP_BASE_URL` и `JAICP_TOKEN` (или `JAICP_EMAIL` + `JAICP_PASSWORD`); для корпоративного TLS — `JAICP_CA_BUNDLE`.

## Документация

`docs/README.md` — индекс: соглашения разработки, ADR, база знаний о платформе, планы.

## Лицензия

MIT, см. `LICENSE`.
