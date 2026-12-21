# Телефония

### TelephonyConfig

Полная конфигурация телефонии канала.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `asr` | `AsrConfig \| None` | нет | настройки распознавания речи |
| `tts` | `TtsConfig \| None` | нет | настройки синтеза речи |
| `project_settings` | `ProjectSettings \| None` | нет | настройки проекта |
| `noise_config` | `NoiseConfig \| None` | нет | настройки шумоподавления |
| `asr_tts_diagnostic_mode_config` | `AsrTtsDiagnosticModeConfig \| None` | нет | настройки диагностического режима ASR/TTS |
| `internal_trunk_config` | `InternalTrunkConfig \| None` | нет | настройки внутреннего транка |
| `audio_token` | `AudioToken \| None` | нет | токен аудио |

### InternalTrunkConfig

Настройки внутреннего транка.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `resterisk_trunk_id` | `int \| None` | нет | идентификатор транка ResteRisk |
| `telephony_number_pocket_account_rk` | `TelephonyNumberPocketAccountRK \| None` | нет | номер телефонии в Pocket Account RK |

### NoiseConfig

Настройки шумоподавления.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `enabled` | `bool \| None` | нет | включено |

### SpeechProvider

Провайдер распознавания или синтеза речи.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `id` | `str \| None` | нет | идентификатор |
| `name` | `str \| None` | нет | имя |
| `yandex` | `SpeechProviderYandex \| None` | нет | провайдер Yandex |
| `google` | `SpeechProviderGoogle \| None` | нет | провайдер Google |
| `azure` | `SpeechProviderAzure \| None` | нет | провайдер Azure |
| `zitech` | `SpeechProviderZitech \| None` | нет | провайдер Zitech |
| `asm` | `SpeechProviderAsm \| None` | нет | провайдер ASM |
| `aimyvoice` | `SpeechProviderAimyvoice \| None` | нет | провайдер Aimyvoice |
| `caila` | `SpeechProviderCaila \| None` | нет | провайдер Caila |
| `tinkoff` | `SpeechProviderTinkoff \| None` | нет | провайдер Tinkoff |
| `sber` | `SpeechProviderSber \| None` | нет | провайдер Sber |
| `kaldi` | `SpeechProviderKaldi \| None` | нет | провайдер Kaldi |
| `audiogram` | `SpeechProviderAudiogram \| None` | нет | провайдер Audiogram |
