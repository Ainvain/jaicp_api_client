"""Тесты констант перечислений и пагинации."""

from __future__ import annotations

from jaicp_api_client.models import enums
from jaicp_api_client.models.base import parse_into
from jaicp_api_client.models.pagination import Pagination


def test_known_constants_contain_expected_values() -> None:
    assert {"CHAT_API", "CHAT_WIDGET", "TEST_WIDGET"} <= set(enums.KNOWN_CHANNEL_TYPES)
    assert enums.REPOSITORY_AUTH_TYPES == ("PERSONAL_USER", "GUEST_USER")
    assert enums.BOT_CHANNELS_TYPES == ("CHAT_BOT", "CALLS_BOT")
    assert enums.CALLS_BOT_CHANNEL_TYPES == ("DIALER", "IVR")
    assert enums.CLASSIFICATION_ALGORITHMS == (
        "sts",
        "regression",
        "deeplearning",
        "logreg",
        "transformer",
    )
    assert {"SUPPORT", "E_COMMERCE"} <= set(enums.PROJECT_CATEGORIES)
    assert enums.ENVIRONMENTS == ("JAICP_CLOUD", "EXTERNAL")
    assert enums.LOCALES == ("RU", "EN", "CN")
    assert enums.PROJECT_WARNINGS == ("GITHUB_WRONG_ACCOUNT_TOKEN",)


def test_project_sort_field_values() -> None:
    assert [field.value for field in enums.ProjectSortField] == [
        "short_name",
        "name",
        "last_modification_time",
    ]


def test_pagination_parses_camel_case() -> None:
    paging = parse_into(Pagination, {"pageNum": 1, "pageSize": 20, "totalCount": 42})

    assert paging.page_num == 1
    assert paging.page_size == 20
    assert paging.total_count == 42
