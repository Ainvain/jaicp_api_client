"""Тесты базовой модели API и разбора JSON в модель."""

from __future__ import annotations

import pytest

from jaicp_api_client.errors import ModelDecodeError
from jaicp_api_client.models.base import ApiModel, parse_into, parse_string_list


class _Item(ApiModel):
    short_name: str
    nested: int | None = None


def test_accepts_camel_case_and_snake_case() -> None:
    by_alias = _Item.model_validate({"shortName": "demo"})
    by_name = _Item.model_validate({"short_name": "demo"})

    assert by_alias == _Item(short_name="demo")
    assert by_name == _Item(short_name="demo")


def test_keeps_unknown_fields() -> None:
    item = _Item.model_validate({"shortName": "demo", "extraField": {"a": 1}})

    assert item.model_extra == {"extraField": {"a": 1}}


def test_dump_uses_aliases_and_skips_unset() -> None:
    payload = _Item(short_name="demo").model_dump(by_alias=True, exclude_unset=True)

    assert payload == {"shortName": "demo"}


def test_parse_into_returns_model() -> None:
    item = parse_into(_Item, {"shortName": "demo", "nested": 2})

    assert item == _Item(short_name="demo", nested=2)


def test_parse_into_converts_validation_error_without_value() -> None:
    with pytest.raises(ModelDecodeError) as exc_info:
        parse_into(_Item, {"shortName": 123})

    error = exc_info.value
    assert error.model == "_Item"
    assert error.field_path == "shortName"
    assert "_Item" in str(error)
    assert "shortName" in str(error)
    assert "string_type" in str(error)


def test_parse_into_rejects_non_object_without_field_path() -> None:
    for bad in ("text", [], None, 42):
        with pytest.raises(ModelDecodeError) as exc_info:
            parse_into(_Item, bad)

        assert exc_info.value.field_path is None
        assert "text" not in str(exc_info.value)


def test_model_decode_error_does_not_leak_secret_value() -> None:
    with pytest.raises(ModelDecodeError) as exc_info:
        parse_into(
            _Item,
            {"shortName": "ok", "nested": "secret-value-xyz"},
        )

    assert "secret-value-xyz" not in str(exc_info.value)


def test_parse_list_into_returns_models() -> None:
    from jaicp_api_client.models import parse_list_into

    items = parse_list_into(_Item, [{"shortName": "a"}, {"shortName": "b"}])

    assert [item.short_name for item in items] == ["a", "b"]


@pytest.mark.parametrize("bad", [{"shortName": "a"}, "text", None, 42])
def test_parse_list_into_rejects_non_list(bad: object) -> None:
    from jaicp_api_client.models import parse_list_into

    with pytest.raises(ModelDecodeError) as exc_info:
        parse_list_into(_Item, bad)

    assert exc_info.value.model == "list[_Item]"
    assert exc_info.value.field_path is None
    assert "text" not in str(exc_info.value)


def test_parse_list_into_reports_item_path_without_value() -> None:
    from jaicp_api_client.models import parse_list_into

    with pytest.raises(ModelDecodeError) as exc_info:
        parse_list_into(_Item, [{"shortName": "ok"}, {"shortName": 12345}])

    error = exc_info.value
    assert error.model == "list[_Item]"
    assert error.field_path == "[1].shortName"
    assert "string_type" in str(error)
    assert "12345" not in str(error)


def test_parse_string_list_returns_strings() -> None:
    assert parse_string_list(["a", "b"]) == ["a", "b"]


@pytest.mark.parametrize("bad", [{"a": 1}, "text", None, 42, ["ok", 1]])
def test_parse_string_list_rejects_bad_without_values(bad: object) -> None:
    with pytest.raises(ModelDecodeError) as exc_info:
        parse_string_list(bad)

    assert exc_info.value.model == "list[str]"
    assert "text" not in str(exc_info.value)
    assert "42" not in str(exc_info.value)


def test_epoch_ms_to_datetime_converts_ms_and_handles_empty() -> None:
    from datetime import UTC, datetime

    from jaicp_api_client.models.base import epoch_ms_to_datetime

    expected = datetime.fromtimestamp(1_700_000_000_000 / 1000, tz=UTC)
    assert epoch_ms_to_datetime(1_700_000_000_000) == expected
    assert epoch_ms_to_datetime(1_700_000_000_000).tzinfo is UTC
    assert epoch_ms_to_datetime(None) is None
    assert epoch_ms_to_datetime(0) is None


def test_epoch_ms_to_datetime_preserves_aware_and_normalizes_naive() -> None:
    from datetime import UTC, datetime, timedelta, timezone

    from jaicp_api_client.models.base import epoch_ms_to_datetime

    aware = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone(timedelta(hours=3)))
    assert epoch_ms_to_datetime(aware) is aware
    naive = datetime(2026, 1, 2, 3, 4, 5)
    normalized = epoch_ms_to_datetime(naive)
    assert normalized == naive.replace(tzinfo=UTC)
    assert normalized is not None and normalized.tzinfo is UTC


@pytest.mark.parametrize(
    "value",
    [True, False, "2026-01-02", [], {}, 10**100, float("inf"), float("nan")],
)
def test_epoch_ms_to_datetime_rejects_bad_types(value: object) -> None:
    from jaicp_api_client.models.base import epoch_ms_to_datetime

    with pytest.raises(ValueError):
        epoch_ms_to_datetime(value)
