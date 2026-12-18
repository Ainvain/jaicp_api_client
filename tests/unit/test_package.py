"""Базовые проверки пакета: импорт и версия."""

from jaicp_api_client import __version__


def test_version_is_exposed() -> None:
    assert __version__
