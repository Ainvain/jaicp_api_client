"""Модели NLP Direct API (спецификация direct.yml)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic import Field, field_validator

from jaicp_api_client.models.base import ApiModel
from jaicp_api_client.models.pagination import Pagination
from jaicp_api_client.models.project import ProjectSettings


def _epoch_ms_to_datetime(value: object) -> datetime | None:
    """Перевести epoch-мс платформы в `datetime` UTC; 0 и `None` — `None`."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=UTC)
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError("время должно быть числом миллисекунд")
    if value == 0:
        return None
    return datetime.fromtimestamp(value / 1000, tz=UTC)


class WordAnnotations(ApiModel):
    """Морфологические признаки слова в разметке."""

    lemma: str | None = None
    pos: str | None = None


class WordMarkup(ApiModel):
    """Разметка одного слова."""

    annotations: WordAnnotations | None = None
    start_pos: int | None = None
    end_pos: int | None = None
    pattern: bool | None = None
    punctuation: bool | None = None
    source: str | None = None
    word: str | None = None


class EntityMarkup(ApiModel):
    """Найденная в фразе сущность."""

    entity: str | None = None
    slot: str | None = None
    start_pos: int | None = None
    end_pos: int | None = None
    text: str | None = None
    value: Any = None
    default: Any = None
    system: bool | None = None
    entity_id: int | None = None


class PhraseMarkup(ApiModel):
    """Разметка фразы: текст, сущности и разметка слов."""

    text: str | None = None
    entities: list[EntityMarkup] | None = None
    staged_phrase_idx: int | None = None
    phrase_markup: list[WordMarkup] | None = None


class InitialMarkup(ApiModel):
    """Начальная разметка текста."""

    source: str
    corrected_text: str
    words: list[WordMarkup]


class IntentClassificationRules(ApiModel):
    """Правила классификации интента."""

    refs: list[Any] = Field(default_factory=list)


class IntentSlot(ApiModel):
    """Слот интента."""

    name: str | None = None
    entity: str | None = None
    required: bool | None = None
    prompts: list[str] | None = None
    array: bool | None = None


class Intent(ApiModel):
    """Интент из NLP Direct API."""

    # В экспорте проекта платформа отдаёт id: null, поэтому поле необязательно.
    id: int | None = None
    path: str
    description: str | None = None
    answer: str | None = None
    custom_data: str | None = None
    enabled: bool | None = None
    phrases: list[PhraseMarkup] | None = None
    patterns: list[str] | None = None
    slots: list[IntentSlot] | None = None
    priority: int | None = None
    shared: bool | None = None
    classification_rules: IntentClassificationRules | None = None


class IntentCreate(ApiModel):
    """Данные создания интента."""

    path: str
    description: str | None = None
    answer: str | None = None
    custom_data: str | None = None
    enabled: bool | None = None
    phrases: list[PhraseMarkup] | None = None
    patterns: list[str] | None = None
    slots: list[IntentSlot] | None = None
    priority: int | None = None
    classification_rules: IntentClassificationRules | None = None


class IntentUpdate(ApiModel):
    """Изменения интента; отправляются только заданные поля."""

    path: str | None = None
    description: str | None = None
    answer: str | None = None
    custom_data: str | None = None
    enabled: bool | None = None
    phrases: list[PhraseMarkup] | None = None
    patterns: list[str] | None = None
    slots: list[IntentSlot] | None = None
    priority: int | None = None
    classification_rules: IntentClassificationRules | None = None


class IntentSummary(ApiModel):
    """Краткая запись интента для списков и результатов поиска."""

    id: int
    path: str
    enabled: bool | None = None
    items_count: int | None = None
    staged_phrases: list[int] | None = None


class IntentSearchCriteria(ApiModel):
    """Критерии поиска интентов."""

    path: str | None = None
    description: str | None = None
    answer: str | None = None
    phrases: str | None = None
    slots: str | None = None


class IntentRecursiveUpdateResult(ApiModel):
    """Результат каскадного обновления интента."""

    updated_intent: Intent
    affected_records: list[IntentSummary] = Field(default_factory=list)


class EntityRecordInput(ApiModel):
    """Поля записи словаря для создания и изменения."""

    type: str
    rule: list[str]
    value: Any


class EntityRecord(ApiModel):
    """Запись словаря сущности из ответа платформы."""

    id: int | None = None
    type: str
    rule: list[str]
    value: Any
    client_id: str | None = None


class NamedEntity(ApiModel):
    """Сущность (словарь или аннотация) NLP Direct API."""

    id: int | None = None
    name: str
    type: str
    enabled: bool | None = None
    priority: int | None = None
    no_spelling: bool | None = None
    no_morph: bool | None = None
    phonetic_search: bool | None = None
    fuzzy_search: bool | None = None
    client: bool | None = None
    hidden: bool | None = None
    shared: bool | None = None
    items_count: int | None = None


