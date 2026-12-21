# Документация

Индекс документов проекта. Правила ведения — `conventions/docs.md`.

## Разделы

| Раздел | Что внутри |
|---|---|
| [`conventions/development.md`](conventions/development.md) | стек, структура, типизация, тесты, проверки |
| [`conventions/git.md`](conventions/git.md) | ветки, коммиты, PR, релизы |
| [`conventions/agents.md`](conventions/agents.md) | цикл агентской разработки, роли ревью, критерии готовности |
| [`conventions/review-lessons.md`](conventions/review-lessons.md) | договорённости и «грабли» ревью, повторяющиеся паттерны находок |
| [`conventions/docs.md`](conventions/docs.md) | как вести эту документацию |
| [`adr/README.md`](adr/README.md) | принятые архитектурные решения и шаблон |
| [`manual/README.md`](manual/README.md) | руководство пользователя: главы с примерами и справочник API |
| [`knowledge/README.md`](knowledge/README.md) | справочник проверенных фактов о платформе |
| [`plans/README.md`](plans/README.md) | формат дизайнов и планов этапов |

## Порядок чтения для агента

1. `AGENTS.md` в корне — операционные правила.
2. `conventions/development.md` и `conventions/git.md` — как писать и коммитить.
3. `conventions/agents.md` — как вести этап и получать ревью.
4. `knowledge/` — что уже известно о платформе.
5. `plans/` — что делается сейчас и что уже решено.

## Правило источника

Любое утверждение в коде, комментарии или документе должно опираться на документ в этом каталоге либо на публичную документацию платформы. Внешние локальные материалы в репозиторий не проникают: знание переносится отдельным документом.
