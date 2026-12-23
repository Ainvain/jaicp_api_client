"""Проверки метаданных и инфраструктуры публичного репозитория."""

from __future__ import annotations

import re
import subprocess
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HAS_REPO_CONFIG = (ROOT / ".pre-commit-config.yaml").is_file()
HAS_GIT = (ROOT / ".git").exists()


def test_ruff_versions_match() -> None:
    if not HAS_REPO_CONFIG:
        pytest.skip("конфигурация репозитория отсутствует в sdist")
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
    dev = pyproject["dependency-groups"]["dev"]
    ruff_spec = next(item for item in dev if item.startswith("ruff"))
    assert ruff_spec.startswith("ruff==")
    version = ruff_spec.split("==", 1)[1]
    pre_commit = (ROOT / ".pre-commit-config.yaml").read_text()
    assert f"rev: v{version}" in pre_commit


def test_uv_lock_is_tracked() -> None:
    if not HAS_GIT:
        pytest.skip("git-метаданные отсутствуют в sdist")
    result = subprocess.run(
        ["git", "ls-files", "--error-unmatch", "uv.lock"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0


def test_sdist_config_excludes_docs_but_keeps_tests() -> None:
    cfg = tomllib.loads((ROOT / "pyproject.toml").read_text())
    sdist = cfg["tool"]["hatch"]["build"]["targets"]["sdist"]
    include = sdist["include"]
    exclude = sdist["exclude"]
    assert "/tests" in include
    assert "/src" in include
    assert "/README.md" in include
    assert "/docs" in exclude
    assert "/AGENTS.md" in exclude
    assert "/CHANGELOG.md" in exclude


def test_community_files_and_ci_present() -> None:
    if not HAS_REPO_CONFIG:
        pytest.skip("общественные файлы и CI отсутствуют в sdist")
    for name in ("CONTRIBUTING.md", "SECURITY.md", "CODE_OF_CONDUCT.md"):
        assert (ROOT / name).is_file()
    workflow = ROOT / ".github/workflows/ci.yml"
    assert workflow.is_file()
    text = workflow.read_text(encoding="utf-8")
    for needle in (
        "ruff format --check",
        "ruff check",
        "mypy",
        'pytest -m "not e2e"',
        "uv sync --all-extras --frozen",
        "SKIP=no-commit-to-branch uv run pre-commit run --all-files",
        "uv build",
    ):
        assert needle in text
    lower = text.lower()
    assert "publish" not in lower
    assert "pypi" not in lower


def _workflow_job(text: str, name: str) -> str:
    marker = f"\n  {name}:\n"
    assert marker in text
    block = text.split(marker, 1)[1]
    lines: list[str] = []
    for line in block.splitlines():
        if line.startswith("  ") and not line.startswith("    ") and line.strip():
            break
        lines.append(line)
    return "\n".join(lines)


def test_publish_workflow_is_safe() -> None:
    if not HAS_REPO_CONFIG:
        pytest.skip("конфигурация репозитория отсутствует в sdist")
    workflow = ROOT / ".github/workflows/publish.yml"
    assert workflow.is_file()
    text = workflow.read_text(encoding="utf-8")

    assert 'tags:\n      - "v*"' in text
    assert re.search(r"^permissions:\n  contents: read$", text, re.MULTILINE)
    build = _workflow_job(text, "build")
    publish = _workflow_job(text, "publish")
    assert "id-token" not in build
    assert "persist-credentials: false" in build
    assert "environment:\n      name: pypi" in publish
    assert "id-token: write" in publish
    assert "actions/checkout" not in publish

    uses_lines = re.findall(r"^\s*(?:- )?uses:", text, re.MULTILINE)
    pinned = re.findall(r"^\s*(?:- )?uses:\s+\S+@[0-9a-f]{40}\s+#\s+v\S+$", text, re.MULTILINE)
    assert len(uses_lines) == len(pinned)
    actions = {line.split("uses:", 1)[1].strip().split("@", 1)[0] for line in pinned}
    assert actions == {
        "actions/checkout",
        "astral-sh/setup-uv",
        "actions/upload-artifact",
        "actions/download-artifact",
        "astral-sh/attest-action",
    }

    assert "secrets." not in text
    assert "PYPI_TOKEN" not in text
    assert "UV_PUBLISH_TOKEN" not in text

    for needle in (
        "uv sync --all-extras --frozen",
        "ruff format --check",
        "ruff check",
        "mypy",
        'pytest -m "not e2e"',
        "SKIP=no-commit-to-branch",
        "uv build",
        "Check tag matches package version",
        "GITHUB_REF_NAME",
        "Verify distributions",
        "zipfile",
        "tarfile",
        "CHANGELOG.md",
        "dist/*.whl",
        "dist/*.tar.gz",
    ):
        assert needle in build
    assert re.search(r"--trusted-publishing[= ]always", publish)
    assert "attest-action@" in publish
