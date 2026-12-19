"""Тесты моделей веб-контура (envvars, secrets, check-authorized)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from jaicp_api_client.errors import ModelDecodeError
from jaicp_api_client.models.base import parse_into
from jaicp_api_client.secrets import Secret
from jaicp_api_client.web.models import (
    Account,
    AccountRef,
    AuthorizedSession,
    EnvVar,
    SecretMetadata,
)


def _envvar_payload() -> dict[str, object]:
    return {
        "accountId": 1001,
        "projectId": "demo-project",
        "envVarName": "R2_VAR",
        "envVarValue": "plain-value-123",
        "creationDate": 1797602260084,
        "updateDate": 1797602260369,
        "lastUserId": "1002",
        "exported": True,
        "published": False,
        "toDelete": False,
    }


def test_envvar_parses_ms_dates_and_masks_value() -> None:
    envvar = parse_into(EnvVar, _envvar_payload())

    assert envvar.account_id == 1001
    assert envvar.project_id == "demo-project"
    assert envvar.env_var_name == "R2_VAR"
    assert envvar.env_var_value == Secret("plain-value-123")
    assert envvar.creation_date == datetime.fromtimestamp(1797602260084 / 1000, tz=UTC)
    assert envvar.update_date == datetime.fromtimestamp(1797602260369 / 1000, tz=UTC)
    assert envvar.last_user_id == "1002"
    assert envvar.exported is True
    assert envvar.published is False
    assert envvar.to_delete is False
    assert "plain-value-123" not in repr(envvar)
    assert "plain-value-123" not in str(envvar)


def test_envvar_rejects_non_numeric_ms_date() -> None:
    data = _envvar_payload()
    data["creationDate"] = "not-a-number"

    with pytest.raises(ModelDecodeError) as exc_info:
        parse_into(EnvVar, data)

    assert exc_info.value.model == "EnvVar"
    assert exc_info.value.field_path == "creationDate"
    assert "not-a-number" not in str(exc_info.value)


def test_secret_metadata_parses_iso_date() -> None:
    metadata = parse_into(
        SecretMetadata,
        {
            "accountId": 1001,
            "projectId": "demo-project",
            "secretName": "R2_SECRET",  # pragma: allowlist secret
            "creationDate": "2026-01-15T10:00:00.000Z",
            "updateDate": "2026-01-15T10:05:00",
            "lastUserId": "1002",
        },
    )

    assert metadata.secret_name == "R2_SECRET"  # pragma: allowlist secret
    assert metadata.creation_date == datetime(2026, 1, 15, 10, 0, tzinfo=UTC)
    assert metadata.update_date == datetime(2026, 1, 15, 10, 5, tzinfo=UTC)
    assert metadata.last_user_id == "1002"


def test_authorized_session_parses_account_id_and_optional_accounts() -> None:
    session = parse_into(
        AuthorizedSession,
        {"userData": {"accountId": 1001, "email": "ignored@example.invalid"}},
    )

    assert session.user_data.account_id == 1001
    assert session.user_data.accounts == []
    assert session.user_data.model_extra == {"email": "ignored@example.invalid"}

    with_accounts = parse_into(
        AuthorizedSession,
        {
            "userData": {
                "accountId": 1001,
                "accounts": [{"accountId": 1001, "accountShortName": "demo"}],
            }
        },
    )
    assert [account.account_id for account in with_accounts.user_data.accounts] == [1001]


def test_authorized_session_requires_account_id() -> None:
    with pytest.raises(ModelDecodeError) as exc_info:
        parse_into(AuthorizedSession, {"userData": {}})

    assert exc_info.value.model == "AuthorizedSession"
    assert exc_info.value.field_path == "userData.accountId"


def test_schema_keys_match_web_api() -> None:
    assert set(EnvVar.model_json_schema(by_alias=True)["properties"]) == {
        "accountId",
        "projectId",
        "envVarName",
        "envVarValue",
        "creationDate",
        "updateDate",
        "lastUserId",
        "exported",
        "published",
        "toDelete",
    }
    assert set(SecretMetadata.model_json_schema(by_alias=True)["properties"]) == {
        "accountId",
        "projectId",
        "secretName",
        "creationDate",
        "updateDate",
        "lastUserId",
    }


def test_account_parses_all_fields_and_hides_details() -> None:
    account = parse_into(
        Account,
        {
            "accountId": 1001,
            "accountShortName": "demo-account",
            "accountOwner": True,
            "accountVerificationStatus": "ACCOUNT_VERIFIED",
            "countryIsoCode": "RU",
            "permissions": ["PROJECTS_READ", "PROJECTS_WRITE"],
            "features": ["analytics"],
            "groups": [{"id": 1, "name": "demo-group"}],
            "extraField": "extra-secret",
        },
    )

    assert account.account_id == 1001
    assert account.account_short_name == "demo-account"
    assert account.account_owner is True
    assert account.account_verification_status == "ACCOUNT_VERIFIED"
    assert account.country_iso_code == "RU"
    assert account.permissions == ["PROJECTS_READ", "PROJECTS_WRITE"]
    assert account.features == ["analytics"]
    assert account.groups == [{"id": 1, "name": "demo-group"}]
    assert account.is_current is False
    assert account.model_extra == {"extraField": "extra-secret"}
    assert repr(account) == "Account(is_current=False)"
    assert str(account) == "Account(is_current=False)"
    for secret in (
        "1001",
        "demo-account",
        "PROJECTS_READ",
        "analytics",
        "demo-group",
        "extra-secret",
    ):
        assert secret not in repr(account)
        assert secret not in str(account)


def test_account_minimal_and_null_list_defaults() -> None:
    minimal = parse_into(Account, {"accountId": 1001})
    assert minimal.account_short_name is None
    assert minimal.account_owner is None
    assert minimal.is_current is False
    assert minimal.permissions == []
    assert minimal.features == []
    assert minimal.groups == []

    with_nulls = parse_into(
        Account,
        {
            "accountId": 1001,
            "permissions": None,
            "features": None,
            "groups": None,
        },
    )
    assert with_nulls.permissions == []
    assert with_nulls.features == []
    assert with_nulls.groups == []


def test_account_groups_accepts_arbitrary_json_elements() -> None:
    account = parse_into(Account, {"accountId": 1001, "groups": ["group-a", 1, {"x": True}]})

    assert account.groups == ["group-a", 1, {"x": True}]


@pytest.mark.parametrize(
    "payload",
    [
        {"accountId": True},
        {"accountId": 0},
        {"accountId": -1},
        {"accountId": "1001"},
        {"accountId": 1001, "accountOwner": 1},
        {"accountId": 1001, "accountOwner": 0},
        {"accountId": 1001, "accountOwner": "true"},
        {"accountId": 1001, "permissions": ["ok", 1]},
        {"accountId": 1001, "accountOwner": "bad-secret-value"},
        {"accountId": 1001, "features": "x"},
        {"accountId": 1001, "groups": {"a": 1}},
    ],
)
def test_account_rejects_invalid_field_types(payload: dict[str, object]) -> None:
    with pytest.raises(ModelDecodeError) as exc_info:
        parse_into(Account, payload)

    assert exc_info.value.model == "Account"
    assert "bad-secret-value" not in str(exc_info.value)


def test_account_ignores_incoming_current_flags() -> None:
    account = parse_into(
        Account,
        {"accountId": 1001, "isCurrent": True, "is_current": True},
    )

    assert account.is_current is False
    assert "isCurrent" not in account.model_extra
    assert "is_current" not in account.model_extra


def test_authorized_session_normalizes_null_accounts() -> None:
    session = parse_into(AuthorizedSession, {"userData": {"accountId": 1001, "accounts": None}})

    assert session.user_data.accounts == []


def test_authorized_session_rejects_non_list_accounts() -> None:
    with pytest.raises(ModelDecodeError) as exc_info:
        parse_into(AuthorizedSession, {"userData": {"accountId": 1001, "accounts": "x"}})

    assert exc_info.value.model == "AuthorizedSession"
    assert exc_info.value.field_path == "userData.accounts"


def test_account_ref_is_compatibility_alias() -> None:
    from jaicp_api_client.web.models import Account

    assert AccountRef is Account


@pytest.mark.parametrize("account_id", [True, False, 0, -1, "1001"])
def test_authorized_session_rejects_invalid_account_id(account_id: object) -> None:
    with pytest.raises(ModelDecodeError) as exc_info:
        parse_into(
            AuthorizedSession,
            {"userData": {"accountId": account_id, "accounts": []}},
        )

    assert exc_info.value.model == "AuthorizedSession"
    assert exc_info.value.field_path == "userData.accountId"
