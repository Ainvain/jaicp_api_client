"""Проверки метаданных и инфраструктуры публичного репозитория."""

from __future__ import annotations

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
