# R8. Выбор аккаунта — план

- Статус: done
- Дата: 2026-12-19
- Ревизия: 3 (по ревью плана: убран локальный путь из T10, уточнены
  ожидания `repr`, добавлен `public-api.md`, раздроблены крупные задачи,
  уточнены проверки кэша/типов/экспортов/E2E; детализированы before-валидаторы
  T2 и предварительный кэш в T6)
- Ревьювер: ревьювер планов (субагент)
- Ревью кода: approved (2026-12-19, отдельный финальный субагент)
- Вердикт: approved (2026-12-19, ревизия 3)
- Ветка: `feat/r8-account-selection` (правки на месте, в корне репозитория)
- Базовая ветка: `main`
- Дизайн: `docs/plans/2026-12-19-r8-account-selection-design.md`
- Команда тестов: `uv run pytest -m "not e2e" -q`

## Цель

Реализовать список доступных аккаунтов (`WebClient.accounts.list()`), явное
переключение активного аккаунта веб-сессии с возвратом
(`WebClient.accounts.switch()`), обновление кэша `AccountResolver`,
типизированную ошибку `AccountSwitchError`, unit/E2E-тесты и документацию.
Вне рамок: управление аккаунтами/ролями, публичный API платформы, Chat API
(R9), автоматическое переключение; версия остаётся `0.0.1`, записи — в
`[Unreleased]`.

## Архитектура (кратко)

- `errors.py` — `AccountSwitchError`.
- `web/models.py` — `Account` (алиас `AccountRef`), `UserData.accounts`.
- `web/account.py` — кэш сессии и внутренние `_session`/`_invalidate`/`_is_explicit`.
- `web/accounts.py` — `AccountService` (`list`, `switch`, замок, `product`).
- `web/client.py`, `web/__init__.py`, корневой `__init__.py` — привязка и экспорты.
- `tests/e2e/test_r8_e2e.py` — облачный E2E; документация и база знаний.

## Задачи

### T1. Ошибка `AccountSwitchError`

- Файлы: `src/jaicp_api_client/errors.py`, `tests/unit/test_errors.py`
- Тест сначала (`tests/unit/test_errors.py`):
  ```python
  def test_account_switch_error_hides_ids() -> None:
      exc = AccountSwitchError(
          "Активный аккаунт не совпал",
          requested_account_id=1001,
          actual_account_id=2002,
      )
      assert isinstance(exc, JaicpError)
      assert exc.requested_account_id == 1001
      assert exc.actual_account_id == 2002
      assert str(exc) == "Активный аккаунт не совпал"
      assert "1001" not in repr(exc) and "2002" not in repr(exc)
  ```
  Run: `uv run pytest tests/unit/test_errors.py -q` → FAIL: `ImportError`
  (класса нет).
- Реализация (`errors.py`, рядом с `ReportParseError`): класс
  `AccountSwitchError(JaicpError)` с
  `__init__(self, message: str, *, requested_account_id: int, actual_account_id: int)`;
  вызывает `super().__init__(message)`, сохраняет атрибуты; стандартный
  `repr` Exception содержит только сообщение класса и текст без id.
- Run: `uv run pytest tests/unit/test_errors.py -q` → PASS.
- Коммит: `feat(web): add account switch error`

### T2. Модель `Account` и `UserData.accounts`

- Файлы: `src/jaicp_api_client/web/models.py`, `tests/unit/test_web_models.py`
- Тест сначала:
  - полный ответ `check-authorized` с элементом `accounts[]`: поля
    `account_id`, `account_short_name`, `account_owner`,
    `account_verification_status`, `country_iso_code`, `permissions`,
    `features`, `groups` (например `[{"id": 1, "name": "g"}]`) разбираются и
    проверяются значениями;
  - минимальный `{"accountId": 1001}`: `account_short_name is None`,
    `permissions/features/groups == []`, `is_current is False`;
  - `accounts: null`, `permissions: null`, `features: null`, `groups: null` →
    `[]`; `groups: ["group-a"]` принимается как произвольный JSON-элемент;
  - `accountId`: `True`, `0`, `-1`, `"1001"`; `accountOwner`: `1`, `0`,
    `"true"`; `permissions: ["ok", 1]`, `features: "x"`,
    `groups: {"a": 1}`, `accounts: "x"` → `ModelDecodeError` без значений;
  - входящие `"isCurrent": true` и `"is_current": true` игнорируются:
    `is_current is False`, в `model_extra` их нет;
  - `repr(account)`/`str(account)` == `"Account(is_current=False)"`, нет id,
    имени, прав, features, groups, `model_extra`;
  - `AccountRef is Account`.
  Run: `uv run pytest tests/unit/test_web_models.py -q` → FAIL (`ImportError`
  или падение разбора).
