"""E2E-проверки R7: Reporter API, отчёты, метки и эксперименты.

Нужны переменные окружения `JAICP_BASE_URL`, `JAICP_TOKEN`, `JAICP_EMAIL`,
`JAICP_PASSWORD` (и при необходимости `JAICP_CA_BUNDLE`, `JAICP_WEB_BASE_URL`).
Используется отдельная тестовая учётная запись. Временные проекты с префиксом
`e2e-r7-`, созданные тестом задачи отчётов, метки и эксперименты удаляются в
`finally`; токены, сырые ответы и строки отчётов не печатаются.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import ssl
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from jaicp_api_client import (
    ApiError,
    BearerAuth,
    DateTimeRangeFilter,
    JaicpConfig,
    JaicpError,
    MessageLabelCreate,
    MessageLabelUpdate,
    ProjectCreate,
    PublicClient,
    RadioFilter,
    ReportGenerationError,
    ReportRequest,
    ReportSettings,
    ScenarioExperimentBranch,
    ScenarioExperimentCreate,
    SessionLabelCreate,
    WebClient,
    WebSessionAuth,
)
from jaicp_api_client.http.transport import HttpTransport

pytestmark = pytest.mark.e2e

_MAIN_SC = """theme: /

    state: Start
        q!: $regex</start>
        a: start-ok

    state: Hello
        q!: $regex<hello>
        a: hello-ok
