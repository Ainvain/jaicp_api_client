"""Сервис словаря исправления опечаток NLP Direct API."""

from __future__ import annotations

from collections.abc import Sequence

from jaicp_api_client.errors import ResponseDecodeError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.nlp.models import SpellerEntry


def _parse_tsv(text: str, *, method: str) -> list[SpellerEntry]:
    """Разобрать TSV словаря.

    В ошибке `url` — относительный путь endpoint: полный URL содержит токен
    и не раскрывается парсером.
    """
    entries: list[SpellerEntry] = []
    for index, line in enumerate(text.splitlines(), start=1):
        word, sep, frequency_raw = line.partition("\t")
        if not sep or not word.strip():
            raise ResponseDecodeError(
                f"Ответ /speller не соответствует формату TSV: строка {index}",
                method=method,
                url="/speller",
            )
        try:
            frequency = int(frequency_raw)
        except ValueError:
            raise ResponseDecodeError(
                f"Ответ /speller не соответствует формату TSV: строка {index}",
                method=method,
                url="/speller",
            ) from None
        entries.append(SpellerEntry(word=word, frequency=frequency))
    return entries


class SpellerService:
    """Чтение и загрузка словаря исправления опечаток."""

    def __init__(self, transport: HttpTransport) -> None:
        """Создать сервис поверх транспорта NLP Direct API.

        Args:
            transport: Транспорт с базовым URL, содержащим токен.
        """
        self._transport = transport

    async def get(self) -> list[SpellerEntry]:
        """Получить текущий словарь исправления опечаток.

        Returns:
            Записи словаря; пустой словарь — пустой список.
        """
        response = await self._transport.request(
            "GET", "/speller", headers={"Accept": "text/plain"}
        )
        return _parse_tsv(response.text, method="GET")

    async def upload(self, entries: Sequence[SpellerEntry] | str) -> list[SpellerEntry]:
        """Загрузить словарь исправления опечаток.

        Внимание: загрузка заменяет словарь проекта.

        Args:
            entries: Записи словаря (сериализуются в TSV `word\\tfrequency`)
                или готовая строка TSV как есть.

        Returns:
            Обновлённый словарь.
        """
        if isinstance(entries, str):
            payload = entries.encode("utf-8")
        else:
            lines = [f"{entry.word}\t{entry.frequency}" for entry in entries]
            payload = ("\n".join(lines) + ("\n" if lines else "")).encode("utf-8")
        response = await self._transport.request(
            "POST",
            "/speller",
            files={"file": ("speller.tsv", payload, "text/tab-separated-values")},
            headers={"Accept": "text/plain"},
        )
        return _parse_tsv(response.text, method="POST")
