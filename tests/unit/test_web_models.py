"""Тесты моделей веб-контура (envvars, secrets, check-authorized)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from jaicp_api_client.errors import ModelDecodeError
from jaicp_api_client.models.base import parse_into
from jaicp_api_client.secrets import Secret
from jaicp_api_client.web.models import AuthorizedSession, EnvVar, SecretMetadata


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
