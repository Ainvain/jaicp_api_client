"""Клиент API платформы JAICP."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("jaicp-api-client")
except PackageNotFoundError:  # запуск из исходников без установки пакета
    __version__ = "0.0.0"

__all__ = ["__version__"]
