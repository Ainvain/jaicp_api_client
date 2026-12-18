"""Модели Project API (спецификация project-api)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import Field

from jaicp_api_client.models.base import ApiModel
from jaicp_api_client.models.pagination import Pagination
from jaicp_api_client.secrets import Secret


class GitRepositoryConnection(ApiModel):
    """Подключение Git-репозитория в запросе (логин и токен)."""

    url: str | None = None
    login: str | None = None
    password: Secret | str | None = None
    auth_type: str | None = None
    just_ai_key: Secret | None = None


class GitRepositoryConnectionRead(ApiModel):
    """Подключение Git-репозитория в ответе проекта."""

    url: str | None = None
    login: str | None = None
    auth_type: str | None = None
    just_ai_key: Secret | None = None


class ProjectTemplate(ApiModel):
    """Шаблон создаваемого проекта."""

    name: str | None = None


class GitIntegration(ApiModel):
    """Git-интеграция через OAuth-приложение."""

    name: str | None = None
    repository_name: str | None = None
    workspace_id: str | None = None
    project_id: str | None = None
    repository_url: str | None = None
    repository_is_private: bool | None = None


class Cleanup(ApiModel):
    """Настройки очистки диалогов."""

    dialogs: bool | None = None
    older_then_days: int | None = None


class TelephonyParams(ApiModel):
    """Настройки телефонии проекта."""

    calls_bot_channels_type: str | None = None
    voice_unique_name: str | None = None


class SoftValidationSettings(ApiModel):
    """Пороги мягкой валидации фраз и ответов."""

    phrase_validation_enabled: bool | None = None
    answer_validation_enabled: bool | None = None
    phrase_validation_threshold: float | None = None
    answer_validation_threshold: float | None = None


class StsSettings(ApiModel):
    """Пороги STS-классификатора."""

    exact_match: float | None = None
    pattern_match: float | None = None


class CnnSettings(ApiModel):
    """Настройки глубокой нейросетевой классификации."""

    lang: str | None = None
    # Ключ спецификации остаётся в snake_case.
    kernel_sizes: list[int] | None = Field(default=None, alias="kernel_sizes")


class ClassicMLSettings(ApiModel):
    """Настройки классического ML-классификатора."""

    c: int | None = Field(default=None, alias="C")
    lang: str | None = None


class LogregSettings(ApiModel):
    """Настройки логистической регрессии."""

    c: int | None = Field(default=None, alias="C")


class MlpModelRef(ApiModel):
    """Ссылка на модель MLP."""

    account: str | None = None
    model: str | None = None
    config: dict[str, Any] | None = None


class MlpSettings(ApiModel):
    """Настройки внешнего MLP-провайдера NLU."""

    rest_url: str | None = None
    mlp_access_key: Secret | None = None
    no_training: bool | None = None
    training_model: MlpModelRef | None = None
    derived_model: MlpModelRef | None = None
    ner_models: list[MlpModelRef] | None = None
    markup: MlpModelRef | None = None


class NluActionDescription(ApiModel):
    """Описание действия внешнего NLU."""

    nlu_type: str | None = None
    url: str | None = None


class NluProviderSettings(ApiModel):
    """Провайдеры внешнего NLU по действиям."""

    markup: NluActionDescription | None = None
    ner: NluActionDescription | None = None
    classification: NluActionDescription | None = None


class ExternalNluClassificationProperties(ApiModel):
    """Параметры классификации внешнего NLU."""

    model_id: str | None = None
    classifier_name: str | None = None
    properties: dict[str, str] | None = None


class NluActionAdditionalProperties(ApiModel):
    """Дополнительные параметры действий внешнего NLU."""

    markup: dict[str, str] | None = None
    ner: dict[str, str] | None = None
    classification: ExternalNluClassificationProperties | None = None


class ExternalNluSettings(ApiModel):
    """Настройки внешнего NLU."""

    nlu_provider_settings: NluProviderSettings | None = None
    language: str | None = None
    nlu_action_additional_properties: NluActionAdditionalProperties | None = None


class ExtendedProjectSettings(ApiModel):
    """Расширенные настройки проекта."""

    # Облако отдаёт версию числом (1.0), спецификация описывает строку.
    classification_algorithm_version: int | float | str | None = None
    patterns_enabled: bool | None = None
    tokenizer_engine: str | None = None
    sts_settings: StsSettings | None = None
    cnn_settings: CnnSettings | None = None
    classic_ml_settings: ClassicMLSettings | None = Field(default=None, alias="classicMLSettings")
    logreg_settings: LogregSettings | None = None
    dictionary_autogeneration: bool | None = None
    lucene_analyzer: str | None = None
    share_intents: bool | None = None
    share_entities: bool | None = None
    disable_hieroglyphics_tokenization: bool | None = None
    allowed_patterns: list[str] | None = None
    use_shared: bool | None = None
    zfl_patterns_enabled: bool | None = None
    zfl_extractor_time_limit: int | None = None
    model_id: str | None = None
    model_id_for_external_usage: str | None = None
    mlp: MlpSettings | None = None
    external_nlu_settings: ExternalNluSettings | None = None


class ProjectSettings(ApiModel):
    """Настройки NLU проекта."""

    language: str | None = None
    spelling_correction: bool | None = None
    classification_algorithm: str | None = None
    timezone: str | None = None
    extended_settings: ExtendedProjectSettings | None = None
    shared: bool | None = None
    validation: SoftValidationSettings | None = None


class TagLabel(ApiModel):
    """Метка проекта."""

    id: int
    tag_name: str


class ProjectChannelLink(ApiModel):
    """Ссылка на канал в карточке проекта."""

    id: int
    channel_type: str | None = None
    botserver_bot_id: str | None = None


class JaicfParams(ApiModel):
    """Параметры проекта-бота на JAICF."""

    is_jaicf_project: bool | None = None
    web_hook_url: str | None = None
    external_bot_token: Secret | None = None


class Project(ApiModel):
    """Проект JAICP в ответе Project API."""

    id: int
    name: str
    short_name: str
    bot_channels_type: str
    last_modification_time: datetime
    tag_labels: list[TagLabel]
    language: str | None = None
    repository: GitRepositoryConnectionRead | None = None
    default_branch: str
    content_directory: str
    operator_channel_id: str | None = None
    report_parameters: str | None = None
    project_category: str | None = None
    cleanup: Cleanup | None = None
    environment: str | None = None
    template_name: str | None = None
    warnings: list[str] | None = None
    telephony_params: TelephonyParams | None = None
    project_settings_data: ProjectSettings | None = None
    bot_channels: list[ProjectChannelLink]
    jaicf: JaicfParams | None = None
    product: str
    resterisk_accept_incoming: bool | None = None
    session_count: int | None = None
    description: str | None = None


class ProjectCreate(ApiModel):
    """Тело запроса на создание проекта."""

    name: str
    default_branch: str | None = None
    content_directory: str | None = None
    template: ProjectTemplate | None = None
    git_repository: GitRepositoryConnection | None = None
    git_integration: GitIntegration | None = None
    project_settings: ProjectSettings | None = Field(default=None, alias="projectSettingsData")
    cleanup: Cleanup | None = None
    bot_channels_type: str | None = None
    telephony_params: TelephonyParams | None = None
    jaicf: JaicfParams | None = None


class ProjectUpdate(ApiModel):
    """Тело запроса на изменение проекта."""

    name: str
    description: str | None = None
    project_settings: ProjectSettings | None = Field(default=None, alias="projectSettingsData")


class ProjectList(ApiModel):
    """Ответ списка проектов с пагинацией."""

    projects: list[Project]
    paging: Pagination
