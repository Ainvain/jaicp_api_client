"""Тесты моделей справочников, выборок, меток и экспериментов Reporter API."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import pytest
from pydantic import ValidationError

from jaicp_api_client.models.pagination import Pagination
from jaicp_api_client.models.reporter import (
    AutomationReport,
    ClientExtendedInfo,
    ClientInfo,
    ClientsPage,
    ComparisonOption,
    ExperimentJoinedSessions,
    ExtendedMessage,
    FilterInfo,
    FilterOption,
    FilterSettings,
    IntervalFilterOptions,
    MessageLabel,
    MessageLabelCreate,
    MessageLabelGroup,
    MessageLabelUpdate,
    MessagesPage,
    ProjectUniqueClients,
    ScenarioExperiment,
    ScenarioExperimentBranch,
    ScenarioExperimentCreate,
    SessionInfo,
    SessionLabel,
    SessionLabelCreate,
    SessionsPage,
    StatsSeries,
    TimestampToValue,
)


def _filter_info_fixture() -> dict[str, Any]:
    return {
        "key": "AUTOMATION_STATUS",
        "type": "RADIO",
        "label": "Статус автоматизации",
        "isDefault": True,
        "isRequired": False,
        "settings": {
            "key": "AUTOMATION_STATUS",
            "type": "RADIO",
            "filterDependent": False,
            "withFilterInput": True,
            "placeholder": "Выберите значение",
            "helpMessage": "Подсказка",
            "helpLink": "https://example.invalid/help",
            "defaultValue": {"option": "ANY"},
            "staticOptions": [
                {
                    "value": "YES",
                    "label": "Да",
                    "isSelected": True,
                    "frequency": 42,
                    "parentValue": None,
                    "childValues": None,
                    "extraOption": "лишнее-значение-опции",
                }
            ],
            "comparisonOptions": [
                {
                    "type": "EQUALS",
                    "label": "Равно",
                    "isDefault": True,
                    "extraComparison": "лишнее-сравнение",
                }
            ],
            "extraSetting": "лишняя-настройка",
        },
        "extraTop": "лишнее-поле",
    }


def _session_fixture() -> dict[str, Any]:
    return {
        "sessionId": "session-secret-id",
        "projectShortName": "demo",
        "channelType": "telegram",
        "botId": "bot-1",
        "client": {
            "id": "client-secret-id",
            "firstName": "Иван",
            "lastName": "Иванов",
            "username": "ivan-login",
        },
        "startTime": "2026-12-19T10:11:12.345Z",
        "firstQuestion": "секретный-первый-вопрос",
        "lastQuestion": "секретный-последний-вопрос",
        "questionCount": 3,
        "duration": 120,
        "sessionResult": "секретный-результат",
        "sessionData": {"nested": {"value": 7}, "count": 2},
        "isLivechat": True,
        "labels": [{"id": 1, "name": "VIP", "priority": 10}],
        "responseData": {"answer": "секретный-ответ"},
        "customFields": {"field": "секретное-поле"},
        "callTaskId": 9,
        "isCallIncoming": False,
        "audioFileUrl": "https://example.invalid/audio",
        "unknownField": "секретное-лишнее-поле",
    }


def _message_fixture() -> dict[str, Any]:
    return {
        "sessionId": "message-session-secret",
        "projectShortName": "demo",
        "channelType": "telegram",
        "botId": "bot-1",
        "client": {"id": "client-1", "firstName": "Иван"},
        "sessionStartTime": "2026-12-19T10:11:12.000Z",
        "timestamp": "2026-12-19T10:11:15.500Z",
        "questionId": "question-1",
        "isLivechat": False,
        "question": "секретный-вопрос-сообщения",
        "textAnswer": "секретный-текст-ответа",
        "event": "event-1",
        "operatorInfo": {"name": "secret-operator"},
        "nlpInfo": {"intent": "secret-intent"},
        "pageName": "Страница заказа",
        "previousPageName": "Главная страница",
        "callTaskId": 9,
        "isCallIncoming": True,
        "requestData": {"request": "secret-request"},
        "data": {"key": "secret-data"},
        "responseData": {"response": "secret-response"},
        "utterancesJson": [{"text": "secret-utterance"}],
        "exception": "secret-exception",
        "processingTime": 15,
        "labels": [
            {
                "id": 2,
                "name": "Метка",
                "priority": 5,
                "group": {"id": 1, "name": "Группа", "priority": 1},
            }
        ],
        "sessionLabels": [{"id": 3, "name": "VIP", "priority": 10}],
        "cleaned": True,
        "comment": "secret-comment",
        "unknownMessageField": "секретное-лишнее-сообщения",
    }


def _client_extended_fixture() -> dict[str, Any]:
    return {
        "id": "client-extended-secret-id",
        "firstName": "Пётр",
        "lastName": "Петров",
        "username": "petr-login",
        "accountId": 1001,
        "projectShortName": "demo",
        "channelType": "telegram",
        "botId": "bot-1",
        "lastSessionId": "last-session-1",
        "joinDate": "2026-12-18T09:00:00.000Z",
        "lastVisitDate": "2026-12-19T09:30:00.000Z",
        "isBlocked": True,
        "blockReason": "secret-block-reason",
        "blockedBy": 42,
        "blockDate": None,
    }


def test_filter_dictionaries_parse_fixture_with_extra_fields() -> None:
    info = FilterInfo.model_validate(_filter_info_fixture())

    assert info.key == "AUTOMATION_STATUS"
    assert info.type == "RADIO"
    assert info.label == "Статус автоматизации"
    assert info.is_default is True
    assert info.is_required is False
    assert info.model_extra == {"extraTop": "лишнее-поле"}
    assert info.settings is not None
    settings = info.settings
    assert isinstance(settings, FilterSettings)
    assert settings.key == "AUTOMATION_STATUS"
    assert settings.type == "RADIO"
    assert settings.filter_dependent is False
    assert settings.with_filter_input is True
    assert settings.placeholder == "Выберите значение"
    assert settings.help_message == "Подсказка"
    assert settings.help_link == "https://example.invalid/help"
    assert settings.default_value == {"option": "ANY"}
    assert settings.model_extra == {"extraSetting": "лишняя-настройка"}

    assert len(settings.static_options) == 1
    option = settings.static_options[0]
    assert isinstance(option, FilterOption)
    assert option.value == "YES"
    assert option.label == "Да"
    assert option.is_selected is True
    assert option.frequency == 42
    assert option.parent_value is None
    assert option.child_values is None
    assert option.model_extra == {"extraOption": "лишнее-значение-опции"}

    assert len(settings.comparison_options) == 1
    comparison = settings.comparison_options[0]
    assert isinstance(comparison, ComparisonOption)
    assert comparison.type == "EQUALS"
    assert comparison.label == "Равно"
    assert comparison.is_default is True
    assert comparison.model_extra == {"extraComparison": "лишнее-сравнение"}

    minimal = FilterInfo.model_validate({"key": "X", "type": "TEXT", "label": "X"})
    assert minimal.is_default is False
    assert minimal.is_required is False
    assert minimal.settings is None

    default_settings = FilterSettings()
    assert default_settings.static_options == []
    assert default_settings.comparison_options == []


def test_interval_filter_options_parse() -> None:
    options = IntervalFilterOptions.model_validate({"minValue": 0.0, "maxValue": 12.0})

    assert options.min_value == 0.0
    assert options.max_value == 12.0


@pytest.mark.parametrize("text_fn", [repr, str])
def test_client_info_text_hides_identity(text_fn: Callable[[object], str]) -> None:
    client = ClientInfo.model_validate(
        {
            "id": "client-secret-id",
            "firstName": "Иван",
            "lastName": "Иванов",
            "username": "ivan-login",
        }
    )
    text = text_fn(client)

    assert text == "ClientInfo(id=***)"
    for hidden in ("client-secret-id", "Иван", "Иванов", "ivan-login"):
        assert hidden not in text


def test_session_info_parses_fixture() -> None:
    session = SessionInfo.model_validate(_session_fixture())

    assert session.session_id == "session-secret-id"
    assert session.project_short_name == "demo"
    assert session.channel_type == "telegram"
    assert session.bot_id == "bot-1"
    assert session.client.id == "client-secret-id"
    assert session.start_time == datetime(2026, 12, 19, 10, 11, 12, 345000, tzinfo=UTC)
    assert session.start_time.tzinfo is UTC
    assert session.first_question == "секретный-первый-вопрос"
    assert session.last_question == "секретный-последний-вопрос"
    assert session.question_count == 3
    assert session.duration == 120
    assert session.session_result == "секретный-результат"
    assert session.session_data == {"nested": {"value": 7}, "count": 2}
    assert session.is_livechat is True
    assert session.labels == [SessionLabel(id=1, name="VIP", priority=10)]
    assert session.response_data == {"answer": "секретный-ответ"}
    assert session.custom_fields == {"field": "секретное-поле"}
    assert session.call_task_id == 9
    assert session.is_call_incoming is False
    assert session.audio_file_url == "https://example.invalid/audio"
    assert session.model_extra == {"unknownField": "секретное-лишнее-поле"}


@pytest.mark.parametrize("text_fn", [repr, str])
def test_session_info_text_hides_sensitive_fields(text_fn: Callable[[object], str]) -> None:
    session = SessionInfo.model_validate(_session_fixture())
    text = text_fn(session)

    assert text == (
        "SessionInfo(session_id=***, project_short_name='demo', "
        "channel_type='telegram', question_count=3)"
    )
    for hidden in (
        "session-secret-id",
        "секретный-первый-вопрос",
        "секретный-последний-вопрос",
        "секретный-результат",
        "session_data",
        "response_data",
        "custom_fields",
        "секретный-ответ",
        "секретное-поле",
        "unknownField",
        "секретное-лишнее-поле",
    ):
        assert hidden not in text


def test_session_info_rejects_invalid_start_time() -> None:
    payload = _session_fixture()
    payload["startTime"] = "not-a-date"

    with pytest.raises(ValidationError):
        SessionInfo.model_validate(payload)


def test_extended_message_parses_fixture() -> None:
    message = ExtendedMessage.model_validate(_message_fixture())

    assert message.session_id == "message-session-secret"
    assert message.project_short_name == "demo"
    assert message.channel_type == "telegram"
    assert message.bot_id == "bot-1"
    assert message.client.id == "client-1"
    assert message.session_start_time == datetime(2026, 12, 19, 10, 11, 12, tzinfo=UTC)
    assert message.timestamp == datetime(2026, 12, 19, 10, 11, 15, 500000, tzinfo=UTC)
    assert message.question_id == "question-1"
    assert message.is_livechat is False
    assert message.question == "секретный-вопрос-сообщения"
    assert message.text_answer == "секретный-текст-ответа"
    assert message.event == "event-1"
    assert message.operator_info == {"name": "secret-operator"}
    assert message.nlp_info == {"intent": "secret-intent"}
    assert message.page_name == "Страница заказа"
    assert message.previous_page_name == "Главная страница"
    assert message.call_task_id == 9
    assert message.is_call_incoming is True
    assert message.request_data == {"request": "secret-request"}
    assert message.data == {"key": "secret-data"}
    assert message.response_data == {"response": "secret-response"}
    assert message.utterances_json == [{"text": "secret-utterance"}]
    assert message.exception == "secret-exception"
    assert message.processing_time == 15
    assert message.cleaned is True
    assert message.comment == "secret-comment"
    assert message.labels == [
        MessageLabel(
            id=2,
            name="Метка",
            priority=5,
            group=MessageLabelGroup(id=1, name="Группа", priority=1),
        )
    ]
    assert message.session_labels == [SessionLabel(id=3, name="VIP", priority=10)]
    assert message.model_extra == {"unknownMessageField": "секретное-лишнее-сообщения"}


@pytest.mark.parametrize("text_fn", [repr, str])
def test_extended_message_text_hides_text_and_data(text_fn: Callable[[object], str]) -> None:
    message = ExtendedMessage.model_validate(_message_fixture())
    text = text_fn(message)

    assert text == "ExtendedMessage(<скрыто>)"
    for hidden in (
        "секретный-вопрос-сообщения",
        "секретный-текст-ответа",
        "secret-data",
        "secret-response",
        "secret-utterance",
        "unknownMessageField",
        "секретное-лишнее-сообщения",
    ):
        assert hidden not in text


def test_extended_message_rejects_invalid_timestamp() -> None:
    payload = _message_fixture()
    payload["timestamp"] = "not-a-date"

    with pytest.raises(ValidationError):
        ExtendedMessage.model_validate(payload)


def test_client_extended_info_parses_fixture() -> None:
    client = ClientExtendedInfo.model_validate(_client_extended_fixture())

    assert client.id == "client-extended-secret-id"
    assert client.first_name == "Пётр"
    assert client.last_name == "Петров"
    assert client.username == "petr-login"
    assert client.account_id == 1001
    assert client.project_short_name == "demo"
    assert client.channel_type == "telegram"
    assert client.bot_id == "bot-1"
    assert client.last_session_id == "last-session-1"
    assert client.join_date == datetime(2026, 12, 18, 9, 0, 0, tzinfo=UTC)
    assert client.last_visit_date == datetime(2026, 12, 19, 9, 30, 0, tzinfo=UTC)
    assert client.is_blocked is True
    assert client.block_reason == "secret-block-reason"
    assert client.blocked_by == 42
    assert client.block_date is None


@pytest.mark.parametrize("text_fn", [repr, str])
def test_client_extended_info_text_hides_identity(text_fn: Callable[[object], str]) -> None:
    client = ClientExtendedInfo.model_validate(_client_extended_fixture())
    text = text_fn(client)

    assert text == "ClientExtendedInfo(id=***)"
    for hidden in (
        "client-extended-secret-id",
        "Пётр",
        "Петров",
        "petr-login",
    ):
        assert hidden not in text


def _paging_fixture() -> dict[str, int]:
    return {"pageNum": 0, "pageSize": 20, "totalCount": 1}


def test_sessions_page_parses() -> None:
    page = SessionsPage.model_validate(
        {
            "paging": _paging_fixture(),
            "sessions": [_session_fixture()],
            "filterSetId": "filter-set-1",
        }
    )

    assert isinstance(page.paging, Pagination)
    assert page.paging.total_count == 1
    assert len(page.sessions) == 1
    assert page.sessions[0].session_id == "session-secret-id"
    assert page.filter_set_id == "filter-set-1"

    empty = SessionsPage.model_validate({"paging": _paging_fixture(), "sessions": []})
    assert empty.sessions == []
    assert empty.filter_set_id is None


def test_messages_page_parses() -> None:
    page = MessagesPage.model_validate(
        {
            "paging": _paging_fixture(),
            "messages": [_message_fixture()],
            "filterSetId": "filter-set-2",
        }
    )

    assert isinstance(page.paging, Pagination)
    assert len(page.messages) == 1
    assert page.messages[0].question_id == "question-1"
    assert page.filter_set_id == "filter-set-2"


def test_clients_page_parses() -> None:
    page = ClientsPage.model_validate(
        {
            "paging": _paging_fixture(),
            "clients": [_client_extended_fixture()],
            "filterSetId": "filter-set-3",
        }
    )

    assert isinstance(page.paging, Pagination)
    assert len(page.clients) == 1
    assert page.clients[0].id == "client-extended-secret-id"
    assert page.filter_set_id == "filter-set-3"


def test_stats_models_parse() -> None:
    series = StatsSeries.model_validate(
        {
            "stats": [{"ts": 1797686588387, "value": 1.5}],
            "totalCount": 1.5,
            "filterSetId": "filter-set-4",
        }
    )

    assert series.stats == [TimestampToValue(ts=1797686588387, value=1.5)]
    assert series.total_count == 1.5
    assert series.filter_set_id == "filter-set-4"

    empty = StatsSeries.model_validate({"totalCount": 0.0})
    assert empty.stats == []
    assert empty.filter_set_id is None


def test_unique_clients_and_automation_report_models() -> None:
    unique = ProjectUniqueClients.model_validate({"projectShortName": "demo", "totalCount": 5})

    assert unique.project_short_name == "demo"
    assert unique.total_count == 5

    report = AutomationReport(
        total_sessions=10,
        without_transfer_sessions=8,
        transferred_sessions=2,
        share=0.8,
    )
    assert report.total_sessions == 10
    assert report.without_transfer_sessions == 8
    assert report.transferred_sessions == 2
    assert report.share == 0.8

    no_sessions = AutomationReport(
        total_sessions=0,
        without_transfer_sessions=0,
        transferred_sessions=0,
        share=None,
    )
    assert no_sessions.share is None


def test_session_and_message_labels_parse() -> None:
    session_label = SessionLabel.model_validate({"id": 1, "name": "VIP", "priority": 10})
    assert session_label == SessionLabel(id=1, name="VIP", priority=10)

    group = MessageLabelGroup.model_validate({"id": 5, "name": "Группа", "priority": 2})
    assert group == MessageLabelGroup(id=5, name="Группа", priority=2)

    message_label = MessageLabel.model_validate(
        {
            "id": 7,
            "name": "Жалоба",
            "priority": 3,
            "group": {"id": 5, "name": "Группа", "priority": 2},
        }
    )
    assert message_label.id == 7
    assert message_label.name == "Жалоба"
    assert message_label.priority == 3
    assert message_label.group == group


def test_label_create_and_update_dumps() -> None:
    session_create = SessionLabelCreate(name="VIP", priority=10)
    assert session_create.model_dump(mode="json", by_alias=True, exclude_none=True) == {
        "name": "VIP",
        "priority": 10,
    }

    group = MessageLabelGroup(id=5, name="Группа", priority=2)
    message_create = MessageLabelCreate(name="Жалоба", priority=3, group=group)
    assert message_create.model_dump(mode="json", by_alias=True, exclude_none=True) == {
        "name": "Жалоба",
        "priority": 3,
        "group": {"id": 5, "name": "Группа", "priority": 2},
    }

    message_update = MessageLabelUpdate(name="Жалоба", group_id=5, priority=4)
    assert message_update.model_dump(mode="json", by_alias=True, exclude_none=True) == {
        "name": "Жалоба",
        "groupId": 5,
        "priority": 4,
    }


def test_experiment_models_parse_and_dump() -> None:
    branch = ScenarioExperimentBranch.model_validate({"key": "A", "description": "ветка A"})
    assert branch.key == "A"
    assert branch.description == "ветка A"

    create = ScenarioExperimentCreate(
        key="exp-1",
        description="описание",
        branches=[branch],
    )
    assert create.model_dump(mode="json", by_alias=True, exclude_none=True) == {
        "key": "exp-1",
        "description": "описание",
        "branches": [{"key": "A", "description": "ветка A"}],
    }

    experiment = ScenarioExperiment.model_validate(
        {
            "key": "exp-1",
            "description": "описание",
            "branches": [{"key": "A", "description": "ветка A"}],
            "status": "RUNNING",
        }
    )
    assert experiment.key == "exp-1"
    assert experiment.status == "RUNNING"
    assert experiment.branches == [branch]

    default_branches = ScenarioExperiment.model_validate({"key": "exp-2"})
    assert default_branches.branches == []
    assert default_branches.description is None
    assert default_branches.status is None

    joined = ExperimentJoinedSessions.model_validate({"key": "exp-1", "count": 7})
    assert joined == ExperimentJoinedSessions(key="exp-1", count=7)


def test_models_package_reexports_reporter_data_models() -> None:
    import jaicp_api_client.models as models

    expected = (
        "ComparisonOption",
        "FilterOption",
        "FilterSettings",
        "FilterInfo",
        "IntervalFilterOptions",
        "ClientInfo",
        "SessionLabel",
        "MessageLabelGroup",
        "MessageLabel",
        "SessionInfo",
        "ExtendedMessage",
        "ClientExtendedInfo",
        "SessionsPage",
        "MessagesPage",
        "ClientsPage",
        "TimestampToValue",
        "StatsSeries",
        "ProjectUniqueClients",
        "AutomationReport",
        "SessionLabelCreate",
        "MessageLabelCreate",
        "MessageLabelUpdate",
        "ScenarioExperimentBranch",
        "ScenarioExperimentCreate",
        "ScenarioExperiment",
        "ExperimentJoinedSessions",
    )
    for name in expected:
        assert hasattr(models, name), name
        assert name in models.__all__, name


@pytest.mark.parametrize(
    "factory",
    [
        lambda: FilterOption(value="v", label="l", frequency=True),
        lambda: IntervalFilterOptions(min_value=True, max_value=1.0),
        lambda: SessionLabel(id=True, name="x", priority=1),
        lambda: MessageLabelGroup(id=1, name="g", priority=True),
        lambda: TimestampToValue(ts=True, value=1.0),
        lambda: TimestampToValue(ts=1, value=True),
        lambda: StatsSeries(stats=[], total_count=True),
        lambda: ProjectUniqueClients(project_short_name="demo", total_count=True),
        lambda: AutomationReport(
            total_sessions=True,
            without_transfer_sessions=0,
            transferred_sessions=0,
            share=1.0,
        ),
        lambda: SessionLabelCreate(name="x", priority=True),
        lambda: MessageLabelUpdate(name="x", group_id=True, priority=1),
        lambda: ExperimentJoinedSessions(key="k", count=True),
    ],
)
def test_reporter_models_reject_bool_in_numeric_fields(
    factory: Callable[[], object],
) -> None:
    with pytest.raises(ValidationError):
        factory()
