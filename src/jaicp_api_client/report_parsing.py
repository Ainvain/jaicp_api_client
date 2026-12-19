"""Разбор CSV- и XLSX-файлов отчётов Reporter API."""

from __future__ import annotations

import csv
import io
import re
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass

from jaicp_api_client.errors import ReportParseError

_SHEET_NAME_RE = re.compile(r"xl/worksheets/sheet(\d+)\.xml")
# XLSX ограничивает число столбцов: A..XFD, 16384 столбца.
_MAX_COLUMNS = 16384


@dataclass(frozen=True, slots=True)
class ReportTable:
    """Таблица отчёта.

    Содержит персональные данные, поэтому `repr`/`str` показывают только
    размеры таблицы.
    """

    headers: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]

    def __repr__(self) -> str:
        return f"ReportTable(columns={len(self.headers)}, rows={len(self.rows)})"

    def __str__(self) -> str:
        return self.__repr__()


def parse_report(
    content: bytes,
    *,
    file_type: str | None = None,
    delimiter: str = ",",
    with_header: bool = True,
) -> ReportTable:
    """Разобрать содержимое CSV- или XLSX-отчёта.

    Args:
        content: Байты файла отчёта.
        file_type: `CSV`, `XLSX` (регистр не важен) или `None` для
            автоопределения: ZIP-сигнатура `PK` — XLSX, иначе CSV.
        delimiter: Разделитель колонок CSV.
        with_header: Первая строка является заголовками.

    Returns:
        Разобранная таблица без раскрытия содержимого в `repr`/`str`.

    Raises:
        ReportParseError: Неизвестный тип, ошибка декодирования или
            повреждённый файл.
    """
    resolved = _resolve_file_type(content, file_type)
    if resolved == "CSV":
        return _parse_csv(content, delimiter=delimiter, with_header=with_header)
    return _parse_xlsx(content, with_header=with_header)


def _resolve_file_type(content: bytes, file_type: str | None) -> str:
    if file_type is None:
        return "XLSX" if content.startswith(b"PK") else "CSV"
    if not isinstance(file_type, str):
        raise ReportParseError("Неизвестный тип файла отчёта")
    normalized = file_type.upper()
    if normalized in ("CSV", "XLSX"):
        return normalized
    raise ReportParseError("Неизвестный тип файла отчёта")


def _parse_csv(content: bytes, *, delimiter: str, with_header: bool) -> ReportTable:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ReportParseError("Не удалось декодировать CSV-отчёт в UTF-8") from None

    try:
        reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)
        parsed = [tuple(row) for row in reader if row]
    except (csv.Error, TypeError):
        raise ReportParseError("Не удалось разобрать CSV-отчёт") from None

    if not parsed:
        return ReportTable((), ())
    if with_header:
        return ReportTable(parsed[0], tuple(parsed[1:]))
    return ReportTable((), tuple(parsed))


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _find_child(element: ET.Element, name: str) -> ET.Element | None:
    for child in element:
        if _local(child.tag) == name:
            return child
    return None


def _parse_xlsx(content: bytes, *, with_header: bool) -> ReportTable:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            names = set(archive.namelist())
            sheet_path = _select_sheet_path(archive, names)
            shared_strings = _load_shared_strings(archive, names)
            sheet_root = ET.fromstring(archive.read(sheet_path))
    except ReportParseError:
        raise
    except (
        zipfile.BadZipFile,
        KeyError,
        OSError,
        EOFError,
        RuntimeError,
        NotImplementedError,
        LookupError,
        ET.ParseError,
    ):
        raise ReportParseError("Не удалось разобрать XLSX-отчёт") from None

    rows = _extract_rows(sheet_root, shared_strings)
    if not rows:
        return ReportTable((), ())
    if with_header:
        return ReportTable(rows[0], tuple(rows[1:]))
    return ReportTable((), tuple(rows))


