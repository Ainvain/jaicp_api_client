"""Тесты моделей Project API на санитизированных ответах облака."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from jaicp_api_client.errors import ModelDecodeError
from jaicp_api_client.models.base import parse_into
from jaicp_api_client.models.project import (
    GitRepositoryConnection,
    JaicfParams,
    MlpSettings,
    Project,
    ProjectCreate,
    ProjectList,
    ProjectSettings,
    ProjectUpdate,
)
from jaicp_api_client.secrets import Secret

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> dict[str, Any]:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_parses_project_fixture() -> None:
    project = parse_into(Project, _load("project.json"))

    assert project.id == 1001
    assert project.name == "Demo project"
    assert project.short_name == "demo-project"
    assert project.last_modification_time == datetime(2026, 1, 15, 10, tzinfo=UTC)
    assert project.repository is not None
    assert project.project_settings_data is not None
    assert project.project_settings_data.language == "ru"
    assert project.project_settings_data.validation is not None
    assert project.project_settings_data.validation.phrase_validation_enabled is True
    assert project.bot_channels
    assert project.jaicf is not None


def test_parses_project_list_fixture() -> None:
    project_list = parse_into(ProjectList, _load("project_list.json"))

    assert project_list.paging.total_count == len(project_list.projects)
    assert project_list.projects


def test_keeps_unknown_project_field() -> None:
    data = _load("project.json")
    data["futureField"] = {"x": 1}

    project = parse_into(Project, data)

    assert project.model_extra == {"futureField": {"x": 1}}


def test_secret_fields_are_masked_in_project() -> None:
    data = _load("project.json")
    data["jaicf"]["externalBotToken"] = "bot-secret-value"

    project = parse_into(Project, data)

    assert project.jaicf is not None
    assert isinstance(project.jaicf.external_bot_token, Secret)
    assert "bot-secret-value" not in repr(project)


def test_repository_connection_password_is_secret() -> None:
    connection = GitRepositoryConnection(
        url="https://example.invalid/repo.git", password=Secret("repo-secret")
    )

    assert "repo-secret" not in repr(connection)
    assert (
        connection.model_dump(by_alias=True, exclude_unset=True)["password"]
        == "repo-secret"  # pragma: allowlist secret
    )  # pragma: allowlist secret


def test_mlp_access_key_is_secret() -> None:
    settings = MlpSettings.model_validate({"mlpAccessKey": "mlp-secret"})

    assert isinstance(settings.mlp_access_key, Secret)
    assert "mlp-secret" not in repr(settings)


def test_create_minimal_dumps_only_name() -> None:
    payload = ProjectCreate(name="Demo").model_dump(by_alias=True, exclude_unset=True)

    assert payload == {"name": "Demo"}


def test_create_and_update_use_project_settings_data_alias() -> None:
    settings = ProjectSettings(language="ru")
    create = ProjectCreate(name="Demo", project_settings=settings).model_dump(
        by_alias=True, exclude_unset=True
    )
    update = ProjectUpdate(name="Demo", project_settings=settings).model_dump(
        by_alias=True, exclude_unset=True
    )

    assert create["projectSettingsData"] == {"language": "ru"}
    assert "projectSettings" not in create
    assert update["projectSettingsData"] == {"language": "ru"}
    assert "projectSettings" not in update


def test_aliases_for_classic_ml_and_kernel_sizes() -> None:
    from jaicp_api_client.models.project import ClassicMLSettings, CnnSettings

    assert "C" in ClassicMLSettings.model_json_schema(by_alias=True)["properties"]
    assert "kernel_sizes" in CnnSettings.model_json_schema(by_alias=True)["properties"]
    parsed = parse_into(
        ProjectSettings,
        {
            "extendedSettings": {
                "classicMLSettings": {"C": 2, "lang": "ru"},
                "cnnSettings": {"lang": "ru", "kernel_sizes": [3, 4]},
            }
        },
    )
    assert parsed.extended_settings is not None
    assert parsed.extended_settings.classic_ml_settings is not None
    assert parsed.extended_settings.classic_ml_settings.c == 2
    assert parsed.extended_settings.cnn_settings is not None
    assert parsed.extended_settings.cnn_settings.kernel_sizes == [3, 4]
    dumped = parsed.extended_settings.model_dump(by_alias=True, exclude_unset=True)
    assert dumped["classicMLSettings"] == {"C": 2, "lang": "ru"}
    assert dumped["cnnSettings"] == {"lang": "ru", "kernel_sizes": [3, 4]}


def test_missing_required_field_reports_path() -> None:
    with pytest.raises(ModelDecodeError) as exc_info:
        parse_into(ProjectList, {"projects": []})

    assert exc_info.value.model == "ProjectList"
    assert exc_info.value.field_path == "paging"

    with pytest.raises(ModelDecodeError) as exc_info:
        parse_into(ProjectList, {"paging": {"pageNum": 0, "pageSize": 20, "totalCount": 0}})

    assert exc_info.value.field_path == "projects"


def test_jaicf_params_accept_plain_string_secret() -> None:
    params = JaicfParams.model_validate({"externalBotToken": "plain-token"})

    assert isinstance(params.external_bot_token, Secret)
    assert "plain-token" not in repr(params)


def test_schema_keys_match_specification() -> None:
    from jaicp_api_client.models.project import (
        ClassicMLSettings,
        Cleanup,
        CnnSettings,
        ExtendedProjectSettings,
        GitRepositoryConnectionRead,
        LogregSettings,
        ProjectChannelLink,
        ProjectSettings,
        SoftValidationSettings,
        StsSettings,
        TagLabel,
        TelephonyParams,
    )

    expected: dict[type, set[str]] = {
        Project: {
            "id",
            "name",
            "description",
            "shortName",
            "botChannelsType",
            "lastModificationTime",
            "tagLabels",
            "language",
            "repository",
            "defaultBranch",
            "contentDirectory",
            "operatorChannelId",
            "reportParameters",
            "projectCategory",
            "cleanup",
            "environment",
            "templateName",
            "warnings",
            "telephonyParams",
            "projectSettingsData",
            "botChannels",
            "jaicf",
            "product",
            "resteriskAcceptIncoming",
            "sessionCount",
        },
        ProjectCreate: {
            "name",
            "defaultBranch",
            "contentDirectory",
            "template",
            "gitRepository",
            "gitIntegration",
            "projectSettingsData",
            "cleanup",
            "botChannelsType",
            "telephonyParams",
            "jaicf",
        },
        ProjectUpdate: {"name", "description", "projectSettingsData"},
        ProjectSettings: {
            "language",
            "spellingCorrection",
            "classificationAlgorithm",
            "timezone",
            "extendedSettings",
            "shared",
            "validation",
        },
        GitRepositoryConnection: {"url", "login", "password", "authType", "justAiKey"},
        GitRepositoryConnectionRead: {"url", "login", "authType", "justAiKey"},
        Cleanup: {"dialogs", "olderThenDays"},
        TelephonyParams: {"callsBotChannelsType", "voiceUniqueName"},
        SoftValidationSettings: {
            "phraseValidationEnabled",
            "answerValidationEnabled",
            "phraseValidationThreshold",
            "answerValidationThreshold",
        },
        StsSettings: {"exactMatch", "patternMatch"},
        TagLabel: {"id", "tagName"},
        ProjectChannelLink: {"id", "channelType", "botserverBotId"},
        JaicfParams: {"isJaicfProject", "webHookUrl", "externalBotToken"},
        MlpSettings: {
            "restUrl",
            "mlpAccessKey",
            "noTraining",
            "trainingModel",
            "derivedModel",
            "nerModels",
            "markup",
        },
        ExtendedProjectSettings: {
            "classificationAlgorithmVersion",
            "patternsEnabled",
            "tokenizerEngine",
            "stsSettings",
            "cnnSettings",
            "classicMLSettings",
            "logregSettings",
            "dictionaryAutogeneration",
            "luceneAnalyzer",
            "shareIntents",
            "shareEntities",
            "disableHieroglyphicsTokenization",
            "allowedPatterns",
            "useShared",
            "zflPatternsEnabled",
            "zflExtractorTimeLimit",
            "modelId",
            "modelIdForExternalUsage",
            "mlp",
            "externalNluSettings",
        },
        ClassicMLSettings: {"C", "lang"},
        CnnSettings: {"lang", "kernel_sizes"},
        LogregSettings: {"C"},
    }
    for model, keys in expected.items():
        actual = set(model.model_json_schema(by_alias=True)["properties"])
        assert actual == keys, model.__name__


@pytest.mark.parametrize(
    "field",
    [
        "botChannelsType",
        "lastModificationTime",
        "tagLabels",
        "defaultBranch",
        "contentDirectory",
        "botChannels",
        "product",
    ],
)
def test_project_requires_spec_fields(field: str) -> None:
    data = _load("project.json")
    data.pop(field)

    with pytest.raises(ModelDecodeError) as exc_info:
        parse_into(Project, data)

    assert exc_info.value.field_path == field


def test_git_repository_connection_accepts_plain_string_password() -> None:
    connection = GitRepositoryConnection(password="plain-git-password")

    assert connection.model_dump(by_alias=True, exclude_unset=True) == {
        "password": "plain-git-password"  # pragma: allowlist secret
    }
