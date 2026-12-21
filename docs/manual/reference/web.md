# Веб-клиент и аккаунты

### WebClient

Клиент недокументированного веб-API JAICP (`editorbe`, `integrationadapter`).

Методы:

- `from_transport(transport: HttpTransport, *, account_id: int | None = None, auto_apply_envvars: bool = False) -> WebClient` — Создать клиент поверх готового транспорта.
- `async account_id() -> int` — Вернуть `accountId` текущей сессии (явный или из `check-authorized`).
- `async aclose() -> None` — Закрыть транспорт, если клиент создал его сам.

### AccountResolver

Лениво определяет `accountId` из `check-authorized` и кэширует его.

Методы:

- `async resolve() -> int` — Вернуть идентификатор аккаунта текущей сессии.

### AccountService

Список доступных аккаунтов и явное переключение активного аккаунта.

Методы:

- `async list() -> list[Account]` — Вернуть аккаунты, доступные пользователю, в порядке платформы.
- `async switch(account_id: int, *, product: str | None = None) -> Account` — Переключить активный аккаунт веб-сессии.

### Account

Доступный пользователю аккаунт из `check-authorized`.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `account_id` | `int` | да | идентификатор аккаунта |
| `account_short_name` | `str \| None` | нет | короткое имя аккаунта |
| `account_owner` | `bool \| None` | нет | владелец аккаунта |
| `account_verification_status` | `str \| None` | нет | статус верификации аккаунта |
| `country_iso_code` | `str \| None` | нет | код страны |
| `permissions` | `list[str]` | нет | права доступа |
| `features` | `list[str]` | нет | возможности аккаунта |
| `groups` | `list[Any]` | нет | группы |
| `is_current` | `bool` | нет | текущий аккаунт (по умолчанию `False`) |

### AccountRef

Доступный пользователю аккаунт из `check-authorized`.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `account_id` | `int` | да | идентификатор аккаунта |
| `account_short_name` | `str \| None` | нет | короткое имя аккаунта |
| `account_owner` | `bool \| None` | нет | владелец аккаунта |
| `account_verification_status` | `str \| None` | нет | статус верификации аккаунта |
| `country_iso_code` | `str \| None` | нет | код страны |
| `permissions` | `list[str]` | нет | права доступа |
| `features` | `list[str]` | нет | возможности аккаунта |
| `groups` | `list[Any]` | нет | группы |
| `is_current` | `bool` | нет | текущий аккаунт (по умолчанию `False`) |

### AuthorizedSession

Частичная модель ответа `check-authorized`.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `user_data` | `UserData` | да | данные пользователя |

### UserData

Данные авторизованного пользователя из `check-authorized`.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `account_id` | `int` | да | идентификатор аккаунта |
| `accounts` | `list[Account]` | нет | список аккаунтов |
