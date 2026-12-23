"""CLI MCP-сервера. Не импортирует mcp до проверки extra."""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence

from jaicp_api_client import ConfigurationError
from mcp_server.config import MCPSettings

_INSTALL_HINT = 'pip install "jaicp-api-client[mcp]"'


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="jaicp-mcp",
        description="MCP-сервер для JAICP (по умолчанию транспорт stdio).",
        epilog=(
            "Настройки JAICP_* читаются из окружения. HTTP-транспорт без встроенной "
            "аутентификации; по умолчанию слушает 127.0.0.1."
        ),
    )
    parser.add_argument(
        "--transport",
        choices=("stdio", "streamable-http"),
        default="stdio",
        help="транспорт MCP (по умолчанию stdio)",
    )
    parser.add_argument("--host", default="127.0.0.1", help="адрес HTTP-транспорта")
    parser.add_argument("--port", type=int, default=8000, help="порт HTTP-транспорта")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Запустить MCP-сервер; вернуть код 2 при ошибке конфигурации или extra."""
    args = build_parser().parse_args(argv)
    try:
        from mcp_server.server import create_server
    except ImportError:
        print(
            f"Не установлен extra mcp. Установите: {_INSTALL_HINT}",
            file=sys.stderr,
        )
        return 2
    logging.basicConfig(stream=sys.stderr, level=logging.WARNING)
    try:
        settings = MCPSettings.from_env()
        server = create_server(settings, host=args.host, port=args.port)
    except ConfigurationError as exc:
        print(f"Ошибка конфигурации: {exc}", file=sys.stderr)
        return 2
    server.run(transport=args.transport)
    return 0
