"""Тесты Git-полей публичных моделей R1/R2."""

from __future__ import annotations

from jaicp_api_client.models.base import parse_into
from jaicp_api_client.models.channel import ChannelCreate, ChannelUpdate, RepositoryReference
from jaicp_api_client.models.project import (
    GitIntegration,
    GitRepositoryConnection,
    Project,
    ProjectCreate,
)
from jaicp_api_client.secrets import Secret


def test_project_create_dumps_git_repository_and_integration() -> None:
    payload = ProjectCreate(
        name="Demo",
        git_repository=GitRepositoryConnection(
            url="https://example.invalid/org/repo.git",
            login="git-user",
            password=Secret("git-secret-token"),
            auth_type="PERSONAL_USER",
            just_ai_key="just-ai-key",
        ),
        git_integration=GitIntegration(
            name="github",
            repository_name="repo",
            workspace_id=None,
            project_id=None,
            repository_url="https://example.invalid/org/repo.git",
            repository_is_private=True,
        ),
    ).model_dump(by_alias=True, exclude_unset=True)

    assert payload == {
        "name": "Demo",
        "gitRepository": {
            "url": "https://example.invalid/org/repo.git",
            "login": "git-user",
            "password": "git-secret-token",  # pragma: allowlist secret
            "authType": "PERSONAL_USER",
            "justAiKey": "just-ai-key",
        },
        "gitIntegration": {
            "name": "github",
            "repositoryName": "repo",
            "workspaceId": None,
            "projectId": None,
            "repositoryUrl": "https://example.invalid/org/repo.git",
            "repositoryIsPrivate": True,
        },
    }


def test_git_repository_secrets_are_masked_in_repr() -> None:
    connection = GitRepositoryConnection(
        url="https://example.invalid/org/repo.git",
        login="git-user",
        password="git-secret-token",  # pragma: allowlist secret
        just_ai_key=Secret("just-ai-key"),
    )

    assert isinstance(connection.password, Secret)
    assert "git-secret-token" not in repr(connection)
    assert "just-ai-key" not in repr(connection)


def test_project_parses_repository_and_warnings() -> None:
    project = parse_into(
        Project,
        {
            "id": 7,
            "name": "Demo",
            "shortName": "demo",
            "botChannelsType": "CHAT_BOT",
            "lastModificationTime": "2026-01-15T10:00:00Z",
            "tagLabels": [],
            "repository": {
                "url": "https://example.invalid/org/repo.git",
                "login": "git-user",
                "authType": "PERSONAL_USER",
                "justAiKey": None,
            },
            "defaultBranch": "master",
            "contentDirectory": ".",
            "botChannels": [],
            "product": "botadmin",
            "warnings": ["GITHUB_WRONG_ACCOUNT_TOKEN"],
        },
    )

    assert project.repository is not None
    assert project.repository.url == "https://example.invalid/org/repo.git"
    assert project.repository.auth_type == "PERSONAL_USER"
    assert project.warnings == ["GITHUB_WRONG_ACCOUNT_TOKEN"]


def test_channel_repository_reference_is_serialized() -> None:
    reference = RepositoryReference(type="BRANCH", value="main")
    created = ChannelCreate(channel_type="CHAT_API", repository_reference=reference).model_dump(
        by_alias=True, exclude_unset=True
    )
    updated = ChannelUpdate(repository_reference=reference).model_dump(
        by_alias=True, exclude_unset=True
    )

    assert created["repositoryReference"] == {"type": "BRANCH", "value": "main"}
    assert updated["repositoryReference"] == {"type": "BRANCH", "value": "main"}
