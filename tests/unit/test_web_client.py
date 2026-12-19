"""Тесты фасада WebClient."""

from __future__ import annotations

import json
from collections.abc import Callable

import httpx
import pytest

from jaicp_api_client.config import JaicpConfig
from jaicp_api_client.errors import ConfigurationError
from jaicp_api_client.http.auth import BearerAuth, WebSessionAuth
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.web.backup import ProjectBackupService
from jaicp_api_client.web.client import WebClient
from jaicp_api_client.web.envvars import EnvVarsService
from jaicp_api_client.web.secrets import SecretsService

BASE = "https://jaicp.example"


def _web_auth() -> WebSessionAuth:
    return WebSessionAuth("user@example.invalid", "test-password")


def _transport(handler: Callable[[httpx.Request], httpx.Response]) -> HttpTransport:
    client = httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler))
    return HttpTransport(base_url=BASE, config=JaicpConfig(base_url=BASE), client=client)


async def test_init_creates_services_and_botadmin_header() -> None:
    from jaicp_api_client.web.reports import ReportFilesService

    client = WebClient(config=JaicpConfig(base_url=BASE), auth=_web_auth())

    assert isinstance(client.envvars, EnvVarsService)
    assert isinstance(client.secrets, SecretsService)
    assert isinstance(client.backup, ProjectBackupService)
    assert isinstance(client.report_files, ReportFilesService)
    transport = client._transport  # type: ignore[attr-defined]
    assert transport._default_headers["Product"] == "botadmin"  # type: ignore[attr-defined]
    await client.aclose()


async def test_report_files_bound_with_same_transport_and_account() -> None:
    from datetime import UTC, datetime

    import jaicp_api_client.web as web_pkg
    from jaicp_api_client.models.reporter import ReportSettings, ReportTask
    from jaicp_api_client.web import ReportFile, ReportFilesService

    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            content=b"a,b\r\n1,2\r\n",
            headers={
                "Content-Type": "text/csv",
                "Content-Disposition": "attachment; filename*=UTF-8''messages.csv",
            },
        )

    external = httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler))
    transport = HttpTransport(
        base_url=BASE,
        config=JaicpConfig(base_url=BASE),
        client=external,
        default_headers={"Product": "botadmin"},
    )
    client = WebClient.from_transport(transport, account_id=1001)
    task = ReportTask(
        task_id="task-1",
        account_id=1001,
        creation_time=datetime(2026, 12, 19, tzinfo=UTC),
        status="COMPLETED",
        report_type="SESSIONS",
        settings=ReportSettings(file_type="CSV"),
    )

    assert isinstance(client.report_files, ReportFilesService)
    assert client.report_files._transport is client._transport  # type: ignore[attr-defined]
    assert client.report_files._account is client._account  # type: ignore[attr-defined]
    assert {"ReportFile", "ReportFilesService"} <= set(web_pkg.__all__)

    file = await client.report_files.download(task)
    assert isinstance(file, ReportFile)
    assert file.filename == "messages.csv"
    assert file.content == b"a,b\r\n1,2\r\n"
    assert seen[0].url.path == "/api/reporter/accounts/1001/reports/tasks/task-1/download"
    assert seen[0].headers["Product"] == "botadmin"

    bad_task = task.model_copy(update={"account_id": 2002})
    before = len(seen)
    with pytest.raises(ConfigurationError):
        await client.report_files.download(bad_task)
    assert len(seen) == before


def test_init_rejects_non_web_auth() -> None:
    with pytest.raises(ConfigurationError):
        WebClient(config=JaicpConfig(base_url=BASE), auth=BearerAuth("token"))


def test_init_rejects_non_config() -> None:
    with pytest.raises(ConfigurationError):
        WebClient(config="bad", auth=_web_auth())  # type: ignore[arg-type]


async def test_default_auto_apply_is_false() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={})

    client = WebClient.from_transport(_transport(handler), account_id=1001)
    await client.envvars.create("demo", "VAR", "v")

    assert [request.method for request in seen] == ["POST"]


async def test_auto_apply_envvars_true_passed_to_service() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={})

    client = WebClient.from_transport(_transport(handler), account_id=1001, auto_apply_envvars=True)
    await client.envvars.create("demo", "VAR", "v")

    assert [request.method for request in seen] == ["POST", "PUT"]


async def test_explicit_account_id_used_in_paths() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=[])

    client = WebClient.from_transport(_transport(handler), account_id=777)
    await client.envvars.list("demo")

    assert await client.account_id() == 777
    assert [request.url.path for request in seen] == [
        "/api/editorbe/accounts/777/projects/demo/envvars"
    ]


