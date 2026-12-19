"""Константы перечислимых значений платформы и клиентский энум сортировки.

Перечисления из ответов и запросов платформы типизируются как `str`: набор
значений зависит от версии сборки, и строгий `StrEnum` превращал бы новое
значение в ошибку разбора. Здесь только кортежи известных значений.
"""

from __future__ import annotations

from enum import StrEnum

# Известные типы каналов; список может пополняться новыми сборками.
KNOWN_CHANNEL_TYPES: tuple[str, ...] = (
    "AZURE",
    "CHAT_API",
    "CHAT_WIDGET",
    "TEST_WIDGET",
    "INSTAGRAM",
    "VIBER",
    "VK",
    "SLACK",
    "WECHAT",
    "YANDEX",
    "ALEXA",
    "GOOGLE",
    "RESTERISK",
    "DIALOGFLOW",
    "MATTERMOST",
)

REPOSITORY_AUTH_TYPES: tuple[str, ...] = ("PERSONAL_USER", "GUEST_USER")
BOT_CHANNELS_TYPES: tuple[str, ...] = ("CHAT_BOT", "CALLS_BOT")
CALLS_BOT_CHANNEL_TYPES: tuple[str, ...] = ("DIALER", "IVR")
CLASSIFICATION_ALGORITHMS: tuple[str, ...] = (
    "sts",
    "regression",
    "deeplearning",
    "logreg",
    "transformer",
)
PROJECT_CATEGORIES: tuple[str, ...] = (
    "GAMES",
    "NEWS",
    "E_COMMERCE",
    "SUPPORT",
    "SMART_HOME",
    "PRODUCTIVITY",
    "OTHER",
)
ENVIRONMENTS: tuple[str, ...] = ("JAICP_CLOUD", "EXTERNAL")
LOCALES: tuple[str, ...] = ("RU", "EN", "CN")
PROJECT_WARNINGS: tuple[str, ...] = ("GITHUB_WRONG_ACCOUNT_TOKEN",)
TRAINING_STATUSES: tuple[str, ...] = ("NONE", "TRAINING", "READY", "FAILED")
NAMED_ENTITY_TYPES: tuple[str, ...] = ("dictionary", "annotation")
NAMED_ENTITY_RECORD_TYPES: tuple[str, ...] = ("pattern", "synonyms")
INTENT_IMPORT_STRATEGIES: tuple[str, ...] = (
    "overwrite",
    "merge",
    "unresolved",
    "cleanwrite",
    "skipwrite",
)


class ProjectSortField(StrEnum):
    """Поле клиентской сортировки списка проектов в пределах страницы."""

    SHORT_NAME = "short_name"
    NAME = "name"
    LAST_MODIFICATION_TIME = "last_modification_time"
