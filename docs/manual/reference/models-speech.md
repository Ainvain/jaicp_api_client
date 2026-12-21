# Настройки ASR и TTS

### AsrConfig

Настройки распознавания речи.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `asr_type` | `str \| None` | нет | тип распознавания речи |
| `speech` | `SpeechProvider \| None` | нет | провайдер речи |
| `google_asr_config` | `GoogleAsrConfig \| None` | нет | настройки распознавания Google |
| `yandex_asr_config` | `YandexAsrConfig \| None` | нет | настройки распознавания Yandex |
| `asm_asr_config` | `AsmAsrConfig \| None` | нет | настройки распознавания ASM |
| `azure_asr_config` | `AzureAsrConfig \| None` | нет | настройки распознавания Azure |
| `zitech_asr_config` | `ZitechAsrConfig \| None` | нет | настройки распознавания Zitech |

### TtsConfig

Настройки синтеза речи.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `google_tts_config` | `GoogleTTSConfig \| None` | нет | настройки синтеза Google |
| `yandex_tts_config` | `YandexTTSConfig \| None` | нет | настройки синтеза Yandex |
| `azure_tts_config` | `AzureTTSConfig \| None` | нет | настройки синтеза Azure |
| `zitech_tts_config` | `ZitechTTSConfig \| None` | нет | настройки синтеза Zitech |
| `aimyvoice_tts_config` | `AimyvoiceTTSConfig \| None` | нет | настройки синтеза Aimyvoice |
| `caila_tts_config` | `CailaTTSConfig \| None` | нет | настройки синтеза Caila |
| `sber_tts_config` | `SberTTSConfig \| None` | нет | настройки синтеза Sber |
| `audiogram_tts_config` | `AudiogramTtsConfig \| None` | нет | настройки синтеза Audiogram |

### AsrTtsDiagnosticModeConfig

Настройки диагностического режима ASR/TTS.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `enabled` | `bool \| None` | нет | включено |

### AudioToken

Токен аудио.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `token` | `Secret` | да | токен |

Поля типа `Secret` маскируются в `repr`/`str`; `model_dump()` и `model_dump_json()` раскрывают значения.

### TelephonyNumberPocketAccountRK

Привязка телефонного номера к аккаунту в кармане.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `telephony_number_pocket_account_id` | `int \| None` | нет | идентификатор номера в телефонии |
| `group_number` | `str \| None` | нет | номер группы |
