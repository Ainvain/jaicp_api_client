"""Модели телефонии каналов (спецификация bot-channel-api)."""

from __future__ import annotations

from jaicp_api_client.models.base import ApiModel
from jaicp_api_client.models.project import ProjectSettings
from jaicp_api_client.secrets import Secret


class SpeechProviderYandex(ApiModel):
    """Параметры Yandex SpeechKit."""

    folder_id: str | None = None
    service_account_id: str | None = None
    pem_private_key: Secret | None = None
    key_id: str | None = None


class SpeechProviderGoogle(ApiModel):
    """Параметры Google Speech."""

    json_token: Secret | None = None


class SpeechProviderAzure(ApiModel):
    """Параметры Azure Speech."""

    region: str | None = None
    subscription_key: Secret | None = None
    connection_type: str | None = None


class SpeechProviderZitech(ApiModel):
    """Параметры Zitech."""

    token: Secret | None = None


class SpeechProviderAsm(ApiModel):
    """Параметры ASM."""

    api_key: Secret | None = None


class SpeechProviderAimyvoice(ApiModel):
    """Параметры Aimyvoice."""

    api_key: Secret | None = None


class SpeechProviderCaila(ApiModel):
    """Параметры Caila."""

    mlp_api_key: Secret | None = None


class SpeechProviderTinkoff(ApiModel):
    """Параметры Tinkoff."""

    api_key: Secret | None = None
    secret_key: Secret | None = None


class SpeechProviderSber(ApiModel):
    """Параметры Sber."""

    client_id: str | None = None
    client_secret: Secret | None = None
    scope: str | None = None


class SpeechProviderKaldi(ApiModel):
    """Параметры Kaldi."""

    url: str | None = None
    api_key: Secret | None = None


class SpeechProviderAudiogram(ApiModel):
    """Параметры Audiogram."""

    client_id: str | None = None
    client_secret: Secret | None = None
    account: str | None = None
    workspace: str | None = None


class SpeechProvider(ApiModel):
    """Провайдер распознавания или синтеза речи."""

    id: str | None = None
    name: str | None = None
    yandex: SpeechProviderYandex | None = None
    google: SpeechProviderGoogle | None = None
    azure: SpeechProviderAzure | None = None
    zitech: SpeechProviderZitech | None = None
    asm: SpeechProviderAsm | None = None
    aimyvoice: SpeechProviderAimyvoice | None = None
    caila: SpeechProviderCaila | None = None
    tinkoff: SpeechProviderTinkoff | None = None
    sber: SpeechProviderSber | None = None
    kaldi: SpeechProviderKaldi | None = None
    audiogram: SpeechProviderAudiogram | None = None


class GoogleAsrConfig(ApiModel):
    """Настройки Google ASR."""

    language_code: str | None = None
    model: str | None = None


class YandexAsrConfig(ApiModel):
    """Настройки Yandex ASR."""

    language_code: str | None = None
    model: str | None = None
    numbers_as_words: bool | None = None
    sensitivity_reduction: bool | None = None


class AsmAsrConfig(ApiModel):
    """Настройки ASM ASR."""

    model: str | None = None


class AzureAsrConfig(ApiModel):
    """Настройки Azure ASR."""

    language_code: str | None = None


class ZitechAsrConfig(ApiModel):
    """Настройки Zitech ASR."""

    model: str | None = None


class AsrConfig(ApiModel):
    """Настройки распознавания речи."""

    asr_type: str | None = None
    speech: SpeechProvider | None = None
    google_asr_config: GoogleAsrConfig | None = None
    yandex_asr_config: YandexAsrConfig | None = None
    asm_asr_config: AsmAsrConfig | None = None
    azure_asr_config: AzureAsrConfig | None = None
    zitech_asr_config: ZitechAsrConfig | None = None


class GoogleTTSConfig(ApiModel):
    """Настройки Google TTS."""

    voice: str | None = None
    speaking_rate: float | None = None
    pitch: float | None = None
    volume_gain_db: float | None = None


class YandexTTSConfig(ApiModel):
    """Настройки Yandex TTS."""

    language_code: str | None = None
    voice: str | None = None
    speaking_rate: float | None = None
    volume: float | None = None
    use_v3: bool | None = None
    use_variables: bool | None = None


class AzureTTSConfig(ApiModel):
    """Настройки Azure TTS."""

    voice_name: str | None = None


class ZitechTTSConfig(ApiModel):
    """Настройки Zitech TTS."""

    model: str | None = None


class AimyvoiceTTSConfig(ApiModel):
    """Настройки Aimyvoice TTS."""

    voice: str | None = None


class CailaTTSConfig(ApiModel):
    """Настройки Caila TTS."""

    voice: str | None = None


class SberTTSConfig(ApiModel):
    """Настройки Sber TTS."""

    voice: str | None = None
    language_code: str | None = None


class AudiogramTtsConfig(ApiModel):
    """Настройки Audiogram TTS."""

    voice: str | None = None
    model_type: str | None = None
    voice_style: str | None = None


class TtsConfig(ApiModel):
    """Настройки синтеза речи."""

    google_tts_config: GoogleTTSConfig | None = None
    yandex_tts_config: YandexTTSConfig | None = None
    azure_tts_config: AzureTTSConfig | None = None
    zitech_tts_config: ZitechTTSConfig | None = None
    aimyvoice_tts_config: AimyvoiceTTSConfig | None = None
    caila_tts_config: CailaTTSConfig | None = None
    sber_tts_config: SberTTSConfig | None = None
    audiogram_tts_config: AudiogramTtsConfig | None = None


class NoiseConfig(ApiModel):
    """Настройки шумоподавления."""

    enabled: bool | None = None


class AsrTtsDiagnosticModeConfig(ApiModel):
    """Настройки диагностического режима ASR/TTS."""

    enabled: bool | None = None


class TelephonyNumberPocketAccountRK(ApiModel):
    """Привязка телефонного номера к аккаунту в кармане."""

    telephony_number_pocket_account_id: int | None = None
    group_number: str | None = None


class InternalTrunkConfig(ApiModel):
    """Настройки внутреннего транка."""

    resterisk_trunk_id: int | None = None
    telephony_number_pocket_account_rk: TelephonyNumberPocketAccountRK | None = None


class AudioToken(ApiModel):
    """Токен аудио."""

    token: Secret


class TelephonyConfig(ApiModel):
    """Полная конфигурация телефонии канала."""

    asr: AsrConfig | None = None
    tts: TtsConfig | None = None
    project_settings: ProjectSettings | None = None
    noise_config: NoiseConfig | None = None
    asr_tts_diagnostic_mode_config: AsrTtsDiagnosticModeConfig | None = None
    internal_trunk_config: InternalTrunkConfig | None = None
    audio_token: AudioToken | None = None
