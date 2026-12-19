"""NLP Direct API: интенты, сущности, обучение, разбор и проект.

Пакет публикует фасад `NlpDirectClient`, сервисы, модели и константы NLP
Direct API. Токен в пути запроса передаёт сам клиент; для его выпуска через
веб-сессию используйте `WebClient.nlp_token`.
"""

from __future__ import annotations

from jaicp_api_client.errors import NlpTrainingError
from jaicp_api_client.models.enums import (
    INTENT_IMPORT_STRATEGIES,
    NAMED_ENTITY_RECORD_TYPES,
    NAMED_ENTITY_TYPES,
    TRAINING_STATUSES,
)
from jaicp_api_client.nlp.client import NlpDirectClient
from jaicp_api_client.nlp.entities import EntitiesService
from jaicp_api_client.nlp.inference import InferenceService
from jaicp_api_client.nlp.intents import IntentsService
from jaicp_api_client.nlp.models import (
    AnalyzeRequest,
    AnalyzeResponse,
    EntityMarkup,
    EntityRecord,
    EntityRecordInput,
    EntityRecordsPage,
    InferenceMultipleRequest,
    InferencePhraseRequest,
    InferenceRequest,
    InferenceResponse,
    InferenceResult,
    InferenceVariant,
    InitialMarkup,
    Intent,
    IntentClassificationRules,
    IntentCreate,
    IntentRecursiveUpdateResult,
    IntentResult,
    IntentSearchCriteria,
    IntentSlot,
    IntentSummary,
    IntentUpdate,
    KnownSlot,
    NamedEntity,
    NamedEntityCreate,
    NamedEntityUpdate,
    NamedEntityWithRecords,
    NluProjectData,
    NluProjectInfo,
    NluSystemEntity,
    PhraseMarkup,
    SpellerEntry,
    TrainingStatus,
    WordAnnotations,
    WordMarkup,
)
from jaicp_api_client.nlp.project import NlpProjectService
from jaicp_api_client.nlp.speller import SpellerService
from jaicp_api_client.nlp.training import TrainingService

__all__ = [
    "INTENT_IMPORT_STRATEGIES",
    "NAMED_ENTITY_RECORD_TYPES",
    "NAMED_ENTITY_TYPES",
    "TRAINING_STATUSES",
    "AnalyzeRequest",
    "AnalyzeResponse",
    "EntitiesService",
    "EntityMarkup",
    "EntityRecord",
    "EntityRecordInput",
    "EntityRecordsPage",
    "InferenceMultipleRequest",
    "InferencePhraseRequest",
    "InferenceRequest",
    "InferenceResponse",
    "InferenceResult",
    "InferenceService",
    "InferenceVariant",
    "InitialMarkup",
    "Intent",
    "IntentClassificationRules",
    "IntentCreate",
    "IntentRecursiveUpdateResult",
    "IntentResult",
    "IntentSearchCriteria",
    "IntentSlot",
    "IntentSummary",
    "IntentUpdate",
    "IntentsService",
    "KnownSlot",
    "NamedEntity",
    "NamedEntityCreate",
    "NamedEntityUpdate",
    "NamedEntityWithRecords",
    "NlpDirectClient",
    "NlpProjectService",
    "NlpTrainingError",
    "NluProjectData",
    "NluProjectInfo",
    "NluSystemEntity",
    "PhraseMarkup",
    "SpellerEntry",
    "SpellerService",
    "TrainingService",
    "TrainingStatus",
    "WordAnnotations",
    "WordMarkup",
]
