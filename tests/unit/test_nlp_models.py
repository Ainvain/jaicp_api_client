"""Тесты моделей NLP Direct API."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from jaicp_api_client.errors import ModelDecodeError
from jaicp_api_client.models.base import parse_into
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


def _word_markup() -> dict[str, Any]:
    return {
        "annotations": {"lemma": "заказать", "pos": "VERB"},
        "startPos": 0,
        "endPos": 7,
        "pattern": False,
        "punctuation": False,
        "source": "заказать",
        "word": "заказать",
    }


def _phrase_markup() -> dict[str, Any]:
    return {
        "text": "заказать пиццу",
        "entities": [
            {
                "entity": "order",
                "slot": "dish",
                "startPos": 9,
                "endPos": 14,
                "text": "пиццу",
                "value": "пицца",
                "default": False,
                "system": False,
                "entityId": 7,
            }
        ],
        "stagedPhraseIdx": 0,
        "phraseMarkup": [_word_markup()],
    }


def _intent_payload() -> dict[str, Any]:
    return {
        "id": 10,
        "path": "/order",
        "description": "Заказ",
        "answer": "Что заказываем?",
        "customData": '{"k": "v"}',
        "enabled": True,
        "phrases": [_phrase_markup()],
        "patterns": ["заказать @dish"],
        "slots": [
            {
                "name": "dish",
                "entity": "menu",
                "required": True,
                "prompts": ["Что заказать?"],
                "array": False,
            }
        ],
        "priority": 5,
        "shared": False,
        "classificationRules": {"refs": ["/pizza"]},
        "futureField": {"x": 1},
    }


def test_intent_parses_actual_shape_and_keeps_extra() -> None:
    intent = parse_into(Intent, _intent_payload())

    assert intent.id == 10
    assert intent.path == "/order"
    assert intent.description == "Заказ"
    assert intent.answer == "Что заказываем?"
    assert intent.custom_data == '{"k": "v"}'
    assert intent.enabled is True
    assert intent.patterns == ["заказать @dish"]
    assert intent.priority == 5
    assert intent.shared is False
    assert intent.classification_rules == IntentClassificationRules(refs=["/pizza"])
    assert intent.model_extra == {"futureField": {"x": 1}}
    assert intent.slots is not None and intent.slots[0] == IntentSlot(
        name="dish",
        entity="menu",
        required=True,
        prompts=["Что заказать?"],
        array=False,
    )
    assert intent.phrases is not None
    assert intent.phrases[0].text == "заказать пиццу"
    assert intent.phrases[0].staged_phrase_idx == 0
    assert intent.phrases[0].phrase_markup is not None
    assert intent.phrases[0].phrase_markup[0].annotations == WordAnnotations(
        lemma="заказать", pos="VERB"
    )
    assert intent.phrases[0].entities is not None
    entity = intent.phrases[0].entities[0]
    assert entity.entity == "order"
    assert entity.slot == "dish"
    assert entity.start_pos == 9
    assert entity.end_pos == 14
    assert entity.value == "пицца"
    assert entity.default is False
    assert entity.system is False
    assert entity.entity_id == 7


def test_intent_json_schema_uses_camel_case() -> None:
    schema = Intent.model_json_schema(by_alias=True)
    properties = schema["properties"]
    assert "customData" in properties
    assert "classificationRules" in properties
    assert "startPos" in WordMarkup.model_json_schema(by_alias=True)["properties"]
    assert "phraseMarkup" in PhraseMarkup.model_json_schema(by_alias=True)["properties"]


def test_intent_classification_rules_default_refs() -> None:
    assert IntentClassificationRules() == IntentClassificationRules(refs=[])


def test_intent_summary_parses() -> None:
    summary = parse_into(
        IntentSummary,
        {
            "id": 3,
            "path": "/order",
            "enabled": True,
            "itemsCount": 2,
            "stagedPhrases": [0, 1],
        },
    )

    assert summary.id == 3
    assert summary.items_count == 2
    assert summary.staged_phrases == [0, 1]


def test_intent_create_dump_excludes_unset_and_update_is_empty() -> None:
    assert IntentCreate(path="/order").model_dump(by_alias=True, exclude_unset=True) == {
        "path": "/order"
    }
    assert IntentUpdate().model_dump(by_alias=True, exclude_unset=True) == {}


def test_intent_recursive_update_result_and_search_criteria() -> None:
    result = parse_into(
        IntentRecursiveUpdateResult,
        {
            "updatedIntent": _intent_payload(),
            "affectedRecords": [{"id": 11, "path": "/order/pizza"}],
        },
    )

    assert result.updated_intent.path == "/order"
    assert result.affected_records[0].path == "/order/pizza"
    assert IntentSearchCriteria(path="/order").model_dump(by_alias=True, exclude_unset=True) == {
        "path": "/order"
    }


def test_markup_models_parse() -> None:
    initial = parse_into(
        InitialMarkup,
        {
            "source": "закозать пиццу",
            "correctedText": "заказать пиццу",
            "words": [_word_markup()],
        },
    )
    phrase = parse_into(PhraseMarkup, _phrase_markup())

    assert initial.source == "закозать пиццу"
    assert initial.corrected_text == "заказать пиццу"
    assert initial.words[0].word == "заказать"
    assert phrase.entities is not None
    assert isinstance(phrase.entities[0], EntityMarkup)
    assert phrase.phrase_markup is not None
    assert isinstance(phrase.phrase_markup[0], WordMarkup)


def _entity_payload() -> dict[str, Any]:
    return {
        "id": 7,
        "name": "menu",
        "type": "dictionary",
        "enabled": True,
        "priority": 7,
        "noSpelling": True,
        "noMorph": False,
        "phoneticSearch": True,
        "fuzzySearch": False,
        "client": False,
        "hidden": False,
        "shared": False,
        "itemsCount": None,
        "futureField": "keep",
    }


def test_named_entity_parses_read_only_fields_and_extra() -> None:
    entity = parse_into(NamedEntity, _entity_payload())

    assert entity.id == 7
    assert entity.name == "menu"
    assert entity.type == "dictionary"
    assert entity.priority == 7
    assert entity.no_spelling is True
    assert entity.phonetic_search is True
    assert entity.hidden is False
    assert entity.shared is False
    assert entity.items_count is None
    assert entity.model_extra == {"futureField": "keep"}


def test_named_entity_create_and_update_dump() -> None:
    create = NamedEntityCreate(name="menu", type="dictionary")
    assert create.model_dump(by_alias=True, exclude_unset=True) == {
        "name": "menu",
        "type": "dictionary",
    }
    assert NamedEntityUpdate().model_dump(by_alias=True, exclude_unset=True) == {}


def test_named_entity_with_records_and_record_models() -> None:
    with_records = parse_into(
        NamedEntityWithRecords,
        {
            "entity": _entity_payload(),
            "records": [
                {
                    "id": 1,
                    "type": "synonyms",
                    "rule": ["пицца", "пиццы"],
                    "value": "pizza",
                    "clientId": "cli-1",
                }
            ],
        },
    )
    record_input = EntityRecordInput(type="pattern", rule=["@menu"], value="pizza")
    page = parse_into(
        EntityRecordsPage,
        {
            "paging": {"pageNum": 0, "pageSize": 20, "totalCount": 1},
            "records": [with_records.records[0].model_dump(by_alias=True)],
        },
    )

    assert with_records.entity.name == "menu"
    assert with_records.records[0].id == 1
    assert with_records.records[0].client_id == "cli-1"
    assert record_input.value == "pizza"
    assert isinstance(with_records.records[0], EntityRecord)
    assert page.paging.total_count == 1
    assert page.records[0].rule == ["пицца", "пиццы"]


def test_model_decode_error_hides_values() -> None:
    with pytest.raises(ModelDecodeError) as exc_info:
        parse_into(Intent, {"id": "secret-bad-id", "path": "/order"})

    assert exc_info.value.model == "Intent"
    assert exc_info.value.field_path == "id"
    assert "secret-bad-id" not in str(exc_info.value)

    with pytest.raises(ModelDecodeError):
        parse_into(Intent, [])


# --- Модели T5: обучение, разбор, словарь и проект ---


def _training_status_payload() -> dict[str, Any]:
    return {
        "trainingStatus": "READY",
        "lastError": None,
        "lastChangeInIntents": 1797602260084,
        "lastChangeInEntities": 0,
        "lastModelTrainStart": 1797602261000,
        "lastModelTrainTime": 119,
        "cachedModelTrainStart": 1797602262000,
        "cachedModelTrainTime": 0,
    }


def test_training_status_converts_epoch_ms_and_keeps_durations() -> None:
    status = parse_into(TrainingStatus, _training_status_payload())

    assert status.training_status == "READY"
    assert status.last_error is None
    assert status.last_change_in_intents == datetime.fromtimestamp(1797602260084 / 1000, tz=UTC)
    assert status.last_change_in_entities is None
    assert status.last_model_train_start == datetime.fromtimestamp(1797602261000 / 1000, tz=UTC)
    assert status.last_model_train_time == 119
    assert status.cached_model_train_start == datetime.fromtimestamp(1797602262000 / 1000, tz=UTC)
    assert status.cached_model_train_time == 0


@pytest.mark.parametrize("bad", [True, "not-a-number"])
def test_training_status_rejects_non_numeric_dates(bad: object) -> None:
    data = _training_status_payload()
    data["lastModelTrainStart"] = bad

    with pytest.raises(ModelDecodeError) as exc_info:
        parse_into(TrainingStatus, data)

    assert exc_info.value.model == "TrainingStatus"
    assert exc_info.value.field_path == "lastModelTrainStart"


def test_inference_request_models_dump_camel_case() -> None:
    phrase = parse_into(
        InferenceRequest,
        {
            "phrase": {
                "text": "заказать пиццу",
                "phraseMarkup": [_word_markup()],
            },
            "knownSlots": [{"name": "dish", "value": "пицца", "array": False}],
            "nBest": 3,
            "showDebugInfo": True,
            "clientId": "cli-1",
        },
    )
    multiple = parse_into(
        InferenceMultipleRequest,
        {
            "phrases": [
                {
                    "phrase": {"text": "заказать пиццу", "phraseMarkup": []},
                    "knownSlots": [{"name": "dish", "value": "пицца"}],
                }
            ],
            "nBest": 2,
            "showDebugInfo": False,
        },
    )
    analyze = parse_into(
        AnalyzeRequest,
        {
            "data": phrase.model_dump(by_alias=True),
            "showAll": True,
            "timeout": 1000,
        },
    )

    assert isinstance(phrase, InferenceRequest)
    assert isinstance(phrase.phrase, PhraseMarkup)
    assert isinstance(phrase.known_slots[0], KnownSlot)  # type: ignore[index]
    assert phrase.n_best == 3
    assert phrase.show_debug_info is True
    assert phrase.client_id == "cli-1"
    assert phrase.model_dump(by_alias=True, exclude_unset=True)["phrase"]["text"] == (
        "заказать пиццу"
    )
    assert isinstance(multiple.phrases[0], InferencePhraseRequest)
    assert multiple.n_best == 2
    assert isinstance(analyze.data, InferenceRequest)
    assert analyze.show_all is True
    assert analyze.timeout == 1000
    assert analyze.data.client_id == "cli-1"


def test_inference_response_models_parse() -> None:
    result = parse_into(
        InferenceResult,
        {
            "intent": {"id": 10, "path": "/order", "answer": "ok"},
            "confidence": 1.0,
            "weights": {"patterns": 0.5, "phrases": 0.5},
            "slots": [{"name": "dish", "value": "пицца"}],
            "debug": {"x": 1},
            "content": {"k": "v"},
            "classificationRules": {"refs": []},
        },
    )
    response = parse_into(
        InferenceResponse,
        {
            "phrase": _phrase_markup(),
            "variants": [
                {
                    "intent": {"id": 10, "path": "/order"},
                    "confidence": 1.0,
                    "weights": {"phrases": 1.0},
                    "slots": [{"name": "dish", "value": "пицца"}],
                    "debug": None,
                }
            ],
            "spelledWords": ["заказать", "пиццу"],
        },
    )
    analyze_response = parse_into(
        AnalyzeResponse,
        {
            "markup": {
                "source": "заказать пиццу",
                "correctedText": "заказать пиццу",
                "words": [_word_markup()],
            },
            "entitiesLookup": _phrase_markup(),
            "inference": response.model_dump(by_alias=True),
        },
    )

    assert isinstance(result.intent, IntentResult)
    assert result.intent.path == "/order"
    assert result.confidence == 1.0
    assert result.classification_rules == {"refs": []}
    assert response.variants[0] == InferenceVariant(
        intent=IntentResult(id=10, path="/order"),
        confidence=1.0,
        weights={"phrases": 1.0},
        slots=[KnownSlot(name="dish", value="пицца")],
        debug=None,
    )
    assert response.spelled_words == ["заказать", "пиццу"]
    assert analyze_response.markup.corrected_text == "заказать пиццу"
    assert analyze_response.inference.variants[0].intent is not None


def test_speller_entry_and_project_data_models() -> None:
    entry = parse_into(SpellerEntry, {"word": "пицца", "frequency": 42})
    project_info = parse_into(
        NluProjectInfo,
        {"id": "p-1", "name": "Demo", "folder": "folder-1"},
    )
    system_entity = parse_into(
        NluSystemEntity,
        {"name": "DATE", "version": "1", "enabled": True},
    )
    data = parse_into(
        NluProjectData,
        {
            "project": {"id": "p-1", "name": "Demo", "folder": "folder-1"},
            "settings": {
                "language": "ru",
                "spellingCorrection": True,
                "classificationAlgorithm": "sts",
                "timezone": "Europe/Moscow",
            },
            "intents": [_intent_payload()],
            "entities": [
                {"entity": _entity_payload(), "records": []},
            ],
            "enabledSystemEntities": ["DATE"],
            "spellerDictionary": [{"word": "пицца", "frequency": 42}],
            "systemEntities": [{"name": "DATE", "version": "1", "enabled": True}],
            "faq": [{"question": "q", "answer": "a"}],
            "skills": [{"name": "skill-1"}],
            "futureField": {"x": 1},
        },
    )

    assert entry.word == "пицца"
    assert entry.frequency == 42
    assert project_info.folder == "folder-1"
    assert system_entity.enabled is True
    assert data.project.name == "Demo"
    assert data.settings.language == "ru"
    assert data.settings.spelling_correction is True
    assert data.intents[0].path == "/order"
    assert data.entities[0].entity.name == "menu"
    assert data.enabled_system_entities == ["DATE"]
    assert data.speller_dictionary == [SpellerEntry(word="пицца", frequency=42)]
    assert data.system_entities == [NluSystemEntity(name="DATE", version="1", enabled=True)]
    assert data.faq == [{"question": "q", "answer": "a"}]
    assert data.skills == [{"name": "skill-1"}]
    assert data.model_extra == {"futureField": {"x": 1}}

    dumped = data.model_dump(by_alias=True)
    restored = parse_into(NluProjectData, dumped)
    assert restored == data


def test_nlu_project_settings_uses_project_settings_model() -> None:
    from jaicp_api_client.models.project import ProjectSettings

    data = parse_into(
        NluProjectData,
        {
            "project": {"id": "p-1", "name": "Demo", "folder": "folder-1"},
            "settings": {"language": "en"},
            "intents": [],
            "entities": [],
            "enabledSystemEntities": [],
        },
    )

    assert isinstance(data.settings, ProjectSettings)