- Реализация (`web/models.py`): `Account` по таблице полей дизайна;
  `account_id` — `field_validator("account_id", mode="before")`, который
  до приведения проверяет `isinstance(value, int) and not isinstance(value, bool)
  and value > 0` (строка `"1001"`, `bool`, `<= 0` отклоняются);
  `account_owner` — `field_validator(mode="before")`: только `None` или
  `isinstance(value, bool)` (строки/числа отклоняются до lax-приведения);
  `permissions`/`features` — `field_validator(mode="before")` нормализует
  `None` в `[]` и проверяет `list` из `str`; `groups` — `list[Any]`,
  `field_validator(mode="before")` нормализует `None` в `[]` и требует
  `list` (комментарий, что форма элементов не проверена);
  `model_validator(mode="before")` удаляет `isCurrent`/`is_current` из
  входного dict; `AccountRef = Account`; у `UserData` поле
  `accounts: list[Account] = Field(default_factory=list)` и
  `field_validator("accounts", mode="before")`, нормализующий `None` в `[]`
  и требующий `list`; `__repr__`/`__str__` только
  `Account(is_current=...)`.
- Run: `uv run pytest tests/unit/test_web_models.py -q` → PASS, прежние тесты
  `AuthorizedSession`/`EnvVar` зелёные.
- Коммит: `feat(web): extend account models`

### T3. Кэш сессии в `AccountResolver`

- Файлы: `src/jaicp_api_client/web/account.py`, `tests/unit/test_web_account.py`
- Тест сначала:
  - `resolve()` делает один `check-authorized` и кэширует id; параллельные
    вызовы ждут один запрос; ошибка не кэшируется;
  - `_session()` возвращает `AuthorizedSession` с `accounts`;
  - `_session(force=True)` перечитывает `check-authorized` и обновляет кэш;
  - `_invalidate()` сбрасывает кэш: следующий `resolve()` делает новый запрос;
  - после `_invalidate()` ошибка `check-authorized` не кэшируется;
  - `_is_explicit` истинно при `account_id=777`, `resolve()` не делает запрос;
  - явный `account_id` валидируется (`bool`, 0, -1 → `ConfigurationError`).
  Run: `uv run pytest tests/unit/test_web_account.py -q` → FAIL (нет
  `_session`/`_is_explicit`).
- Реализация (`web/account.py`): хранить `_session_cache: AuthorizedSession | None`;
  `_session(force=False)` под `asyncio.Lock` возвращает кэш или делает
  `GET /api/accountsadmin/c/authorization/check-authorized` и `parse_into`;
  `resolve()` при явном id возвращает его, иначе `_session().user_data.account_id`;
  `_invalidate()` обнуляет кэш; свойство `_is_explicit`.
- Run: `uv run pytest tests/unit/test_web_account.py -q` → PASS.
- Коммит: `refactor(web): cache authorized session in account resolver`

### T4. `AccountService.list()`

- Файлы: `src/jaicp_api_client/web/accounts.py`,
  `tests/unit/test_web_accounts.py`
