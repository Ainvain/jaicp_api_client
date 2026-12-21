# Конфигурации провайдеров ASR и TTS

### AsmAsrConfig

Настройки ASM ASR.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `model` | `str \| None` | нет | модель |

### AzureAsrConfig

Настройки Azure ASR.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `language_code` | `str \| None` | нет | код языка |

### GoogleAsrConfig

Настройки Google ASR.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `language_code` | `str \| None` | нет | код языка |
| `model` | `str \| None` | нет | модель |

### YandexAsrConfig

Настройки Yandex ASR.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `language_code` | `str \| None` | нет | код языка |
| `model` | `str \| None` | нет | модель |
| `numbers_as_words` | `bool \| None` | нет | числа прописью |
| `sensitivity_reduction` | `bool \| None` | нет | снижение чувствительности |

### ZitechAsrConfig

Настройки Zitech ASR.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `model` | `str \| None` | нет | модель |

### AimyvoiceTTSConfig

Настройки Aimyvoice TTS.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `voice` | `str \| None` | нет | голос |

### AudiogramTtsConfig

Настройки Audiogram TTS.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `voice` | `str \| None` | нет | голос |
| `model_type` | `str \| None` | нет | тип модели |
| `voice_style` | `str \| None` | нет | стиль голоса |

### AzureTTSConfig

Настройки Azure TTS.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `voice_name` | `str \| None` | нет | имя голоса |

### CailaTTSConfig

Настройки Caila TTS.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `voice` | `str \| None` | нет | голос |

### GoogleTTSConfig

Настройки Google TTS.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `voice` | `str \| None` | нет | голос |
| `speaking_rate` | `float \| None` | нет | скорость речи |
| `pitch` | `float \| None` | нет | тон голоса |
| `volume_gain_db` | `float \| None` | нет | усиление громкости, дБ |

### SberTTSConfig

Настройки Sber TTS.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `voice` | `str \| None` | нет | голос |
| `language_code` | `str \| None` | нет | код языка |

### YandexTTSConfig

Настройки Yandex TTS.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `language_code` | `str \| None` | нет | код языка |
| `voice` | `str \| None` | нет | голос |
| `speaking_rate` | `float \| None` | нет | скорость речи |
| `volume` | `float \| None` | нет | громкость |
| `use_v3` | `bool \| None` | нет | использовать версию 3 |
| `use_variables` | `bool \| None` | нет | использовать переменные |

### ZitechTTSConfig

Настройки Zitech TTS.

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `model` | `str \| None` | нет | модель |