def _select_sheet_path(archive: zipfile.ZipFile, names: set[str]) -> str:
    if "xl/workbook.xml" in names and "xl/_rels/workbook.xml.rels" in names:
        path = _first_sheet_from_workbook(archive, names)
        if path is not None:
            return path

    candidates: list[tuple[int, str]] = []
    for name in names:
        match = _SHEET_NAME_RE.fullmatch(name)
        if match is not None:
            candidates.append((int(match.group(1)), name))
    if not candidates:
        raise ReportParseError("В XLSX-отчёте не найден лист")
    candidates.sort()
    return candidates[0][1]


def _first_sheet_from_workbook(archive: zipfile.ZipFile, names: set[str]) -> str | None:
    workbook_root = ET.fromstring(archive.read("xl/workbook.xml"))
    sheets = _find_child(workbook_root, "sheets")
    if sheets is None:
        return None
    first_sheet = _find_child(sheets, "sheet")
    if first_sheet is None:
        return None
    rel_id = None
    for key, value in first_sheet.attrib.items():
        if _local(key) == "id":
            rel_id = value
            break
    if rel_id is None:
        return None

    rels_root = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    target = None
    for rel in rels_root:
        if _local(rel.tag) != "Relationship":
            continue
        if rel.get("Id") == rel_id:
            target = rel.get("Target")
            break
    if target is None:
        return None

    cleaned = target.lstrip("/")
    path = cleaned if cleaned.startswith("xl/") else f"xl/{cleaned}"
    if path in names:
        return path
    return None


def _load_shared_strings(archive: zipfile.ZipFile, names: set[str]) -> list[str]:
    if "xl/sharedStrings.xml" not in names:
        return []
    root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
    strings: list[str] = []
    for child in root:
        if _local(child.tag) != "si":
            continue
        strings.append("".join(t.text or "" for t in child.iter() if _local(t.tag) == "t"))
    return strings


def _extract_rows(sheet_root: ET.Element, shared_strings: list[str]) -> list[tuple[str, ...]]:
    rows: list[tuple[str, ...]] = []
    for element in sheet_root.iter():
        if _local(element.tag) != "row":
            continue
        row = _extract_row(element, shared_strings)
        if row:
            rows.append(row)
    return rows


def _extract_row(row_element: ET.Element, shared_strings: list[str]) -> tuple[str, ...]:
    cells_by_col: dict[int, str] = {}
    next_col = 0
    for cell in row_element:
        if _local(cell.tag) != "c":
            continue
        ref = cell.get("r")
        col = _column_index(ref) if ref is not None else next_col
        if col >= _MAX_COLUMNS:
            raise ReportParseError("Ссылка на столбец XLSX-отчёта вне допустимого диапазона")
        cells_by_col[col] = _cell_value(cell, shared_strings)
        next_col = col + 1
    if not cells_by_col:
        return ()
    width = max(cells_by_col) + 1
    return tuple(cells_by_col.get(index, "") for index in range(width))


def _column_index(ref: str) -> int:
    letters = ""
    for char in ref:
        if char.isalpha():
            letters += char
        else:
            break
    index = 0
    for char in letters.upper():
        index = index * 26 + (ord(char) - ord("A") + 1)
    return max(index - 1, 0)


def _cell_value(cell: ET.Element, shared_strings: list[str]) -> str:
    cell_type = cell.get("t")
    if cell_type == "inlineStr":
        inline = _find_child(cell, "is")
        if inline is None:
            return ""
        return "".join(t.text or "" for t in inline.iter() if _local(t.tag) == "t")
    if cell_type == "s":
        raw = _find_child(cell, "v")
        if raw is None or raw.text is None:
            return ""
        try:
            index = int(raw.text)
        except ValueError:
            raise ReportParseError("Некорректная ссылка на общую строку в XLSX-отчёте") from None
        if not 0 <= index < len(shared_strings):
            raise ReportParseError("Некорректная ссылка на общую строку в XLSX-отчёте")
        return shared_strings[index]
    if cell_type == "b":
        raw = _find_child(cell, "v")
        if raw is None or raw.text is None:
            return ""
        return "TRUE" if raw.text == "1" else "FALSE"
    value_element = _find_child(cell, "v")
    if value_element is None:
        return ""
    return value_element.text or ""