- Тест сначала:
  - `list()` вызывает `GET /api/accountsadmin/c/authorization/check-authorized`
    и возвращает аккаунты в порядке платформы с `is_current=True` у
    `accountId == userData.accountId` (один, несколько, дубликаты);
  - если активного id нет в `accounts[]` или список пуст/`null`, в конец
    добавляется синтезированный `Account(account_id=active, is_current=True)`;
  - конструктор отклоняет `product` не-строку, `""`, `" jaicp"`, `"jaicp "`,
    `"jai cp"`, `"jaicp\n"` через `ConfigurationError` без запроса;
  - после предварительного `resolve()` вызов `list()` делает свежий
    `check-authorized`: при изменении активного id на платформе `list()`
    помечает новый, а последующий `resolve()` возвращает новый id (кэш
    обновлён поведенчески, без проверки вызова внутреннего метода);
  - при `WebClient` с явным `account_id=777` `list()` читает
    `check-authorized`, помечает активный аккаунт сессии, а `resolve()` после
    `list()` по-прежнему возвращает `777`;
  - ошибка `check-authorized` (`500`) пробрасывается без заполнения кэша.
  Run: `uv run pytest tests/unit/test_web_accounts.py -q` → FAIL (`ImportError`).
- Реализация (`web/accounts.py`): `AccountService(transport, resolver, *,
  product="jaicp")` с `_validate_product` (непустая строка без `isspace()` и
  `Cc`); `list()` под замком сервиса берёт `_session(force=True)`, строит
  `list[Account]` с `model_copy(update={"is_current": ...})`, добавляет
  синтезированный активный при отсутствии.
- Run: `uv run pytest tests/unit/test_web_accounts.py -q` → PASS.
- Коммит: `feat(web): list available accounts`

### T5. `AccountService.switch()` — валидация и успешный путь

- Файлы: `src/jaicp_api_client/web/accounts.py`,
  `tests/unit/test_web_accounts.py`
- Тест сначала:
  - валидация до запроса: `account_id` `True`/0/-1/строка →
    `ConfigurationError`; `product` override (`" jaicp"`, пустая строка) →
    `ConfigurationError`;
  - успех: один `POST /api/accountsadmin/c/authorization/select-account` с
    JSON `{"accountId": 2002, "product": "jaicp"}`, затем
    `check-authorized`; возвращается активный `Account(is_current=True)`,
    `await resolver.resolve() == 2002`;
  - `switch(2002, product="other")` отправляет `product: "other"`;
  - явный `account_id` у `WebClient` → `ConfigurationError` без запросов.
  Run: `uv run pytest tests/unit/test_web_accounts.py -q` → FAIL
  (`AttributeError`/`AssertionError`).
- Реализация (`web/accounts.py`): `switch(account_id, *, product=None)` —
  валидация, проверка `resolver._is_explicit`, выбор и проверка product,
  POST, при 2xx `resolver._invalidate()`, `_session(force=True)`, поиск
  активного аккаунта и возврат `Account(is_current=True)` (синтез при
  отсутствии в списке).
- Run: `uv run pytest tests/unit/test_web_accounts.py -q` → PASS.
- Коммит: `feat(web): switch active account`

### T6. `switch()` — ошибки, несовпадение и кэш

- Файлы: `src/jaicp_api_client/web/accounts.py`,
  `tests/unit/test_web_accounts.py`
- Тест сначала:
  - предварительно заполнить кэш через `await resolver.resolve()`;
    `select-account` → `403` (`AuthenticationError`): только POST,
    `check-authorized` не вызывается, `resolve()` остаётся прежним;
  - `select-account` → `500`/`TransportError`: ошибка проброшена, кэш сброшен
    (следующий `resolve()` делает `check-authorized`);
  - `select-account` → `200`, `check-authorized` → `500`: ошибка проброшена,
    кэш сброшен, следующий `resolve()` повторяет `check-authorized`;
  - `check-authorized` после 200 вернул другой `accountId` →
    `AccountSwitchError` с `requested_account_id`/`actual_account_id`, без
    id в `str`/`repr`; последующий `resolve()` возвращает фактический id
    платформы (кэш обновлён фактическим ответом).
  Run: `uv run pytest tests/unit/test_web_accounts.py -q` → FAIL
  (`AccountSwitchError` не поднимается/кэш неверен).
