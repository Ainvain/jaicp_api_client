"""Проверки MCP-инструментов проектов, каналов, переменных и секретов."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

pytest.importorskip("mcp")

from mcp.shared.memory import create_connected_server_and_client_session
from mcp_server.config import MCPSettings
from mcp_server.server import create_server

from jaicp_api_client import (
    ChannelCreate,
    ChannelUpdate,
    JaicpConfig,
    ProjectCreate,
    ProjectUpdate,
    Secret,
)


class FakeProjects:
    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []

    async def list(self, **kwargs: Any) -> Any:
        self.calls.append(("list", kwargs))
        return SimpleNamespace(projects=[{"id": 1, "name": "demo"}], paging={"total_count": 1})

    async def get(self, project_id: int) -> Any:
        self.calls.append(("get", project_id))
        return {"id": project_id, "name": "demo"}

    async def get_by_short_name(self, short_name: str) -> Any:
        self.calls.append(("get_by_short_name", short_name))
        return {"id": 1, "short_name": short_name}

    async def create(self, payload: ProjectCreate) -> Any:
        self.calls.append(("create", payload))
        return {"id": 1, "name": payload.name}

    async def update(self, project_id: int, payload: ProjectUpdate) -> Any:
        self.calls.append(("update", project_id, payload))
        return {"id": project_id, "name": payload.name}

    async def clone(self, project_id: int, name: str) -> Any:
        self.calls.append(("clone", project_id, name))
        return {"id": 2, "name": name}

    async def delete(self, project_id: int) -> Any:
        self.calls.append(("delete", project_id))
        return {"id": project_id}


class FakeChannels:
    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []

    async def list(self, project_id: int) -> Any:
        self.calls.append(("list", project_id))
        return [{"id": 5, "channel_name": "demo"}]

    async def get(self, channel_id: int) -> Any:
        self.calls.append(("get", channel_id))
        return {"id": channel_id}

    async def get_by_bot_id(self, bot_id: str) -> Any:
        self.calls.append(("get_by_bot_id", bot_id))
        return {"id": 5, "bot_id": bot_id}

    async def create(self, project_id: int, payload: ChannelCreate) -> Any:
        self.calls.append(("create", project_id, payload))
        return {"id": 5, "access_token": payload.access_token, "channel_name": payload.channel_name}

    async def update(self, channel_id: int, payload: ChannelUpdate) -> Any:
        self.calls.append(("update", channel_id, payload))
        return {"id": channel_id, "channel_name": payload.channel_name}

    async def delete(self, channel_id: int) -> Any:
        self.calls.append(("delete", channel_id))
        return {"id": channel_id}


class FakeEnvVars:
    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []

    async def list(self, project_short_name: str) -> Any:
        self.calls.append(("list", project_short_name))
        return [{"env_var_name": "DEBUG", "env_var_value": Secret("secret-value")}]

    async def create(self, project_short_name: str, name: str, value: Any, **kwargs: Any) -> None:
        self.calls.append(("create", project_short_name, name, value, kwargs))

    async def update(self, project_short_name: str, name: str, value: Any, **kwargs: Any) -> None:
        self.calls.append(("update", project_short_name, name, value, kwargs))

    async def delete(self, project_short_name: str, name: str, **kwargs: Any) -> None:
        self.calls.append(("delete", project_short_name, name, kwargs))

    async def apply(self, project_short_name: str) -> None:
        self.calls.append(("apply", project_short_name))


class FakeSecrets:
    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []

    async def list(self, project_short_name: str) -> Any:
        self.calls.append(("list", project_short_name))
        return [{"secret_name": "API_KEY"}]  # pragma: allowlist secret

    async def create(self, project_short_name: str, name: str, value: Any) -> None:
        self.calls.append(("create", project_short_name, name, value))

    async def update(self, project_short_name: str, name: str, value: Any) -> None:
        self.calls.append(("update", project_short_name, name, value))

    async def delete(self, project_short_name: str, name: str) -> None:
        self.calls.append(("delete", project_short_name, name))


class FakeWeb:
    def __init__(self) -> None:
        self.envvars = FakeEnvVars()
        self.secrets = FakeSecrets()

    async def aclose(self) -> None:
        pass


class FakePublic:
    def __init__(self) -> None:
        self.projects = FakeProjects()
        self.channels = FakeChannels()

    async def aclose(self) -> None:
        pass


class FakeFactory:
    def __init__(self) -> None:
        self.public_client = FakePublic()
        self.web_client = FakeWeb()

    def public(self) -> Any:
        return self.public_client

    def web(self) -> Any:
        return self.web_client

    async def nlp_token(self, project_short_name: str) -> str:
        raise AssertionError("not expected")

    def nlp_client(self, token: str) -> Any:
        raise AssertionError("not expected")

    def chat(self) -> Any:
        raise AssertionError("not expected")


def make_settings() -> MCPSettings:
    return MCPSettings(config=JaicpConfig(base_url="https://<host>"), public_token=None)


async def test_projects_tools_registered_and_call_services() -> None:
    factory = FakeFactory()
    server = create_server(make_settings(), factory=factory)
    async with create_connected_server_and_client_session(server) as session:
        tools = await session.list_tools()
        names = {tool.name for tool in tools.tools}
        assert {
            "projects_list",
            "projects_get",
            "projects_get_by_short_name",
            "projects_create",
            "projects_update",
            "projects_clone",
            "projects_delete",
        } <= names
        annotations = {tool.name: tool.annotations for tool in tools.tools}
        assert annotations["projects_delete"] is not None
        assert annotations["projects_delete"].destructiveHint is True

        result = await session.call_tool("projects_list", {"page": 1, "size": 5})
        assert not result.isError
        assert result.structuredContent["projects"][0]["name"] == "demo"
        assert factory.public_client.projects.calls[-1] == (
            "list",
            {"page": 1, "size": 5, "sort_by": None, "descending": False},
        )

        result = await session.call_tool(
            "projects_create",
            {"name": "new", "template_name": "empty", "project_settings": {"language": "ru"}},
        )
        assert not result.isError
        payload = factory.public_client.projects.calls[-1][1]
        assert isinstance(payload, ProjectCreate)
        assert payload.template is not None and payload.template.name == "empty"
        assert payload.project_settings is not None and payload.project_settings.language == "ru"

        result = await session.call_tool("projects_update", {"project_id": 7, "name": "new-name"})
        assert not result.isError
        assert factory.public_client.projects.calls[-1][1] == 7

        result = await session.call_tool("projects_list", {"sort_by": "bad-field"})
        assert result.isError
        assert "bad-field" not in "".join(getattr(block, "text", "") for block in result.content)


async def test_projects_tools_all_methods() -> None:
    factory = FakeFactory()
    server = create_server(make_settings(), factory=factory)
    async with create_connected_server_and_client_session(server) as session:
        assert not (await session.call_tool("projects_get", {"project_id": 1})).isError
        assert not (
            await session.call_tool("projects_get_by_short_name", {"short_name": "demo"})
        ).isError
        assert not (
            await session.call_tool("projects_clone", {"project_id": 1, "name": "copy"})
        ).isError
        assert not (await session.call_tool("projects_delete", {"project_id": 1})).isError
    calls = factory.public_client.projects.calls
    assert calls[-1] == ("delete", 1)


async def test_channels_tools() -> None:
    factory = FakeFactory()
    server = create_server(make_settings(), factory=factory)
    token = '{"a": 1}'
    async with create_connected_server_and_client_session(server) as session:
        result = await session.call_tool(
            "channels_create",
            {
                "project_id": 1,
                "channel_type": "CHAT_API",
                "channel_name": '{"channel": 1}',
                "access_token": token,
            },
        )
        assert not result.isError
        payload = factory.public_client.channels.calls[-1][2]
        assert isinstance(payload, ChannelCreate)
        assert payload.channel_name == '{"channel": 1}'
        assert payload.access_token is not None and payload.access_token.reveal() == token
        assert token not in str(result.structuredContent)

        result = await session.call_tool(
            "channels_update", {"channel_id": 5, "channel_name": "renamed"}
        )
        assert not result.isError
        update_payload = factory.public_client.channels.calls[-1][2]
        assert isinstance(update_payload, ChannelUpdate)
        assert update_payload.channel_name == "renamed"
        assert update_payload.access_token is None

        for name, arguments in (
            ("channels_list", {"project_id": 1}),
            ("channels_get", {"channel_id": 5}),
            ("channels_get_by_bot_id", {"bot_id": "bot-1"}),
            ("channels_delete", {"channel_id": 5}),
        ):
            result = await session.call_tool(name, arguments)
            assert not result.isError, name


async def test_envvars_and_secrets_tools() -> None:
    factory = FakeFactory()
    server = create_server(make_settings(), factory=factory)
    json_value = '{"feature": true}'
    async with create_connected_server_and_client_session(server) as session:
        tools = await session.list_tools()
        names = {tool.name for tool in tools.tools}
        assert {
            "envvars_list",
            "envvars_create",
            "envvars_update",
            "envvars_delete",
            "envvars_apply",
            "secrets_list",
            "secrets_create",
            "secrets_update",
            "secrets_delete",
        } <= names

        result = await session.call_tool("envvars_list", {"project_short_name": "demo"})
        assert not result.isError
        assert "secret-value" not in str(result.structuredContent)
        assert result.structuredContent["items"][0]["env_var_value"] == "<secret>"

        result = await session.call_tool(
            "envvars_create",
            {
                "project_short_name": "demo",
                "name": "FEATURE",
                "value": json_value,
                "is_exported": True,
            },
        )
        assert not result.isError
        call = factory.web_client.envvars.calls[-1]
        assert call[0] == "create" and isinstance(call[3], Secret)
        assert call[3].reveal() == json_value
        assert call[4]["is_exported"] is True

        result = await session.call_tool(
            "envvars_update",
            {"project_short_name": "demo", "name": "FEATURE", "value": "new", "auto_apply": True},
        )
        assert not result.isError
        assert factory.web_client.envvars.calls[-1][0] == "update"

        result = await session.call_tool(
            "envvars_delete", {"project_short_name": "demo", "name": "FEATURE"}
        )
        assert not result.isError
        result = await session.call_tool("envvars_apply", {"project_short_name": "demo"})
        assert not result.isError

        result = await session.call_tool(
            "secrets_create",
            {"project_short_name": "demo", "name": "KEY", "value": '{"type": "service_account"}'},
        )
        assert not result.isError
        assert isinstance(factory.web_client.secrets.calls[-1][3], Secret)
        result = await session.call_tool(
            "secrets_update", {"project_short_name": "demo", "name": "KEY", "value": "v2"}
        )
        assert not result.isError
        result = await session.call_tool("secrets_list", {"project_short_name": "demo"})
        assert not result.isError
        result = await session.call_tool(
            "secrets_delete", {"project_short_name": "demo", "name": "KEY"}
        )
        assert not result.isError

        result = await session.call_tool(
            "secrets_create",
            {"project_short_name": "demo", "name": "KEY", "value": {"token": "top-secret-value"}},
        )
        assert result.isError
        text = "".join(getattr(block, "text", "") for block in result.content)
        assert "top-secret-value" not in text


async def test_bool_rejected_in_numeric_parameters() -> None:
    factory = FakeFactory()
    server = create_server(make_settings(), factory=factory)
    async with create_connected_server_and_client_session(server) as session:
        before_projects = len(factory.public_client.projects.calls)
        for name, arguments in (
            ("projects_get", {"project_id": True}),
            ("projects_delete", {"project_id": True}),
            ("projects_list", {"page": True}),
            ("projects_list", {"size": True}),
        ):
            result = await session.call_tool(name, arguments)
            assert result.isError, name
        assert len(factory.public_client.projects.calls) == before_projects

        before_channels = len(factory.public_client.channels.calls)
        result = await session.call_tool("channels_delete", {"channel_id": True})
        assert result.isError
        assert len(factory.public_client.channels.calls) == before_channels


async def test_json_like_optional_strings_preserved() -> None:
    factory = FakeFactory()
    server = create_server(make_settings(), factory=factory)
    async with create_connected_server_and_client_session(server) as session:
        result = await session.call_tool(
            "projects_create", {"name": "demo", "template_name": '{"a": 1}'}
        )
        assert not result.isError
        payload = factory.public_client.projects.calls[-1][1]
        assert payload.template is not None and payload.template.name == '{"a": 1}'
        result = await session.call_tool(
            "projects_update",
            {"project_id": 1, "name": "demo", "description": '{"b": 2}'},
        )
        assert not result.isError
        update_payload = factory.public_client.projects.calls[-1][2]
        assert update_payload.description == '{"b": 2}'