"""


def _require(*names: str) -> None:
    missing = [name for name in names if not os.environ.get(name)]
    if missing:
        pytest.skip("Не заданы переменные окружения: " + ", ".join(missing))


def _external_client(config: JaicpConfig) -> httpx.AsyncClient:
    verify: ssl.SSLContext | bool = True
    if config.ca_bundle is not None:
        verify = ssl.create_default_context(cafile=str(config.ca_bundle))
    timeout = httpx.Timeout(
        config.read_timeout,
        connect=config.connect_timeout,
        write=config.write_timeout,
        pool=config.pool_timeout,
    )
    return httpx.AsyncClient(
        base_url=config.web_base_url or config.base_url,
        timeout=timeout,
        verify=verify,
        proxy=config.proxy,
        follow_redirects=False,
    )


@asynccontextmanager
async def _web_client(config: JaicpConfig) -> AsyncIterator[WebClient]:
    client = _external_client(config)
    auth = WebSessionAuth(os.environ["JAICP_EMAIL"], os.environ["JAICP_PASSWORD"])
    transport = HttpTransport.from_config(
        config,
        contour="web",
        auth=auth,
        default_headers={"Product": "botadmin"},
        client=client,
    )
    web = WebClient.from_transport(transport, auto_apply_envvars=False)
    try:
        yield web
    finally:
        try:
            if auth.is_authenticated:
                await auth.logout(client)
        finally:
            await client.aclose()


def _public_client(config: JaicpConfig) -> PublicClient:
    return PublicClient(config=config, auth=BearerAuth(os.environ["JAICP_TOKEN"]))


@asynccontextmanager
async def _project(public: PublicClient, prefix: str) -> AsyncIterator[tuple[str, int]]:
    suffix = uuid.uuid4().hex[:8]
    project = await public.projects.create(ProjectCreate(name=f"{prefix}-{suffix}"))
    try:
        yield project.short_name, project.id
    finally:
        with contextlib.suppress(JaicpError):
            await public.projects.delete(project.id)


async def _prepare_test_dialog(public: PublicClient, web: WebClient, short: str) -> None:
    await web.content.write_file(short, "/src/main.sc", _MAIN_SC, force=True)
    await web.content.push(short, "e2e r7 reporter data")
    widget = await web.test_widget.publish(short, skip_tests=True, force_deploy=True)
    async with web.test_widget.open_chat(widget) as chat:
        await chat.start()
        reply = await chat.receive(timeout=10.0)
        assert reply.text == "start-ok"
        answer = await chat.ask("hello", timeout=10.0)
        assert answer.text == "hello-ok"


async def _wait_for_session(
    public: PublicClient, short: str, period_filters: list[DateTimeRangeFilter]
) -> None:
    deadline = time.monotonic() + 90.0
    while time.monotonic() < deadline:
        page = await public.reporter.sessions(period_filters, project_short_name=short)
        if page.paging.total_count >= 1:
            assert all(session.project_short_name == short for session in page.sessions)
            return
        await asyncio.sleep(2.0)
    pytest.fail("Сессия тестового виджета не появилась в Reporter API за 90 секунд")


async def _cleanup_tasks(public: PublicClient, short: str, task_ids: list[str]) -> None:
    for task_id in task_ids:
        with contextlib.suppress(JaicpError):
            await public.reporter.delete_task(task_id)
    with contextlib.suppress(JaicpError):
        for task in await public.reporter.list_tasks():
            if task.project_short_name == short:
                with contextlib.suppress(JaicpError):
                    await public.reporter.delete_task(task.task_id)


async def test_reporter_filters_reports_and_errors_e2e() -> None:
    _require("JAICP_BASE_URL", "JAICP_TOKEN", "JAICP_EMAIL", "JAICP_PASSWORD")
    config = JaicpConfig.from_env()
    task_ids: list[str] = []
    async with (
        _public_client(config) as public,
        _web_client(config) as web,
        _project(public, "e2e-r7-reports") as (short, _project_id),
    ):
        await _prepare_test_dialog(public, web, short)
        now = datetime.now(UTC)
        period_from = now - timedelta(hours=1)
        period_to = now + timedelta(minutes=10)
        period_filters = [DateTimeRangeFilter(key="MESSAGE_TIME", from_=period_from, to=period_to)]
        await _wait_for_session(public, short, period_filters)
        try:
            filters = await public.reporter.list_filters("SESSIONS")
            keys = {item.key for item in filters}
            assert {"MESSAGE_TIME", "TRANSFER_TO_OPERATOR", "AUTOMATION_STATUS"} <= keys
            options = await public.reporter.filter_options(
                "CHANNEL_NAME", "SESSIONS", filters=period_filters
            )
            assert isinstance(options, list)
            interval = await public.reporter.interval_filter_options(
                "MESSAGE_COUNT", "SESSIONS", filters=period_filters
            )
            assert interval.min_value <= interval.max_value

            without = await public.reporter.sessions(
                [
                    *period_filters,
                    RadioFilter(key="TRANSFER_TO_OPERATOR", option="WITHOUT_TRANSFER"),
                ],
                project_short_name=short,
            )
            with_transfer = await public.reporter.sessions(
                [
                    *period_filters,
                    RadioFilter(key="TRANSFER_TO_OPERATOR", option="WITH_TRANSFER"),
                ],
                project_short_name=short,
            )
            assert without.paging.total_count >= 1
            assert with_transfer.paging.total_count == 0

            messages = await public.reporter.messages(period_filters, project_short_name=short)
            assert messages.paging.total_count >= 2
            clients = await public.reporter.clients(project_short_name=short)
            assert clients.paging.page_num >= 0
            assert clients.paging.total_count >= 0
            assert isinstance(clients.clients, list)

            stats = await public.reporter.session_stats(period_filters, project_short_name=short)
            assert stats.total_count >= 1
            switched = await public.reporter.switched_sessions(
                now.date(),
                (now + timedelta(days=1)).date(),
                "SWITCH",
                project_short_name=short,
            )
            assert switched.total_count >= 0

            automation = await public.reporter.automation_report(
                period_from, period_to, project_short_name=short
            )
            assert automation.total_sessions >= 1
            assert automation.without_transfer_sessions >= 1
            assert automation.transferred_sessions == 0
            assert automation.share == 1.0

            with pytest.raises(ApiError) as bad_filter:
                await public.reporter.sessions(
                    [RadioFilter(key="NOPE", option="YES")], project_short_name=short
                )
            assert bad_filter.value.status_code == 400

            csv_handle = await public.reporter.create_messages_report(
                ReportRequest(
                    filters=period_filters,
                    settings=ReportSettings(file_type="CSV", with_header=True, delimiter=";"),
                ),
                project_short_name=short,
            )
            csv_task = await public.reporter.wait_for_report(
                csv_handle.request_id, timeout=120.0, poll_interval=0.5
            )
            task_ids.append(csv_task.task_id)
            assert csv_task.status == "COMPLETED"
            assert csv_task.total_count >= 1
            detail = await public.reporter.get_task(csv_task.task_id)
            assert detail.file_url is not None
            csv_file = await web.report_files.download(csv_task)
            csv_table = csv_file.parse()
            assert len(csv_table.headers) == 12
            assert all(csv_table.headers)
            assert len(csv_table.rows) == csv_task.total_count
            assert any(any(cell for cell in row) for row in csv_table.rows)

            xlsx_handle = await public.reporter.create_sessions_report(
                ReportRequest(
                    filters=period_filters,
                    settings=ReportSettings(file_type="XLSX", with_header=True),
                ),
                project_short_name=short,
            )
            xlsx_task = await public.reporter.wait_for_report(
                xlsx_handle.request_id, timeout=120.0, poll_interval=0.5
            )
            task_ids.append(xlsx_task.task_id)
            assert xlsx_task.status == "COMPLETED"
            assert xlsx_task.total_count >= 1
            xlsx_file = await web.report_files.download(xlsx_task)
            xlsx_table = xlsx_file.parse()
            assert len(xlsx_table.headers) == 17
            assert all(xlsx_table.headers)
            assert len(xlsx_table.rows) == xlsx_task.total_count

            empty_handle = await public.reporter.create_sessions_report(
                ReportRequest(
                    filters=[
                        *period_filters,
                        RadioFilter(key="TRANSFER_TO_OPERATOR", option="WITH_TRANSFER"),
                    ],
                    settings=ReportSettings(file_type="XLSX", with_header=True),
                ),
                project_short_name=short,
            )
            empty_task = await public.reporter.wait_for_report(
                empty_handle.request_id, timeout=120.0, poll_interval=0.5
            )
            task_ids.append(empty_task.task_id)
            assert empty_task.status == "COMPLETED"
            assert empty_task.total_count == 0
            empty_file = await web.report_files.download(empty_task)
            empty_table = empty_file.parse()
            assert len(empty_table.headers) == 17
            assert len(empty_table.rows) == 0

            listed = await public.reporter.list_tasks()
            listed_ids = {task.task_id for task in listed}
            assert set(task_ids) <= listed_ids
            await public.reporter.delete_task(detail.task_id)
            deleted = await public.reporter.get_task(detail.task_id)
            assert deleted.status == "DELETED"

            failed_handle = await public.reporter.create_messages_report(
                ReportRequest(
                    filters=period_filters,
                    settings=ReportSettings(file_type="CSV", date_time_format="BROKEN"),
                ),
                project_short_name=short,
            )
            with pytest.raises(ReportGenerationError) as failed:
                await public.reporter.wait_for_report(
                    failed_handle.request_id, timeout=120.0, poll_interval=0.5
                )
            assert failed.value.status == "FAILED"
            if failed.value.task_id:
                task_ids.append(failed.value.task_id)
        finally:
            await _cleanup_tasks(public, short, task_ids)


async def test_reporter_labels_and_experiments_e2e() -> None:
    _require("JAICP_BASE_URL", "JAICP_TOKEN", "JAICP_EMAIL", "JAICP_PASSWORD")
    config = JaicpConfig.from_env()
    suffix = uuid.uuid4().hex[:8]
    label_ids: list[int] = []
    message_label_ids: list[int] = []
    experiment_created = False
    experiment_key = f"e2e-r7-exp-{suffix}"
    async with (
        _public_client(config) as public,
        _project(public, "e2e-r7-experiments") as (short, _project_id),
    ):
        try:
            session_name = f"e2e-r7-session-{suffix}"
            session_label = await public.reporter.create_session_label(
                SessionLabelCreate(name=session_name, priority=999)
            )
            label_ids.append(session_label.id)
            session_labels = await public.reporter.list_session_labels()
            assert any(label.id == session_label.id for label in session_labels)
            await public.reporter.update_session_label(
                session_label.id,
                SessionLabelCreate(name=f"{session_name}-u", priority=998),
            )
            await public.reporter.delete_session_label(session_label.id)
            label_ids.remove(session_label.id)

            message_labels = await public.reporter.list_message_labels()
            if message_labels:
                group = message_labels[0].group
                message_name = f"e2e-r7-msg-{suffix}"
                message_label = await public.reporter.create_message_label(
                    MessageLabelCreate(name=message_name, priority=999, group=group)
                )
                message_label_ids.append(message_label.id)
                fetched = await public.reporter.get_message_label(message_label.id)
                assert fetched.id == message_label.id
                await public.reporter.update_message_label(
                    message_label.id,
                    MessageLabelUpdate(
                        name=f"{message_name}-u",
                        group_id=group.id,
                        priority=998,
                    ),
                )
                await public.reporter.delete_message_label(message_label.id)
                message_label_ids.remove(message_label.id)
            else:
                assert message_labels == []

            await public.reporter.create_experiment(
                short,
                ScenarioExperimentCreate(
                    key=experiment_key,
                    description="e2e",
                    branches=[
                        ScenarioExperimentBranch(key="A"),
                        ScenarioExperimentBranch(key="B"),
                    ],
                ),
            )
            experiment_created = True
            experiments = await public.reporter.list_experiments(short)
            assert any(item.key == experiment_key for item in experiments)
            assert await public.reporter.count_experiment_sessions(short) == []
            await public.reporter.stop_experiment(short, experiment_key)
            await public.reporter.delete_experiment(short, experiment_key)
            experiment_created = False
            experiments_after = await public.reporter.list_experiments(short)
            assert all(item.key != experiment_key for item in experiments_after)
        finally:
            for label_id in label_ids:
                with contextlib.suppress(JaicpError):
                    await public.reporter.delete_session_label(label_id)
            for label_id in message_label_ids:
                with contextlib.suppress(JaicpError):
                    await public.reporter.delete_message_label(label_id)
            if experiment_created:
                with contextlib.suppress(JaicpError):
                    await public.reporter.delete_experiment(short, experiment_key)


async def test_no_e2e_r7_projects_left_e2e() -> None:
    _require("JAICP_BASE_URL", "JAICP_TOKEN", "JAICP_EMAIL", "JAICP_PASSWORD")
    config = JaicpConfig.from_env()
    leftovers: list[str] = []
    async with _public_client(config) as public:
        found = 0
        page = 0
        while True:
            result = await public.projects.list(page=page, size=100)
            for project in result.projects:
                found += 1
                if project.name.startswith("e2e-r7-"):
                    leftovers.append(project.name)
            if not result.projects or found >= result.paging.total_count:
                break
            page += 1

    assert leftovers == []
