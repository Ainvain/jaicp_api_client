"""E2E-проверки Project API и Channel API на реальном инстансе JAICP.

Нужны переменные окружения `JAICP_BASE_URL` и `JAICP_TOKEN` (и `JAICP_CA_BUNDLE`
для on-prem с корпоративным CA). Тесты создают проекты с префиксом `e2e-` и
удаляют их за собой.
"""

from __future__ import annotations

import contextlib
import os
import uuid

import pytest

from jaicp_api_client import (
    BearerAuth,
    ChannelCreate,
    ChannelUpdate,
    JaicpConfig,
    JaicpError,
    ProjectCreate,
    ProjectSettings,
    ProjectUpdate,
    PublicClient,
    RepositoryReference,
)

pytestmark = pytest.mark.e2e


def _require(*names: str) -> None:
    missing = [name for name in names if not os.environ.get(name)]
    if missing:
        pytest.skip("Не заданы переменные окружения: " + ", ".join(missing))


def _client(config: JaicpConfig) -> PublicClient:
    return PublicClient(config=config, auth=BearerAuth(os.environ["JAICP_TOKEN"]))


async def _all_project_ids(client: PublicClient) -> set[int]:
    found: set[int] = set()
    for page in range(50):
        result = await client.projects.list(page=page, size=100)
        found.update(project.id for project in result.projects)
        if len(found) >= result.paging.total_count or not result.projects:
            break
    return found


async def test_project_crud_e2e() -> None:
    _require("JAICP_BASE_URL", "JAICP_TOKEN")
    config = JaicpConfig.from_env()
    suffix = uuid.uuid4().hex[:8]
    name = f"e2e-{suffix}"
    created: list[int] = []

    async with _client(config) as client:
        try:
            project = await client.projects.create(
                ProjectCreate(name=name, project_settings=ProjectSettings(language="ru"))
            )
            created.append(project.id)
            assert project.name == name
            assert project.short_name
            assert project.project_settings_data is not None
            assert project.project_settings_data.language == "ru"

            by_id = await client.projects.get(project.id)
            assert by_id.id == project.id
            by_short = await client.projects.get_by_short_name(by_id.short_name)
            assert by_short.id == project.id

            updated = await client.projects.update(
                project.id, ProjectUpdate(name=name, description="e2e description")
            )
            assert updated.description == "e2e description"

            cloned = await client.projects.clone(project.id, f"{name}-copy")
            created.append(cloned.id)
            assert cloned.id != project.id
            assert cloned.short_name != project.short_name

            assert project.id in await _all_project_ids(client)

            for project_id in reversed(created):
                deleted = await client.projects.delete(project_id)
                assert deleted.id == project_id
            created.clear()
        finally:
            for project_id in created:
                with contextlib.suppress(JaicpError):
                    await client.projects.delete(project_id)


async def test_channel_crud_e2e() -> None:
    _require("JAICP_BASE_URL", "JAICP_TOKEN")
    config = JaicpConfig.from_env()
    suffix = uuid.uuid4().hex[:8]
    project_id: int | None = None

    async with _client(config) as client:
        try:
            project = await client.projects.create(ProjectCreate(name=f"e2e-ch-{suffix}"))
            project_id = project.id

            created = await client.channels.create(
                project.id, ChannelCreate(channel_type="CHAT_API", channel_name="e2e channel")
            )
            assert created.channel_type == "CHAT_API"
            assert created.access_token is not None

            by_id = await client.channels.get(created.id)
            assert by_id.id == created.id
            by_bot = await client.channels.get_by_bot_id(created.bot_id)
            assert by_bot.id == created.id

            updated = await client.channels.update(
                created.id,
                ChannelUpdate(
                    channel_name="e2e channel 2",
                    repository_reference=RepositoryReference(type="BRANCH", value="main"),
                    is_auto_deploy=True,
                ),
            )
            assert updated.channel_name == "e2e channel 2"
            assert updated.repository_reference is not None
            assert updated.repository_reference.value == "main"
            assert updated.is_auto_deploy is True
            # Недокументированные поля должны сохраниться после PUT.
            assert updated.mass_messaging_restricted == by_id.mass_messaging_restricted
            assert updated.created_by == by_id.created_by
            assert updated.is_auto_created == by_id.is_auto_created

            deleted = await client.channels.delete(created.id)
            assert deleted.id == created.id
            assert deleted.is_removed is True

            remaining_ids = {channel.id for channel in await client.channels.list(project.id)}
            assert created.id not in remaining_ids
        finally:
            if project_id is not None:
                with contextlib.suppress(JaicpError):
                    await client.projects.delete(project_id)
