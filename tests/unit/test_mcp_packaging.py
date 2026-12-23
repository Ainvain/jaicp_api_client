"""Проверки метаданных упаковки MCP-сервера."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

pytest.importorskip("mcp")

ROOT = Path(__file__).resolve().parents[2]


def test_mcp_packaging_metadata() -> None:
    cfg = tomllib.loads((ROOT / "pyproject.toml").read_text())
    assert cfg["project"]["optional-dependencies"]["mcp"] == ["mcp>=1.30,<2"]
    assert cfg["project"]["scripts"]["jaicp-mcp"] == "mcp_server.cli:main"
    sdist = cfg["tool"]["hatch"]["build"]["targets"]["sdist"]["include"]
    assert "/mcp_server" in sdist
    wheel = cfg["tool"]["hatch"]["build"]["targets"]["wheel"]["packages"]
    assert "mcp_server" in wheel
    assert "mcp_server" in cfg["tool"]["mypy"]["files"]
    assert "mcp_server" in cfg["tool"]["ruff"]["src"]
