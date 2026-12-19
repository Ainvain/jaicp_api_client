"""Тесты ReporterService: метки и эксперименты."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import ConfigurationError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.reporter import (
    ExperimentJoinedSessions,
    MessageLabel,
    MessageLabelCreate,
    MessageLabelGroup,
    MessageLabelUpdate,
    ScenarioExperiment,
    ScenarioExperimentBranch,
    ScenarioExperimentCreate,
    SessionLabel,
    SessionLabelCreate,
)
from jaicp_api_client.services.reporter import ReporterService

BASE = "https://jaicp.example"
SESSION_LABELS_PATH = "/api/v1/reporter/logs/labels/sessions"
MESSAGE_LABELS_PATH = "/api/v1/reporter/message/labels"
EXPERIMENTS_PATH = "/api/v1/reporter/scenario-exeperiments"
EXPERIMENTS_STOP_PATH = f"{EXPERIMENTS_PATH}/stop"
EXPERIMENTS_COUNT_PATH = f"{EXPERIMENTS_PATH}/count-sessions"

SESSION_LABEL = {"id": 5, "name": "ok", "priority": 1}
GROUP = {"id": 7, "name": "g", "priority": 1}
MESSAGE_LABEL = {"id": 6, "name": "msg", "priority": 2, "group": GROUP}
EXPERIMENT = {
    "key": "exp-1",
    "description": "d",
    "branches": [{"key": "A"}, {"key": "B"}],
    "status": "RUNNING",
}


class Api:
    def __init__(self, handler: Any) -> None:
        self.requests: list[httpx.Request] = []
        self._handler = handler

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        result = self._handler(request)
        if isinstance(result, httpx.Response):
            result.request = request
            return result
        return httpx.Response(200, json=result)


def _make(handler: Any) -> tuple[ReporterService, httpx.AsyncClient, Api]:
    api = Api(handler)
    config = JaicpConfig(base_url=BASE, max_retries=0)
    client = httpx.AsyncClient(transport=httpx.MockTransport(api), base_url=BASE)
    transport = HttpTransport(base_url=BASE, config=config, client=client)
    return ReporterService(transport), client, api


def _body(request: httpx.Request) -> Any:
    return json.loads(request.content)


async def test_session_labels_list_create_update_delete() -> None:
    def handler(request: httpx.Request) -> Any:
        if request.method == "GET":
            return [SESSION_LABEL]
        if request.method == "POST":
            return SESSION_LABEL
        return {}

    service, client, api = _make(handler)
    async with client:
        labels = await service.list_session_labels()
        created = await service.create_session_label(SessionLabelCreate(name="ok", priority=1))
        assert (
            await service.update_session_label(5, SessionLabelCreate(name="ok-u", priority=2))
            is None
        )
        assert await service.delete_session_label(5) is None
    assert isinstance(labels[0], SessionLabel)
    assert labels[0].id == 5
    assert isinstance(created, SessionLabel)
    assert completed_requests(api) == [
        ("GET", SESSION_LABELS_PATH, None),
        ("POST", SESSION_LABELS_PATH, {"name": "ok", "priority": 1}),
        ("PUT", f"{SESSION_LABELS_PATH}/5", {"name": "ok-u", "priority": 2}),
        ("DELETE", f"{SESSION_LABELS_PATH}/5", None),
    ]


def completed_requests(api: Api) -> list[tuple[str, str, Any]]:
    result: list[tuple[str, str, Any]] = []
    for request in api.requests:
        body = _body(request) if request.content else None
        result.append((request.method, request.url.path, body))
    return result


@pytest.mark.parametrize(
    ("method", "args"),
    [
        ("create_session_label", (SessionLabelCreate(name=" ", priority=1),)),
        ("update_session_label", (0, SessionLabelCreate(name="ok", priority=1))),
        ("update_session_label", (True, SessionLabelCreate(name="ok", priority=1))),
        ("update_session_label", (5, SessionLabelCreate(name=" ", priority=1))),
        ("delete_session_label", (-1,)),
        ("delete_session_label", (True,)),
    ],
)
async def test_session_label_validation_before_request(method: str, args: tuple[Any, ...]) -> None:
    service, client, api = _make(lambda _: {})
    async with client:
        with pytest.raises(ConfigurationError):
            await getattr(service, method)(*args)
    assert api.requests == []


async def test_message_labels_list_get_create_update_delete() -> None:
    def handler(request: httpx.Request) -> Any:
        if request.method == "GET" and request.url.path == MESSAGE_LABELS_PATH:
            return [MESSAGE_LABEL]
        if request.method == "GET":
            return MESSAGE_LABEL
        if request.method == "POST":
            return MESSAGE_LABEL
        return {}

    service, client, api = _make(handler)
    create = MessageLabelCreate(
        name="msg",
        priority=2,
        group=MessageLabelGroup(id=7, name="g", priority=1),
    )
    update = MessageLabelUpdate(name="msg-u", group_id=7, priority=3)
    async with client:
        labels = await service.list_message_labels()
        fetched = await service.get_message_label(6)
        created = await service.create_message_label(create)
        assert await service.update_message_label(6, update) is None
        assert await service.delete_message_label(6) is None
    assert isinstance(labels[0], MessageLabel)
    assert labels[0].group.id == 7
    assert isinstance(fetched, MessageLabel)
    assert isinstance(created, MessageLabel)
    assert completed_requests(api) == [
        ("GET", MESSAGE_LABELS_PATH, None),
        ("GET", f"{MESSAGE_LABELS_PATH}/6", None),
        (
            "POST",
            MESSAGE_LABELS_PATH,
            {"name": "msg", "priority": 2, "group": GROUP},
        ),
        (
            "PUT",
            f"{MESSAGE_LABELS_PATH}/6",
            {"name": "msg-u", "groupId": 7, "priority": 3},
        ),
        ("DELETE", f"{MESSAGE_LABELS_PATH}/6", None),
    ]


@pytest.mark.parametrize(
    ("method", "args"),
    [
        ("get_message_label", (0,)),
        ("get_message_label", (True,)),
        (
            "create_message_label",
            (
                MessageLabelCreate(
                    name=" ", priority=1, group=MessageLabelGroup(id=7, name="g", priority=1)
                ),
            ),
        ),
        ("update_message_label", (False, MessageLabelUpdate(name="ok", group_id=7, priority=1))),
        ("update_message_label", (5, MessageLabelUpdate(name=" ", group_id=7, priority=1))),
        ("delete_message_label", (-1,)),
    ],
)
async def test_message_label_validation_before_request(method: str, args: tuple[Any, ...]) -> None:
    service, client, api = _make(lambda _: {})
    async with client:
        with pytest.raises(ConfigurationError):
            await getattr(service, method)(*args)
    assert api.requests == []


async def test_experiments_list_create_stop_delete_count() -> None:
    def handler(request: httpx.Request) -> Any:
        if request.url.path == EXPERIMENTS_COUNT_PATH:
            return [{"key": "exp-1", "count": 3}]
        if request.method == "GET":
            return [EXPERIMENT]
        if request.method == "POST" and request.url.path == EXPERIMENTS_PATH:
            return EXPERIMENT
        return {}

    service, client, api = _make(handler)
    create = ScenarioExperimentCreate(
        key="exp-1",
        description="d",
        branches=[
            ScenarioExperimentBranch(key="A"),
            ScenarioExperimentBranch(key="B"),
        ],
    )
    async with client:
        listed = await service.list_experiments("demo")
        created = await service.create_experiment("demo", create)
        assert await service.stop_experiment("demo", "exp-1") is None
        assert await service.delete_experiment("demo", "exp-1") is None
        counted = await service.count_experiment_sessions("demo")
    assert isinstance(listed[0], ScenarioExperiment)
    assert isinstance(created, ScenarioExperiment)
    assert created.status == "RUNNING"
    assert isinstance(counted[0], ExperimentJoinedSessions)
    assert counted[0].count == 3
    requests = api.requests
    assert [(r.method, r.url.path) for r in requests] == [
        ("GET", EXPERIMENTS_PATH),
        ("POST", EXPERIMENTS_PATH),
        ("POST", EXPERIMENTS_STOP_PATH),
        ("DELETE", EXPERIMENTS_PATH),
        ("GET", EXPERIMENTS_COUNT_PATH),
    ]
    for request in requests:
        assert request.url.params["projectShortName"] == "demo"
    assert _body(requests[1]) == {
        "key": "exp-1",
        "description": "d",
        "branches": [{"key": "A"}, {"key": "B"}],
    }
    assert requests[2].url.params["experimentKey"] == "exp-1"
    assert requests[2].content == b""
    assert requests[3].url.params["experimentKey"] == "exp-1"


@pytest.mark.parametrize(
    ("method", "args"),
    [
        ("list_experiments", ("",)),
        ("list_experiments", (" demo",)),
        ("create_experiment", ("demo", ScenarioExperimentCreate(key=" ", branches=[]))),
        ("create_experiment", ("demo", ScenarioExperimentCreate(key="a/b", branches=[]))),
        ("create_experiment", ("demo", ScenarioExperimentCreate(key=".", branches=[]))),
        ("create_experiment", ("demo", ScenarioExperimentCreate(key="..", branches=[]))),
        (
            "create_experiment",
            (
                "demo",
                ScenarioExperimentCreate(key="exp-1", branches=[ScenarioExperimentBranch(key=" ")]),
            ),
        ),
        (
            "create_experiment",
            (
                "demo",
                ScenarioExperimentCreate(
                    key="exp-1", branches=[ScenarioExperimentBranch(key="..")]
                ),
            ),
        ),
        ("stop_experiment", ("demo", "")),
        ("stop_experiment", ("demo", "a/b")),
        ("stop_experiment", ("demo", "..")),
        ("delete_experiment", ("demo", " exp-1")),
        ("delete_experiment", ("demo", ".")),
        ("count_experiment_sessions", ("   ",)),
    ],
)
async def test_experiment_validation_before_request(method: str, args: tuple[Any, ...]) -> None:
    service, client, api = _make(lambda _: {})
    async with client:
        with pytest.raises(ConfigurationError):
            await getattr(service, method)(*args)
    assert api.requests == []