class NamedEntityCreate(ApiModel):
    """Данные создания сущности."""

    name: str
    type: str
    enabled: bool | None = None
    priority: int | None = None
    no_spelling: bool | None = None
    no_morph: bool | None = None
    phonetic_search: bool | None = None
    fuzzy_search: bool | None = None
    client: bool | None = None


class NamedEntityUpdate(ApiModel):
    """Изменения сущности; отправляются только заданные поля."""

    name: str | None = None
    type: str | None = None
    enabled: bool | None = None
    priority: int | None = None
    no_spelling: bool | None = None
    no_morph: bool | None = None
    phonetic_search: bool | None = None
    fuzzy_search: bool | None = None
    client: bool | None = None


class NamedEntityWithRecords(ApiModel):
    """Сущность вместе с записями словаря."""

    entity: NamedEntity
    records: list[EntityRecord] = Field(default_factory=list)


class EntityRecordsPage(ApiModel):
    """Страница записей словаря."""

    paging: Pagination
    records: list[EntityRecord]


class TrainingStatus(ApiModel):
    """Статус обучения классификатора."""

    training_status: str | None = None
    last_error: str | None = None
    last_change_in_intents: datetime | None = None
    last_change_in_entities: datetime | None = None
    last_model_train_start: datetime | None = None
    last_model_train_time: int | None = None
    cached_model_train_start: datetime | None = None
    cached_model_train_time: int | None = None

    @field_validator(
        "last_change_in_intents",
        "last_change_in_entities",
        "last_model_train_start",
        "cached_model_train_start",
        mode="before",
    )
    @classmethod
    def _parse_ms_date(cls, value: object) -> datetime | None:
        """Перевести epoch-мс платформы в `datetime` UTC."""
        return _epoch_ms_to_datetime(value)


class KnownSlot(ApiModel):
    """Известное значение слота в запросе разбора."""

    name: str
    value: Any = None
    array: bool = False


class InferenceRequest(ApiModel):
    """Запрос POST /nlu/inference."""

    phrase: PhraseMarkup
    known_slots: list[KnownSlot] | None = None
    n_best: int = 1
    show_debug_info: bool = False
    client_id: str | None = None


class InferencePhraseRequest(ApiModel):
    """Фраза для пакетного разбора."""

    phrase: PhraseMarkup
    known_slots: list[KnownSlot] | None = None


class InferenceMultipleRequest(ApiModel):
    """Запрос POST /nlu/inference-multiple."""

    phrases: list[InferencePhraseRequest]
    n_best: int = 1
    show_debug_info: bool = False


class IntentResult(ApiModel):
    """Интент в результате разбора."""

    id: int
    path: str
    answer: str | None = None
    custom_data: str | None = None
    slots: list[KnownSlot] | None = None


class InferenceVariant(ApiModel):
    """Вариант разбора фразы."""

    intent: IntentResult | None = None
    confidence: float | None = None
    weights: dict[str, float] | None = None
    slots: list[KnownSlot] | None = None
    debug: dict[str, Any] | None = None


class InferenceResult(ApiModel):
    """Результат GET /nlu/inference."""

    intent: IntentResult | None = None
    confidence: float | None = None
    weights: dict[str, float] | None = None
    slots: list[KnownSlot] | None = None
    debug: dict[str, Any] | None = None
    content: Any = None
    classification_rules: dict[str, Any] | None = None


class InferenceResponse(ApiModel):
    """Результат POST /nlu/inference."""

    phrase: PhraseMarkup
    variants: list[InferenceVariant] = Field(default_factory=list)
    spelled_words: Any = None


class AnalyzeRequest(ApiModel):
    """Запрос POST /nlu/analyze."""

    data: InferenceRequest
    show_all: bool = False
    timeout: int | None = None


class AnalyzeResponse(ApiModel):
    """Результат POST /nlu/analyze."""

    markup: InitialMarkup
    entities_lookup: PhraseMarkup
    inference: InferenceResponse


class SpellerEntry(ApiModel):
    """Запись словаря исправления опечаток."""

    word: str
    frequency: int


class NluProjectInfo(ApiModel):
    """Сведения о проекте в экспорте NLU-данных."""

    id: str
    name: str
    folder: str


class NluSystemEntity(ApiModel):
    """Системная сущность проекта в экспорте NLU-данных."""

    name: str
    version: str | None = None
    enabled: bool | None = None


class NluProjectData(ApiModel):
    """Экспорт/импорт NLU-данных проекта (ProjectExportImportData)."""

    project: NluProjectInfo
    settings: ProjectSettings
    intents: list[Intent] = Field(default_factory=list)
    entities: list[NamedEntityWithRecords] = Field(default_factory=list)
    enabled_system_entities: list[str] = Field(default_factory=list)
    speller_dictionary: list[SpellerEntry] | None = None
    system_entities: list[NluSystemEntity] | None = None
    faq: list[Any] | None = None
    skills: list[Any] | None = None
