"""Модели Channel API (спецификация bot-channel-api)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import Field

from jaicp_api_client.models.base import ApiModel
from jaicp_api_client.models.telephony import TelephonyConfig
from jaicp_api_client.secrets import Secret


class ShowToggle(ApiModel):
    """Флаг показа элемента виджета."""

    show: bool | None = None


class Headline(ApiModel):
    """Заголовок виджета."""

    show: bool | None = None
    text: str | None = None


class Names(ApiModel):
    """Имена участников в виджете."""

    show: bool | None = None
    assistant_name: str | None = None
    user_name: str | None = None
    operator_default_name: str | None = None


class Avatar(ApiModel):
    """Аватары виджета."""

    show: bool | None = None
    assistant_avatar_url: str | None = None
    operator_avatar_url: str | None = None
    size: int | None = None
    user_avatar_url: str | None = None


class Captions(ApiModel):
    """Подписи виджета."""

    input_placeholder: str | None = None


class FileUpload(ApiModel):
    """Настройки загрузки файлов в виджете."""

    show: bool | None = None
    upload_error_message: str | None = None
    too_big_file_message: str | None = None


class Involvement(ApiModel):
    """Настройки вовлечения виджета."""

    enabled: bool | None = None
    events: list[dict[str, Any]] | None = None


class Bubble(ApiModel):
    """Всплывающее сообщение виджета."""

    show: bool | None = None
    delay: int | None = None
    bubbletext: str | None = None
    mobile_bubbletext: str | None = None


class SessionByUserMessage(ApiModel):
    """Сессия по сообщению пользователя."""

    show: bool | None = None
    welcomemessage: str | None = None
    delay: int | None = None
    buttons_show: bool | None = None
    buttons: list[dict[str, Any]] | None = None


class PositionOffset(ApiModel):
    """Смещение виджета."""

    bottom: int | None = None
    right: int | None = None


class Palette(ApiModel):
    """Палитра виджета."""

    headline_background_color: str | None = None
    headline_text_color: str | None = None
    chat_background_color: str | None = None
    chat_background_opacity: int | None = None
    user_message_background_color: str | None = None
    user_message_text_color: str | None = None
    bot_message_background_color: str | None = None
    bot_message_text_color: str | None = None
    form_buttons_color: str | None = None
    form_text_color: str | None = None
    avatar: dict[str, Any] | None = None


class Sizes(ApiModel):
    """Размеры шрифтов виджета."""

    font: str | None = None
    avatar: str | None = None


class SoundNotification(ApiModel):
    """Звуковое уведомление виджета."""

    option: str | None = None
    sound: str | None = None


class EmbedmentContainer(ApiModel):
    """Контейнер встраивания виджета."""

    id: str | None = None
    enabled: bool | None = None


class ChatWidgetOptions(ApiModel):
    """Настройки виджета чата (спецификация плюс подтверждённые облаком поля)."""

    show_logo: bool | None = None
    logo: str | None = None
    percentage: int | None = None
    copy_source: str | None = None
    headline: Headline | None = None
    names: Names | None = None
    send_btn: ShowToggle | None = None
    block_form: ShowToggle | None = None
    avatar: Avatar | None = None
    link_preview: ShowToggle | None = None
    captions: Captions | None = None
    file_upload: FileUpload | None = None
    position: str | None = None
    involvement: Involvement | None = None
    bubble: Bubble | None = None
    session_by_user_message: SessionByUserMessage | None = None
    position_offset: PositionOffset | None = None
    palette: Palette | None = None
    font: str | None = None
    sizes: Sizes | None = None
    buttons_same_place: bool | None = None
    sound_notification: SoundNotification | None = None
    embedment_container: EmbedmentContainer | None = None
    show_close_button: bool | None = None
    show_spinner: bool | None = None
    hide_powered_by_just_ai: bool | None = Field(default=None, alias="hidePoweredByJustAI")
    is_auto_deploy: bool | None = None


class ChatWidgetParams(ApiModel):
    """Параметры виджета канала."""

    theme: str | None = None
    position: str | None = None
    percentage: int | None = None
    widget_options: ChatWidgetOptions | None = None


class ChatApiCustomData(ApiModel):
    """Настройки канала CHAT_API в `customData`."""

    block_form: bool | None = None
    callback_url: str | None = None


class BotChannelCustomData(ApiModel):
    """Провайдерские данные канала.

    Типизирована только секция `chatApi`; остальные ключи провайдеров
    сохраняются в `model_extra` и могут содержать секреты, поэтому модель
    целиком не логируется.
    """

    chat_api: ChatApiCustomData | None = None


class RepositoryReference(ApiModel):
    """Ссылка канала на ветку или иную ссылку репозитория."""

    type: str = "BRANCH"
    value: str


class BotChannelTelephonyParams(ApiModel):
    """Параметры телефонного канала."""

    sip_trunk_id: int | None = None
    recording_enabled: bool | None = None
    accept_incoming: bool | None = None
    config: TelephonyConfig | None = None


class Channel(ApiModel):
    """Канал JAICP в ответе Channel API."""

    id: int
    bot_id: str
    channel_name: str
    channel_type: str
    is_auto_deploy: bool
    access_token: Secret | None = None
    operator_channel_id: str | None = None
    is_removed: bool
    is_auto_created: bool
    is_blocked: bool
    creation_time: datetime
    modification_time: datetime
    created_by: int
    repository_reference: RepositoryReference | None = None
    telephony_params: BotChannelTelephonyParams | None = None
    chat_widget_script_url: str | None = None
    chat_widget_params: ChatWidgetParams | None = None
    webhook_url: str | None = None
    verify_token: Secret | None = None
    application_token: Secret | None = None
    # В ответе облако отдаёт строку или объект; в запросе — объект.
    custom_data: BotChannelCustomData | str | None = None
    jaicf_channel_id: str | None = None
    is_check_status: bool | None = None
    mass_messaging_restricted: bool | None = None


class ChannelCreate(ApiModel):
    """Тело запроса на создание канала."""

    channel_type: str
    access_token: Secret | str | None = None
    channel_name: str | None = None
    repository_reference: RepositoryReference | None = None
    is_auto_deploy: bool | None = None
    operator_channel_id: str | None = None
    chat_widget_params: ChatWidgetParams | None = None
    telephony_params: BotChannelTelephonyParams | None = None
    custom_data: BotChannelCustomData | None = None
    jaicf_channel_id: str | None = None


class ChannelUpdate(ApiModel):
    """Тело запроса на изменение канала.

    `channel_name` и `access_token` со значением `None` означают «не менять»;
    остальные поля уходят как заданы (явный `None` — как `null`).
    """

    channel_name: str | None = None
    access_token: Secret | str | None = None
    repository_reference: RepositoryReference | None = None
    is_auto_deploy: bool | None = None
    operator_channel_id: str | None = None
    chat_widget_params: ChatWidgetParams | None = None
    telephony_params: BotChannelTelephonyParams | None = None
    custom_data: BotChannelCustomData | None = None
    is_block: bool | None = None


class ChannelList(ApiModel):
    """Конверт списка каналов."""

    items: list[Channel]
