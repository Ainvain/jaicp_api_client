"""Тесты моделей Channel API на санитизированных ответах облака."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from jaicp_api_client.errors import ModelDecodeError
from jaicp_api_client.models.base import parse_into
from jaicp_api_client.models.channel import (
    Channel,
    ChannelCreate,
    ChannelList,
    ChannelUpdate,
    ChatWidgetOptions,
    ChatWidgetParams,
    RepositoryReference,
    TelephonyConfig,
)
from jaicp_api_client.secrets import Secret

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> dict[str, Any]:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_parses_channel_fixture() -> None:
    channel = parse_into(Channel, _load("channel.json"))

    assert channel.id == 1001
    assert channel.bot_id == "demo-project-1001"
    assert channel.channel_name == "Demo project"
    assert channel.channel_type == "CHAT_WIDGET"
    assert channel.is_auto_deploy is False
    assert channel.repository_reference == RepositoryReference(type="BRANCH", value="master")
    assert channel.chat_widget_params is not None
    assert channel.chat_widget_params.theme == "defaultv3"
    assert channel.chat_widget_params.widget_options.font == "Roboto"
    assert channel.is_removed is False
    assert channel.is_check_status is None
    assert channel.mass_messaging_restricted is False


def test_parses_channel_list_fixture() -> None:
    channel_list = parse_into(ChannelList, _load("channel_list.json"))

    assert len(channel_list.items) >= 1
    assert channel_list.items[0].id == 1001


def test_channel_tokens_are_masked() -> None:
    data = _load("channel.json")
    data["verifyToken"] = "verify-secret-value"
    data["applicationToken"] = "app-secret-value"

    channel = parse_into(Channel, data)

    assert isinstance(channel.access_token, Secret)
    assert isinstance(channel.verify_token, Secret)
    assert isinstance(channel.application_token, Secret)
    assert "synthetic-secret-value" not in repr(channel)
    assert "verify-secret-value" not in repr(channel)
    assert "app-secret-value" not in str(channel)


def test_custom_data_parses_chat_api_and_keeps_extra() -> None:
    data = _load("channel.json")
    data["customData"] = {
        "chatApi": {"blockForm": True, "callbackUrl": "https://example.invalid/callback"},
        "extraProvider": {"secret": "provider-secret-value"},  # pragma: allowlist secret
    }

    channel = parse_into(Channel, data)

    assert channel.custom_data is not None
    assert channel.custom_data.chat_api is not None
    assert channel.custom_data.chat_api.block_form is True
    assert channel.custom_data.chat_api.callback_url == "https://example.invalid/callback"
    assert channel.custom_data.model_extra == {
        "extraProvider": {"secret": "provider-secret-value"}  # pragma: allowlist secret
    }  # pragma: allowlist secret


def test_channel_create_dumps_only_set_fields() -> None:
    minimal = ChannelCreate(channel_type="CHAT_API").model_dump(by_alias=True, exclude_unset=True)

    assert minimal == {"channelType": "CHAT_API"}

    full = ChannelCreate(
        channel_type="CHAT_API",
        access_token=Secret("channel-token"),
        channel_name="Demo",
        is_auto_deploy=True,
        repository_reference=RepositoryReference(type="BRANCH", value="main"),
    ).model_dump(by_alias=True, exclude_unset=True)

    assert full == {
        "channelType": "CHAT_API",
        "accessToken": "channel-token",
        "channelName": "Demo",
        "isAutoDeploy": True,
        "repositoryReference": {"type": "BRANCH", "value": "main"},
    }


def test_channel_update_uses_is_block_alias() -> None:
    dumped = ChannelUpdate(is_block=True, channel_name="Demo").model_dump(
        by_alias=True, exclude_unset=True
    )

    assert dumped == {"isBlock": True, "channelName": "Demo"}
    assert "isBlocked" not in dumped


def test_chat_widget_hide_powered_by_just_ai_alias() -> None:
    assert "hidePoweredByJustAI" in ChatWidgetOptions.model_json_schema(by_alias=True)["properties"]

    options = ChatWidgetOptions.model_validate({"hidePoweredByJustAI": True})

    assert options.hide_powered_by_just_ai is True
    assert options.model_dump(by_alias=True, exclude_unset=True) == {"hidePoweredByJustAI": True}


def test_telephony_config_parses_and_masks_audio_token() -> None:
    config = parse_into(
        TelephonyConfig,
        {
            "asr": {"asrType": "YANDEX", "yandexAsrConfig": {"languageCode": "ru-RU"}},
            "audioToken": {"token": "audio-secret-value"},
        },
    )

    assert config.asr is not None
    assert config.asr.asr_type == "YANDEX"
    assert config.asr.yandex_asr_config is not None
    assert config.asr.yandex_asr_config.language_code == "ru-RU"
    assert config.audio_token is not None
    assert isinstance(config.audio_token.token, Secret)
    assert "audio-secret-value" not in repr(config)


def test_schema_keys_match_specification() -> None:
    expected: dict[type, set[str]] = {
        Channel: {
            "id",
            "botId",
            "channelName",
            "channelType",
            "isAutoDeploy",
            "accessToken",
            "operatorChannelId",
            "isRemoved",
            "isAutoCreated",
            "isBlocked",
            "isCheckStatus",
            "massMessagingRestricted",
            "creationTime",
            "modificationTime",
            "createdBy",
            "repositoryReference",
            "telephonyParams",
            "chatWidgetScriptUrl",
            "chatWidgetParams",
            "webhookUrl",
            "verifyToken",
            "applicationToken",
            "customData",
            "jaicfChannelId",
        },
        ChannelCreate: {
            "channelType",
            "accessToken",
            "channelName",
            "repositoryReference",
            "isAutoDeploy",
            "operatorChannelId",
            "chatWidgetParams",
            "telephonyParams",
            "customData",
            "jaicfChannelId",
        },
        ChannelUpdate: {
            "accessToken",
            "channelName",
            "repositoryReference",
            "isAutoDeploy",
            "operatorChannelId",
            "chatWidgetParams",
            "telephonyParams",
            "customData",
            "isBlock",
        },
        RepositoryReference: {"type", "value"},
        ChatWidgetOptions: {
            "showLogo",
            "logo",
            "percentage",
            "copySource",
            "headline",
            "names",
            "sendBtn",
            "blockForm",
            "avatar",
            "linkPreview",
            "captions",
            "fileUpload",
            "position",
            "involvement",
            "bubble",
            "sessionByUserMessage",
            "positionOffset",
            "palette",
            "font",
            "sizes",
            "buttonsSamePlace",
            "soundNotification",
            "embedmentContainer",
            "showCloseButton",
            "showSpinner",
            "hidePoweredByJustAI",
            "isAutoDeploy",
        },
        ChatWidgetParams: {"theme", "position", "percentage", "widgetOptions"},
        TelephonyConfig: {
            "asr",
            "tts",
            "projectSettings",
            "noiseConfig",
            "asrTtsDiagnosticModeConfig",
            "internalTrunkConfig",
            "audioToken",
        },
    }
    for model, keys in expected.items():
        actual = set(model.model_json_schema(by_alias=True)["properties"])
        assert actual == keys, model.__name__


@pytest.mark.parametrize(
    "field",
    [
        "botId",
        "channelName",
        "channelType",
        "isAutoDeploy",
        "isRemoved",
        "isAutoCreated",
        "isBlocked",
        "creationTime",
        "modificationTime",
        "createdBy",
    ],
)
def test_channel_requires_spec_fields(field: str) -> None:
    data = _load("channel.json")
    data.pop(field)

    with pytest.raises(ModelDecodeError) as exc_info:
        parse_into(Channel, data)

    assert exc_info.value.field_path == field


def test_repository_reference_requires_value() -> None:
    with pytest.raises(ModelDecodeError) as exc_info:
        parse_into(RepositoryReference, {"type": "BRANCH"})

    assert exc_info.value.field_path == "value"


def test_request_models_accept_plain_string_tokens() -> None:
    created = ChannelCreate(channel_type="CHAT_API", access_token="plain-channel-token").model_dump(
        by_alias=True, exclude_unset=True
    )
    updated = ChannelUpdate(access_token="plain-channel-token").model_dump(
        by_alias=True, exclude_unset=True
    )

    assert created["accessToken"] == "plain-channel-token"
    assert updated["accessToken"] == "plain-channel-token"


def test_channel_create_custom_data_is_object_only() -> None:
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        ChannelCreate(channel_type="CHAT_API", custom_data="not-an-object")
