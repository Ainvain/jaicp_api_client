"""Тесты NLP-констант и пакета `nlp`."""

from __future__ import annotations

import jaicp_api_client.nlp
from jaicp_api_client.models.enums import (
    INTENT_IMPORT_STRATEGIES,
    NAMED_ENTITY_RECORD_TYPES,
    NAMED_ENTITY_TYPES,
    TRAINING_STATUSES,
)


def test_training_statuses_known_values() -> None:
    assert TRAINING_STATUSES == ("NONE", "TRAINING", "READY", "FAILED")


def test_named_entity_types_known_values() -> None:
    assert NAMED_ENTITY_TYPES == ("dictionary", "annotation")


def test_named_entity_record_types_known_values() -> None:
    assert NAMED_ENTITY_RECORD_TYPES == ("pattern", "synonyms")


def test_intent_import_strategies_known_values() -> None:
    assert INTENT_IMPORT_STRATEGIES == (
        "overwrite",
        "merge",
        "unresolved",
        "cleanwrite",
        "skipwrite",
    )


def test_nlp_package_importable() -> None:
    assert jaicp_api_client.nlp.__doc__
