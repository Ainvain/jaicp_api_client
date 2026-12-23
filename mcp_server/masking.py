"""Маскирование известных секретов в тексте (без зависимости от mcp)."""

from __future__ import annotations

from collections.abc import Iterable


def mask_sensitive_text(text: str, secrets: Iterable[str]) -> str:
    """Заменить известные секретные значения на маску."""
    values = sorted({value for value in secrets if value}, key=len, reverse=True)
    result = text
    for value in values:
        result = result.replace(value, "***")
    return result