- Реализация (`web/accounts.py`): обработка `ApiError`: `ServerError` →
  `_invalidate()` + проброс; прочие `ApiError` → проброс без invalidate;
  `TransportError` → `_invalidate()` + проброс; после 2xx ошибка
  `check-authorized` оставляет кэш пустым; при несовпадении — `AccountSwitchError`
  после обновления кэша фактической сессией.
- Run: `uv run pytest tests/unit/test_web_accounts.py -q` → PASS.
- Коммит: `fix(web): handle account switch failures`

### T7. `list()`/`switch()` — блокировка вызовов

- Файлы: `src/jaicp_api_client/web/accounts.py`,
  `tests/unit/test_web_accounts.py`
- Тест сначала: два параллельных вызова `switch()`/`list()` с обработчиком,
  который спит и считает активные запросы, не перекрываются (максимум 1);
  после ошибки в первом вызове второй проходит (замок освобождён). Тест
  проверяет поведение через порядок/перекрытие запросов, не приватные поля.
- Реализация: один `asyncio.Lock` сервиса вокруг тела `list()` и `switch()`
  (включая валидацию/сетевые вызовы); `switch()` не блокирует другие сервисы
  — это фиксируется docstring.
- Run: `uv run pytest tests/unit/test_web_accounts.py -q` → PASS.
- Коммит: `fix(web): serialize account operations`

### T8. Привязка `WebClient.accounts`

- Файлы: `src/jaicp_api_client/web/client.py`, `tests/unit/test_web_client.py`
- Тест сначала: `WebClient(...).accounts` — `AccountService` с тем же
  транспортом и резолвером в `__init__` и `from_transport`; явный
  `account_id=777` → `accounts.switch()` даёт `ConfigurationError` без
  запроса; `accounts.list()` идёт с `Product: botadmin` и путём
  `check-authorized`.
  Run: `uv run pytest tests/unit/test_web_client.py -q` → FAIL
  (`AttributeError`).
- Реализация (`web/client.py`): импорт `AccountService`, аннотация
  `accounts: AccountService`, привязка в `_bind_services`.
- Run: `uv run pytest tests/unit/test_web_client.py -q` → PASS.
- Коммит: `feat(web): bind accounts service to web client`

### T9. Экспорты публичного API

- Файлы: `src/jaicp_api_client/web/__init__.py`,
  `src/jaicp_api_client/__init__.py`, `tests/unit/test_package.py`
- Тест сначала: `test_r8_public_api_is_exported`: все четыре имени
  `Account`, `AccountRef`, `AccountService`, `AccountSwitchError` есть и в
  корневом `jaicp_api_client.__all__` с атрибутами, и в
  `jaicp_api_client.web.__all__` с атрибутами.
  Run: `uv run pytest tests/unit/test_package.py -q` → FAIL.
- Реализация: импортировать `Account`, `AccountRef`, `AccountService` из web
  и `AccountSwitchError` из errors; добавить в оба `__all__` в алфавитном
  порядке; старые экспорты сохранить.
- Run: `uv run pytest tests/unit/test_package.py -q` → PASS.
- Коммит: `feat(web): export account selection api`

### T10. E2E-сценарий R8

