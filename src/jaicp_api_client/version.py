"""Версия пакета.

Вынесена в отдельный модуль, чтобы её могли импортировать внутренние слои
без циклической зависимости от `jaicp_api_client.__init__`.
"""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("jaicp-api-client")
except PackageNotFoundError:  # запуск из исходников без установки пакета
    __version__ = "0.0.0"
