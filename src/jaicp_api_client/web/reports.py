"""Скачивание файлов отчётов через веб-сессию JAICP."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import unquote

from jaicp_api_client.errors import ConfigurationError
from jaicp_api_client.http.transport import HttpTransport
from jaicp_api_client.models.reporter import ReportTask
from jaicp_api_client.report_parsing import ReportTable, parse_report
from jaicp_api_client.validation import build_report_file_url, validate_report_file_url
from jaicp_api_client.web.account import AccountResolver


@dataclass(slots=True)
class ReportFile:
    """Скачанный файл отчёта.

    Содержит персональные данные, поэтому `repr`/`str` показывают только
    размер и тип файла без содержимого и имени.
    """

    content: bytes
    content_type: str | None = None
    filename: str | None = None
    file_type: str | None = None
    with_header: bool = True
    delimiter: str = ","

    def __repr__(self) -> str:
        return f"ReportFile(size={len(self.content)}, file_type={self.file_type!r})"

    def __str__(self) -> str:
        return self.__repr__()

    def parse(
        self,
        *,
        file_type: str | None = None,
        with_header: bool | None = None,
        delimiter: str | None = None,
    ) -> ReportTable:
        """Разобрать содержимое файла в таблицу.

        Явные аргументы перекрывают сохранённые свойства файла.

        Args:
            file_type: тип файла (`CSV`, `XLSX`) или `None` для сохранённого свойства.
            with_header: первая строка является заголовками или `None` для свойства.
            delimiter: разделитель CSV или `None` для сохранённого свойства.

        Returns:
            Разобранная таблица отчёта.

        Raises:
            ReportParseError: файл повреждён или имеет неизвестный тип.
        """
        return parse_report(
            self.content,
            file_type=self.file_type if file_type is None else file_type,
            delimiter=self.delimiter if delimiter is None else delimiter,
            with_header=self.with_header if with_header is None else with_header,
        )


def _split_disposition_parts(value: str) -> list[str]:
    """Разбить заголовок `Content-Disposition` по `;` вне кавычек."""
    parts: list[str] = []
    current: list[str] = []
    in_quotes = False
    escaped = False
    for char in value:
        if escaped:
            current.append(char)
            escaped = False
        elif char == "\\" and in_quotes:
            current.append(char)
            escaped = True
        elif char == '"':
            in_quotes = not in_quotes
            current.append(char)
        elif char == ";" and not in_quotes:
            parts.append("".join(current))
            current = []
        else:
            current.append(char)
    if in_quotes:
        return []
    parts.append("".join(current))
    return parts


def _unquote_param_value(raw: str) -> str | None:
    """Снять внешние кавычки у значения параметра заголовка."""
    value = raw.strip()
    if not value:
        return None
    if value.startswith('"'):
        if len(value) < 2 or not value.endswith('"'):
            return None
        return value[1:-1]
    if '"' in value:
        return None
    return value


def _extract_filename_params(header: str) -> tuple[str | None, str | None]:
    """Извлечь значения `filename` и `filename*` из заголовка."""
    parts = _split_disposition_parts(header)
    if not parts:
        return None, None
    plain: str | None = None
    extended: str | None = None
    for part in parts[1:]:
        if "=" not in part:
            continue
        name, raw = part.split("=", 1)
        key = name.strip().lower()
        if key not in ("filename", "filename*"):
            continue
        value = _unquote_param_value(raw)
        if key == "filename*":
            extended = value
        else:
            plain = value
    return extended, plain


def _decode_extended_filename(value: str) -> str | None:
    """Декодировать значение `filename*` формата `charset'lang'value`."""
    parts = value.split("'", 2)
    if len(parts) != 3:
        return None
    charset, _language, encoded = parts
    if charset.lower() not in ("utf-8", "utf8"):
        return None
    return unquote(encoded, encoding="utf-8", errors="replace")


def _safe_basename(value: str) -> str | None:
    """Оставить только безопасный basename после URL-декодирования."""
    basename = value.replace("\\", "/").rsplit("/", 1)[-1]
    if basename in ("", ".", ".."):
        return None
    if any(ord(char) < 32 or ord(char) == 127 for char in basename):
        return None
    return basename


def _parse_filename(header: str | None) -> str | None:
    """Разобрать имя файла из `Content-Disposition` без выхода из каталога."""
    if not header:
        return None
    extended, plain = _extract_filename_params(header)
    if extended is not None:
        decoded_extended = _decode_extended_filename(extended)
        if decoded_extended is not None:
            basename = _safe_basename(decoded_extended)
            if basename is not None:
                return basename
    if plain is not None:
        return _safe_basename(unquote(plain, encoding="utf-8", errors="replace"))
    return None


class ReportFilesService:
    """Скачивание файлов отчётов через веб-сессию."""

    def __init__(self, transport: HttpTransport, account: AccountResolver) -> None:
        """Создать сервис поверх транспорта веб-контура.

        Args:
            transport: транспорт контура `web`.
            account: резолвер `accountId` текущей сессии.
        """
        self._transport = transport
        self._account = account

    async def download(
        self,
        task: ReportTask | str,
        *,
        file_type: str | None = None,
        with_header: bool | None = None,
        delimiter: str | None = None,
    ) -> ReportFile:
        """Скачать готовый файл отчёта.

        Args:
            task: задача отчёта или проверенный относительный путь файла.
            file_type: тип файла (`CSV`, `XLSX`); перекрывает настройки задачи.
            with_header: первая строка является заголовками; перекрывает настройки.
            delimiter: разделитель CSV; перекрывает настройки.

        Returns:
            Скачанный файл отчёта.

        Raises:
            ConfigurationError: путь невалиден, относится к другому аккаунту или
                тип задачи не поддерживается.
            ApiError: платформа вернула не-2xx статус.
        """
        if isinstance(task, ReportTask):
            if task.file_url is not None:
                path = validate_report_file_url(task.file_url)
            else:
                path = build_report_file_url(task.account_id, task.task_id)
            settings = task.settings
            default_file_type = settings.file_type if settings is not None else None
            default_with_header = settings.with_header if settings is not None else True
            default_delimiter = settings.delimiter if settings is not None else ","
        elif isinstance(task, str):
            path = validate_report_file_url(task)
            default_file_type = None
            default_with_header = True
            default_delimiter = ","
        else:
            raise ConfigurationError("task: ожидается ReportTask или строка URL")

        account_id = int(path.split("/")[4])
        if account_id != await self._account.resolve():
            raise ConfigurationError("Файл отчёта относится к другому аккаунту")

        response = await self._transport.request("GET", path, headers={"Accept": "*/*"})
        return ReportFile(
            content=response.content,
            content_type=response.headers.get("content-type"),
            filename=_parse_filename(response.headers.get("content-disposition")),
            file_type=default_file_type if file_type is None else file_type,
            with_header=default_with_header if with_header is None else with_header,
            delimiter=default_delimiter if delimiter is None else delimiter,
        )