- Файлы: `tests/e2e/test_r8_e2e.py`
- Тест сначала/сразу E2E:
  - `test_accounts_list_and_switch_e2e`, маркер `e2e`,
    `_require("JAICP_BASE_URL", "JAICP_EMAIL", "JAICP_PASSWORD")`;
  - создать один `httpx.AsyncClient` с `base_url` веб-контура, `WebSessionAuth`,
    `HttpTransport.from_config(..., contour="web", auth=auth,
    default_headers={"Product": "botadmin"}, client=client)`,
    `WebClient.from_transport(transport)`; в `finally` при
    `auth.is_authenticated` вызвать `await auth.logout(client)` для того же
    `client`, затем `await client.aclose()`;
  - `accounts = await web.accounts.list()`: список непуст, минимум один
    `is_current`; сохранить `original` (текущий); клиент создан без явного
    `account_id`;
  - `switched = await web.accounts.switch(original.account_id)`: `is_current`,
    совпадение `account_id`, `await web.account_id() == original.account_id`;
  - `other = next((a for a in accounts if not a.is_current), None)`;
    если `other` есть: переключиться на него, проверить `is_current`/новый
    `account_id`, затем вернуть исходный в `finally` (при активном исходном
    исключении подавить ошибку восстановления, без него — не подавлять) и
    проверить `await web.account_id()`;
  - недоступный аккаунт:
    `unavailable_id = max(a.account_id for a in accounts) + 1`;
    `pytest.raises(AuthenticationError)` на `switch(unavailable_id)`;
    `await web.account_id()` не изменился; `list()` по-прежнему содержит
    исходный активный;
  - идентификаторы/имена/сырые ответы не печатать; временных ресурсов нет;
    комментарий о том, что ветка другого аккаунта условна из-за одноаккаунтной
    учётки.
  Run: при заданных `JAICP_*` — `uv run pytest tests/e2e/test_r8_e2e.py -m e2e -q`
  → PASS; без них — `skipped`.
- Готово, когда: E2E зелёный на облаке.
- Коммит: `test(web): add account selection e2e`

### T11. База знаний по аккаунтам

- Файлы: `docs/knowledge/web-api.md`, `docs/knowledge/public-api.md`
- Изменения: в `web-api.md` добавить факты `check-authorized`
  (`userData.accounts`, поля элемента), `select-account` (тело,
  `x-xsrf-token`, `product: "jaicp"`, `200` с пустым телом и
  `SELECTED_ACCOUNT`, `403 accountsadmin.user.access.forbidden`), отметки
  «повторный выбор текущего — проверено», «переход на другой аккаунт —
  требует проверки»; в `public-api.md` актуализировать раздел «Управление
  аккаунтом» (только веб-сессия, проверенные факты, список и переключение,
  ограничение E2E/on-prem).
- Проверка: `wc -l docs/knowledge/web-api.md` (≤150); `uv run pre-commit run --all-files`.
- Коммит: `docs(knowledge): document account selection`

### T12. Карта платформы и roadmap

- Файлы: `docs/knowledge/platform.md`, `docs/plans/roadmap.md`
- Изменения: в `platform.md` уточнить строку о сессии/аккаунтах (список из
  `check-authorized`, явный `select-account`, отдельная учётная запись для
  автоматизации; проверено облако 2026-12-19, переход на другой аккаунт —
  требует проверки); в `roadmap.md` отметить R8 готовым с оговоркой об
  ограничении E2E и обновить строку «Обновлён».
- Проверка: `uv run pre-commit run --all-files`.
- Коммит: `docs(plans): mark account selection stage done`

### T13. README и CHANGELOG

- Файлы: `README.md`, `CHANGELOG.md`
- Изменения: в раздел веб-контура README добавить пример `accounts.list()`,
  `accounts.switch()`, ограничение явного `account_id`, `product="jaicp"`,
  предупреждение о последнем аккаунте сессии/параллельной работе и
  ограничении E2E; в `[Unreleased]` CHANGELOG добавить пункты R8.
- Проверка: `uv run pre-commit run --all-files`.
- Коммит: `docs(web): document account selection in readme`

### T14. Финальная проверка и статусы

- Файлы: `docs/plans/2026-12-19-r8-account-selection-plan.md`,
  `docs/plans/2026-12-19-r8-account-selection-design.md`
- Шаги: полный прогон
  `uv run ruff format --check . && uv run ruff check . && uv run mypy && uv run pytest -m "not e2e" -q && uv run pre-commit run --all-files`;
  полный E2E на облаке `uv run pytest tests/e2e -m e2e -q` при заданных в
  окружении переменных `JAICP_*` (без вывода секретов). Обновить статусы
  плана/дизайна на `done`/`approved` и вердикт ревью кода после аппрува.
- Ожидается: `All checks passed!`, `Success: no issues found`, тесты
  `passed`, все хуки `Passed`; рабочее дерево чистое.
- Коммит: `docs(plans): mark account selection plan done`
