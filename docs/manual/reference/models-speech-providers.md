# Провайдеры речи

Поля типа `Secret` на этой странице маскируются в `repr`/`str`;
`model_dump()` и `model_dump_json()` раскрывают значения.

### SpeechProviderAimyvoice

Параметры Aimyvoice.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `api_key` | `Secret \| None` | нет | API-ключ |

### SpeechProviderAsm

Параметры ASM.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `api_key` | `Secret \| None` | нет | API-ключ |

### SpeechProviderAudiogram

Параметры Audiogram.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `client_id` | `str \| None` | нет | идентификатор клиента |
| `client_secret` | `Secret \| None` | нет | секрет клиента |
| `account` | `str \| None` | нет | аккаунт |
| `workspace` | `str \| None` | нет | рабочее пространство |

### SpeechProviderAzure

Параметры Azure Speech.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `region` | `str \| None` | нет | регион |
| `subscription_key` | `Secret \| None` | нет | ключ подписки |
| `connection_type` | `str \| None` | нет | тип подключения |

### SpeechProviderCaila

Параметры Caila.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `mlp_api_key` | `Secret \| None` | нет | API-ключ MLP |

### SpeechProviderGoogle

Параметры Google Speech.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `json_token` | `Secret \| None` | нет | JSON-токен |

### SpeechProviderKaldi

Параметры Kaldi.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `url` | `str \| None` | нет | URL |
| `api_key` | `Secret \| None` | нет | API-ключ |

### SpeechProviderSber

Параметры Sber.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `client_id` | `str \| None` | нет | идентификатор клиента |
| `client_secret` | `Secret \| None` | нет | секрет клиента |
| `scope` | `str \| None` | нет | область доступа |

### SpeechProviderTinkoff

Параметры Tinkoff.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `api_key` | `Secret \| None` | нет | API-ключ |
| `secret_key` | `Secret \| None` | нет | секретный ключ |

### SpeechProviderYandex

Параметры Yandex SpeechKit.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `folder_id` | `str \| None` | нет | идентификатор папки |
| `service_account_id` | `str \| None` | нет | идентификатор сервисного аккаунта |
| `pem_private_key` | `Secret \| None` | нет | приватный ключ PEM |
| `key_id` | `str \| None` | нет | идентификатор ключа |

### SpeechProviderZitech

Параметры Zitech.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `token` | `Secret \| None` | нет | токен |
