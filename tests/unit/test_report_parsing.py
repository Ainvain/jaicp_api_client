"""Тесты разбора CSV- и XLSX-отчётов."""

from __future__ import annotations

import io
import zipfile
from dataclasses import FrozenInstanceError

import pytest

from jaicp_api_client.errors import ReportParseError
from jaicp_api_client.report_parsing import ReportTable, parse_report

_XML_DECL = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
_MAIN_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def _xlsx_bytes(
    sheets: dict[str, str],
    shared_strings: str | None = None,
) -> bytes:
    """Собрать минимальный XLSX-архив из XML-частей."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for path, content in sheets.items():
            archive.writestr(path, content)
        if shared_strings is not None:
            archive.writestr("xl/sharedStrings.xml", shared_strings)
    return buffer.getvalue()


def _sheet(rows_xml: str) -> str:
    return f'{_XML_DECL}<worksheet xmlns="{_MAIN_NS}"><sheetData>{rows_xml}</sheetData></worksheet>'


def _with_compression_method(data: bytes, method: int) -> bytes:
    """Подменить метод сжатия в заголовках ZIP-архива."""
    patched = bytearray(data)
    local = patched.find(b"PK\x03\x04")
    patched[local + 8 : local + 10] = method.to_bytes(2, "little")
    central = patched.find(b"PK\x01\x02")
    patched[central + 10 : central + 12] = method.to_bytes(2, "little")
    return bytes(patched)


def test_report_table_hides_content_in_repr_and_str() -> None:
    table = ReportTable(
        headers=("secret_header", "another_header"),
        rows=(("secret_value", "other_value"),),
    )

    assert repr(table) == "ReportTable(columns=2, rows=1)"
    assert str(table) == "ReportTable(columns=2, rows=1)"
    assert "secret" not in repr(table)
    assert "secret" not in str(table)


def test_report_table_is_frozen_and_slotted() -> None:
    table = ReportTable(headers=("h",), rows=(("v",),))

    assert not hasattr(table, "__dict__")
    with pytest.raises(FrozenInstanceError):
        table.headers = ()  # type: ignore[misc]


def test_parse_csv_with_semicolon_delimiter() -> None:
    table = parse_report(b"a;b\r\n1;2\r\n", file_type="CSV", delimiter=";")

    assert table.headers == ("a", "b")
    assert table.rows == (("1", "2"),)


def test_parse_csv_uses_comma_by_default() -> None:
    table = parse_report(b"a,b\r\n1,2\r\n", file_type="CSV")

    assert table.headers == ("a", "b")
    assert table.rows == (("1", "2"),)


def test_parse_csv_strips_utf8_bom() -> None:
    table = parse_report(b"\xef\xbb\xbfa,b\r\n1,2\r\n", file_type="CSV")

    assert table.headers == ("a", "b")
    assert table.rows == (("1", "2"),)


def test_parse_csv_skips_empty_lines() -> None:
    table = parse_report(b"a,b\r\n\r\n1,2\r\n\r\n", file_type="CSV")

    assert table.headers == ("a", "b")
    assert table.rows == (("1", "2"),)


def test_parse_csv_without_header_puts_all_rows_in_rows() -> None:
    table = parse_report(b"a,b\r\n1,2\r\n", file_type="CSV", with_header=False)

    assert table.headers == ()
    assert table.rows == (("a", "b"), ("1", "2"))


def test_parse_csv_empty_file_returns_empty_table() -> None:
    assert parse_report(b"", file_type="CSV") == ReportTable((), ())


def test_parse_csv_handles_quotes_delimiter_and_newline_in_value() -> None:
    table = parse_report(b'a,b\r\n"x,y","line1\nline2"\r\n', file_type="CSV")

    assert table.headers == ("a", "b")
    assert table.rows == (("x,y", "line1\nline2"),)


def test_parse_csv_invalid_utf8_raises_without_content() -> None:
    with pytest.raises(ReportParseError) as excinfo:
        parse_report(b"\xff\xfeSECRET_MARKER", file_type="CSV")

    assert "SECRET_MARKER" not in str(excinfo.value)


def test_parse_report_detects_csv_for_lowercase_and_none() -> None:
    lower = parse_report(b"a,b\n1,2\n", file_type="csv")
    auto = parse_report(b"a,b\n1,2\n")

    assert lower.headers == ("a", "b")
    assert auto.headers == ("a", "b")


def test_parse_xlsx_inline_string_joins_all_t_parts() -> None:
    content = _xlsx_bytes(
        {
            "xl/worksheets/sheet1.xml": _sheet(
                '<row r="1"><c r="A1" t="inlineStr"><is><t>Прив</t><r><t>ет</t></r></is></c></row>'
            )
        }
    )

    table = parse_report(content, file_type="XLSX")

    assert table.headers == ("Привет",)


def test_parse_xlsx_parses_numeric_and_no_type_cells() -> None:
    content = _xlsx_bytes(
        {
            "xl/worksheets/sheet1.xml": _sheet(
                '<row r="1"><c r="A1"><v>42</v></c>'
                '<c r="B1" t="n"><v>3.5</v></c></row>'
                '<row r="2"><c r="A2"><v>7</v></c></row>'
            )
        }
    )

    table = parse_report(content, file_type="XLSX")

    assert table.headers == ("42", "3.5")
    assert table.rows == (("7",),)


def test_parse_xlsx_parses_shared_strings() -> None:
    shared_strings = (
        f'{_XML_DECL}<sst xmlns="{_MAIN_NS}" count="2" uniqueCount="2">'
        "<si><t>Заголовок</t></si>"
        "<si><r><t>час</t></r><r><t>ть</t></r></si>"
        "</sst>"
    )
    content = _xlsx_bytes(
        {
            "xl/worksheets/sheet1.xml": _sheet(
                '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c></row>'
            )
        },
        shared_strings=shared_strings,
    )

    table = parse_report(content, file_type="XLSX")

    assert table.headers == ("Заголовок", "часть")


def test_parse_xlsx_parses_formula_string() -> None:
    content = _xlsx_bytes(
        {"xl/worksheets/sheet1.xml": _sheet('<row r="1"><c r="A1" t="str"><v>Итог</v></c></row>')}
    )

    table = parse_report(content, file_type="XLSX")

    assert table.headers == ("Итог",)


def test_parse_xlsx_parses_boolean_cells() -> None:
    content = _xlsx_bytes(
        {
            "xl/worksheets/sheet1.xml": _sheet(
                '<row r="1"><c r="A1" t="b"><v>1</v></c><c r="B1" t="b"><v>0</v></c></row>'
            )
        }
    )

    table = parse_report(content, file_type="XLSX")

    assert table.headers == ("TRUE", "FALSE")


def test_parse_xlsx_fills_sparse_cells() -> None:
    content = _xlsx_bytes(
        {
            "xl/worksheets/sheet1.xml": _sheet(
                '<row r="1"><c r="A1" t="inlineStr"><is><t>a</t></is></c>'
                '<c r="C1" t="inlineStr"><is><t>c</t></is></c></row>'
                '<row r="2"><c r="A2" t="inlineStr"><is><t>1</t></is></c>'
                '<c r="C2" t="inlineStr"><is><t>3</t></is></c></row>'
            )
        }
    )

    table = parse_report(content, file_type="XLSX")

    assert table.headers == ("a", "", "c")
    assert table.rows == (("1", "", "3"),)


def test_parse_xlsx_supports_two_letter_column() -> None:
    content = _xlsx_bytes(
        {
            "xl/worksheets/sheet1.xml": _sheet(
                '<row r="1"><c r="A1" t="inlineStr"><is><t>first</t></is></c>'
                '<c r="AA1" t="inlineStr"><is><t>last</t></is></c></row>'
            )
        }
    )

    table = parse_report(content, file_type="XLSX")

    assert len(table.headers) == 27
    assert table.headers[0] == "first"
    assert table.headers[1:26] == ("",) * 25
    assert table.headers[26] == "last"


def test_parse_xlsx_selects_first_sheet_by_workbook_order() -> None:
    workbook = (
        f'{_XML_DECL}<workbook xmlns="{_MAIN_NS}" xmlns:r="{_REL_NS}">'
        "<sheets>"
        '<sheet name="Second" sheetId="2" r:id="rId2"/>'
        '<sheet name="First" sheetId="1" r:id="rId1"/>'
        "</sheets></workbook>"
    )
    rels = (
        f"{_XML_DECL}<Relationships "
        'xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="worksheet" Target="worksheets/sheet2.xml"/>'
        "</Relationships>"
    )
    content = _xlsx_bytes(
        {
            "xl/workbook.xml": workbook,
            "xl/_rels/workbook.xml.rels": rels,
            "xl/worksheets/sheet1.xml": _sheet(
                '<row r="1"><c r="A1" t="inlineStr"><is><t>from_sheet1</t></is></c></row>'
            ),
            "xl/worksheets/sheet2.xml": _sheet(
                '<row r="1"><c r="A1" t="inlineStr"><is><t>from_sheet2</t></is></c></row>'
            ),
        }
    )

    table = parse_report(content, file_type="XLSX")

    assert table.headers == ("from_sheet2",)


def test_parse_xlsx_falls_back_to_first_sheet_by_number() -> None:
    content = _xlsx_bytes(
        {
            "xl/worksheets/sheet10.xml": _sheet(
                '<row r="1"><c r="A1" t="inlineStr"><is><t>ten</t></is></c></row>'
            ),
            "xl/worksheets/sheet2.xml": _sheet(
                '<row r="1"><c r="A1" t="inlineStr"><is><t>two</t></is></c></row>'
            ),
        }
    )

    table = parse_report(content, file_type="XLSX")

    assert table.headers == ("two",)


def test_parse_xlsx_without_header() -> None:
    content = _xlsx_bytes(
        {
            "xl/worksheets/sheet1.xml": _sheet(
                '<row r="1"><c r="A1" t="inlineStr"><is><t>col1</t></is></c>'
                '<c r="B1" t="inlineStr"><is><t>col2</t></is></c></row>'
                '<row r="2"><c r="A2"><v>1</v></c><c r="B2"><v>2</v></c></row>'
            )
        }
    )

    table = parse_report(content, file_type="XLSX", with_header=False)

    assert table.headers == ()
    assert table.rows == (("col1", "col2"), ("1", "2"))


def test_parse_xlsx_empty_sheet() -> None:
    content = _xlsx_bytes({"xl/worksheets/sheet1.xml": _sheet("")})

    assert parse_report(content, file_type="XLSX") == ReportTable((), ())


def test_parse_xlsx_autodetects_zip_signature() -> None:
    content = _xlsx_bytes(
        {
            "xl/worksheets/sheet1.xml": _sheet(
                '<row r="1"><c r="A1" t="inlineStr"><is><t>auto</t></is></c></row>'
            )
        }
    )

    table = parse_report(content)

    assert table.headers == ("auto",)


def test_parse_xlsx_invalid_zip_raises_without_content() -> None:
    with pytest.raises(ReportParseError) as excinfo:
        parse_report(b"PK\x03\x04SECRET_MARKER-not-a-zip")

    assert "SECRET_MARKER" not in str(excinfo.value)


def test_parse_xlsx_missing_sheet_raises() -> None:
    content = _xlsx_bytes({"xl/styles.xml": "<styles/>"})

    with pytest.raises(ReportParseError):
        parse_report(content, file_type="XLSX")


def test_parse_xlsx_broken_xml_raises_without_content() -> None:
    content = _xlsx_bytes(
        {
            "xl/worksheets/sheet1.xml": (
                f'<worksheet xmlns="{_MAIN_NS}"><sheetData><row>SECRET_MARKER'
            )
        }
    )

    with pytest.raises(ReportParseError) as excinfo:
        parse_report(content, file_type="XLSX")

    assert "SECRET_MARKER" not in str(excinfo.value)


def test_parse_report_rejects_unknown_file_type() -> None:
    with pytest.raises(ReportParseError):
        parse_report(b"a,b\n", file_type="PDF")


def test_parse_xlsx_mixed_inline_and_numeric_rows_have_equal_length() -> None:
    content = _xlsx_bytes(
        {
            "xl/worksheets/sheet1.xml": _sheet(
                '<row r="1">'
                '<c r="A1" t="inlineStr"><is><t>Дата</t></is></c>'
                '<c r="B1" t="inlineStr"><is><t>Количество</t></is></c>'
                '<c r="C1" t="inlineStr"><is><t>Сумма</t></is></c>'
                "</row>"
                '<row r="2">'
                '<c r="A2" t="inlineStr"><is><t>2026-12-19</t></is></c>'
                '<c r="B2" t="n"><v>3</v></c>'
                '<c r="C2"><v>10.5</v></c>'
                "</row>"
            )
        }
    )

    table = parse_report(content, file_type="XLSX")

    assert table.headers == ("Дата", "Количество", "Сумма")
    assert table.rows == (("2026-12-19", "3", "10.5"),)
    assert all(len(row) == len(table.headers) for row in table.rows)


def test_parse_xlsx_rejects_negative_shared_string_index() -> None:
    shared_strings = f'{_XML_DECL}<sst xmlns="{_MAIN_NS}"><si><t>secret</t></si></sst>'
    content = _xlsx_bytes(
        {"xl/worksheets/sheet1.xml": _sheet('<row r="1"><c r="A1" t="s"><v>-1</v></c></row>')},
        shared_strings=shared_strings,
    )

    with pytest.raises(ReportParseError) as excinfo:
        parse_report(content, file_type="XLSX")

    assert "secret" not in str(excinfo.value)


def test_parse_xlsx_rejects_out_of_range_shared_string_index() -> None:
    shared_strings = f'{_XML_DECL}<sst xmlns="{_MAIN_NS}"><si><t>only</t></si></sst>'
    content = _xlsx_bytes(
        {"xl/worksheets/sheet1.xml": _sheet('<row r="1"><c r="A1" t="s"><v>5</v></c></row>')},
        shared_strings=shared_strings,
    )

    with pytest.raises(ReportParseError):
        parse_report(content, file_type="XLSX")


def test_parse_xlsx_rejects_out_of_range_column_ref() -> None:
    content = _xlsx_bytes(
        {
            "xl/worksheets/sheet1.xml": _sheet(
                '<row r="1"><c r="XFE1" t="inlineStr"><is><t>x</t></is></c></row>'
            )
        }
    )

    with pytest.raises(ReportParseError):
        parse_report(content, file_type="XLSX")


def test_parse_xlsx_boolean_cell_without_value_is_empty() -> None:
    content = _xlsx_bytes(
        {
            "xl/worksheets/sheet1.xml": _sheet(
                '<row r="1"><c r="A1" t="b"/><c r="B1" t="b"></c></row>'
            )
        }
    )

    table = parse_report(content, file_type="XLSX")

    assert table.headers == ("", "")


def test_parse_csv_invalid_delimiter_raises_report_parse_error() -> None:
    with pytest.raises(ReportParseError):
        parse_report(b"a,b\n1,2\n", file_type="CSV", delimiter=";;")


def test_parse_xlsx_unsupported_compression_raises_report_parse_error() -> None:
    content = _with_compression_method(
        _xlsx_bytes(
            {
                "xl/worksheets/sheet1.xml": _sheet(
                    '<row r="1"><c r="A1" t="inlineStr"><is><t>x</t></is></c></row>'
                )
            }
        ),
        99,
    )

    with pytest.raises(ReportParseError):
        parse_report(content, file_type="XLSX")


def test_parse_xlsx_unknown_xml_encoding_raises_report_parse_error() -> None:
    content = _xlsx_bytes(
        {"xl/worksheets/sheet1.xml": '<?xml version="1.0" encoding="unknown"?><worksheet/>'}
    )

    with pytest.raises(ReportParseError):
        parse_report(content, file_type="XLSX")


@pytest.mark.parametrize("file_type", [123, object(), ["CSV"]])
def test_parse_report_rejects_non_string_file_type(file_type: object) -> None:
    with pytest.raises(ReportParseError):
        parse_report(b"a,b\n", file_type=file_type)  # type: ignore[arg-type]