async def test_account_id_autodetected_from_session() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path.endswith("/check-authorized"):
            return httpx.Response(200, json={"userData": {"accountId": 1001}})
        return httpx.Response(200, json=[])

    client = WebClient.from_transport(_transport(handler))
    await client.envvars.list("demo")

    assert [request.url.path for request in seen] == [
        "/api/accountsadmin/c/authorization/check-authorized",
        "/api/editorbe/accounts/1001/projects/demo/envvars",
    ]
    assert await client.account_id() == 1001


async def test_from_transport_does_not_close_external_transport() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[])

    transport = _transport(handler)
    client = WebClient.from_transport(transport, account_id=1001)
    await client.aclose()

    assert transport._client.is_closed is False  # type: ignore[attr-defined]


async def test_context_manager_closes_owned_transport() -> None:
    async with WebClient(config=JaicpConfig(base_url=BASE), auth=_web_auth()) as client:
        owned = client._transport  # type: ignore[attr-defined]
        assert isinstance(client, WebClient)

    assert owned._client.is_closed is True  # type: ignore[attr-defined]


async def test_secrets_and_backup_available_through_facade() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path.endswith("/content/export"):
            return httpx.Response(200, content=b"zip-bytes")
        return httpx.Response(200, json={})

    client = WebClient.from_transport(_transport(handler), account_id=1001)
    await client.secrets.create("demo", "S1", "secret-value")
    data = await client.backup.export_project("demo")

    assert data == b"zip-bytes"
    assert json.loads(seen[0].content) == {
        "secretValue": "secret-value"  # pragma: allowlist secret
    }  # pragma: allowlist secret


async def test_nlp_token_bound_with_same_transport_and_account() -> None:
    from jaicp_api_client.web import NlpTokenService

    async with WebClient(config=JaicpConfig(base_url=BASE), auth=_web_auth()) as client:
        assert isinstance(client.nlp_token, NlpTokenService)
        assert client.nlp_token._transport is client._transport  # type: ignore[attr-defined]
        assert client.nlp_token._account is client._account  # type: ignore[attr-defined]

    seen: list[httpx.Request] = []
    token = "12345678-1234-1234-1234-123456789abc"

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200, content=token.encode(), headers={"content-type": "application/json"}
        )

    external = HttpTransport(
        base_url=BASE,
        config=JaicpConfig(base_url=BASE),
        client=httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler)),
        default_headers={"Product": "botadmin"},
    )
    client2 = WebClient.from_transport(external, account_id=77)
    got = await client2.nlp_token.get("demo")
    assert got.reveal() == token
    assert seen[0].url.path == "/cailapub/api/caila/accounts/77/projects/demo/getAccessKey"
    assert seen[0].headers["Product"] == "botadmin"
    assert client2.nlp_token._transport is client2._transport  # type: ignore[attr-defined]
    assert client2.nlp_token._account is client2._account  # type: ignore[attr-defined]


async def test_content_service_bound_with_same_transport_and_account() -> None:
    from jaicp_api_client.web import ContentTree, ProjectContentService

    async with WebClient(config=JaicpConfig(base_url=BASE), auth=_web_auth()) as client:
        assert isinstance(client.content, ProjectContentService)
        assert client.content._transport is client._transport  # type: ignore[attr-defined]
        assert client.content._account is client._account  # type: ignore[attr-defined]

    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json={
                "mainFile": "/src/main.sc",
                "files": [{"name": "/src/main.sc", "lastModified": 0, "hasLocalChanges": False}],
                "dependencies": [],
                "systemDependencies": [],
            },
        )

    client2 = WebClient.from_transport(_transport(handler), account_id=77)
    tree = await client2.content.tree("demo project")

    assert isinstance(tree, ContentTree)
    assert tree.main_file == "/src/main.sc"
    assert seen[0].url.path == "/api/editorbe/accounts/77/projects/demo project/content/tree"
    assert client2.content._transport is client2._transport  # type: ignore[attr-defined]
    assert client2.content._account is client2._account  # type: ignore[attr-defined]


async def test_logs_service_bound_with_same_transport() -> None:
    from jaicp_api_client.web.logs import ServerLogsService

    async with WebClient(config=JaicpConfig(base_url=BASE), auth=_web_auth()) as client:
        assert isinstance(client.logs, ServerLogsService)
        assert client.logs._transport is client._transport  # type: ignore[attr-defined]

    transport = _transport(lambda request: httpx.Response(200, json={}))
    client2 = WebClient.from_transport(transport, account_id=77)
    assert isinstance(client2.logs, ServerLogsService)
    assert client2.logs._transport is transport  # type: ignore[attr-defined]


def test_web_exports_server_logs_api_without_batch() -> None:
    import jaicp_api_client.web as web
    from jaicp_api_client.web import models
    from jaicp_api_client.web.logs import ServerLogIterator, ServerLogsService

    expected = {
        "ServerLogEntry": models.ServerLogEntry,
        "ServerLogIterator": ServerLogIterator,
        "ServerLogStream": models.ServerLogStream,
        "ServerLogsService": ServerLogsService,
    }
    for name, obj in expected.items():
        assert name in web.__all__, name
        assert getattr(web, name) is obj
    assert "ServerLogBatch" not in web.__all__


async def test_test_widget_bound_in_init_with_same_transport_and_account() -> None:
    from jaicp_api_client.web import TestWidgetService

    async with WebClient(config=JaicpConfig(base_url=BASE), auth=_web_auth()) as client:
        assert isinstance(client.test_widget, TestWidgetService)
        assert client.test_widget._transport is client._transport  # type: ignore[attr-defined]
        assert client.test_widget._account is client._account  # type: ignore[attr-defined]


async def test_test_widget_bound_in_from_transport_with_same_transport_and_account() -> None:
    from jaicp_api_client.web import TestWidget, TestWidgetService

    script_url = "https://widget.example/chatwidget/acct:tok/justwidget.js"
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=f'<script src="{script_url}" async></script>')

    transport = _transport(handler)
    client = WebClient.from_transport(transport, account_id=1001)

    assert isinstance(client.test_widget, TestWidgetService)
    assert client.test_widget._transport is client._transport  # type: ignore[attr-defined]
    assert client.test_widget._account is client._account  # type: ignore[attr-defined]

    widget = await client.test_widget.publish("demo-project")

    assert isinstance(widget, TestWidget)
    assert widget.script_url == script_url
    assert [request.url.path for request in seen] == [
        "/restapi/botconfig/testwidget/demo-project/publish"
    ]


def test_web_exports_test_widget_api() -> None:
    import jaicp_api_client.web as web
    from jaicp_api_client.web import models
    from jaicp_api_client.web.test_widget import TestWidgetChat, TestWidgetService

    expected = {
        "TestWidget": models.TestWidget,
        "TestWidgetChat": TestWidgetChat,
        "TestWidgetMessage": models.TestWidgetMessage,
        "TestWidgetService": TestWidgetService,
    }
    for name, obj in expected.items():
        assert name in web.__all__, name
        assert getattr(web, name) is obj
    assert "TestWidgetTimeoutError" not in web.__all__


async def test_accounts_service_bound_in_init_and_from_transport() -> None:
    from jaicp_api_client.web.accounts import AccountService

    async with WebClient(config=JaicpConfig(base_url=BASE), auth=_web_auth()) as client:
        assert isinstance(client.accounts, AccountService)
        assert client.accounts._transport is client._transport  # type: ignore[attr-defined]
        assert client.accounts._resolver is client._account  # type: ignore[attr-defined]

    transport = _transport(lambda request: httpx.Response(200, json={}))
    client2 = WebClient.from_transport(transport)
    assert isinstance(client2.accounts, AccountService)
    assert client2.accounts._transport is transport  # type: ignore[attr-defined]
    assert client2.accounts._resolver is client2._account  # type: ignore[attr-defined]


async def test_accounts_list_via_facade_uses_botadmin_header_and_check_path() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json={
                "userData": {
                    "accountId": 1001,
                    "accounts": [{"accountId": 1001, "accountShortName": "demo"}],
                }
            },
        )

    external = httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler))
    transport = HttpTransport(
        base_url=BASE,
        config=JaicpConfig(base_url=BASE),
        client=external,
        default_headers={"Product": "botadmin"},
    )
    client = WebClient.from_transport(transport)
    accounts = await client.accounts.list()

    assert [(account.account_id, account.is_current) for account in accounts] == [(1001, True)]
    assert seen[0].url.path == "/api/accountsadmin/c/authorization/check-authorized"
    assert seen[0].headers["Product"] == "botadmin"


async def test_accounts_switch_rejected_for_explicit_account_id_on_client() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={})

    client = WebClient.from_transport(_transport(handler), account_id=777)

    with pytest.raises(ConfigurationError):
        await client.accounts.switch(1001)
    assert seen == []
