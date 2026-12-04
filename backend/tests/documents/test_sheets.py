"""Fogli di calcolo XLSX e ODS letti con la sola libreria standard (spec JS e formati §5), con i tetti contro i file
costruiti per riempire la memoria. File finti generati qui."""

import io
import zipfile

import pytest

from searchjob.documents import readers
from searchjob.documents.readers import sheets

NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
R_NS = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'


def _zip(members: dict[str, str | bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, body in members.items():
            z.writestr(name, body)
    return buf.getvalue()


def _patched(data: bytes, member: str, old: bytes | None, new: bytes) -> bytes:
    """Archivio con un membro cambiato (`old` None: sostituito tutto)."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        members: dict[str, str | bytes] = {n: z.read(n) for n in z.namelist()}
    body = members[member]
    members[member] = new if old is None else bytes(body).replace(old, new)  # type: ignore[arg-type]
    return _zip(members)


def make_xlsx(sheet_rows: dict[str, str], shared: list[str]) -> bytes:
    """`sheet_rows`: nome del foglio → XML delle righe dentro `sheetData`."""
    sheets_xml = "".join(f'<sheet name="{n}" sheetId="{i}" r:id="rId{i}"/>' for i, n in enumerate(sheet_rows, 1))
    rels = "".join(f'<Relationship Id="rId{i}" Type="worksheet" Target="worksheets/sheet{i}.xml"/>'
                   for i in range(1, len(sheet_rows) + 1))
    members: dict[str, str | bytes] = {
        "[Content_Types].xml": "<Types/>",
        "xl/workbook.xml": f"<workbook {NS} {R_NS}><sheets>{sheets_xml}</sheets></workbook>",
        "xl/_rels/workbook.xml.rels": f"<Relationships>{rels}</Relationships>",
        "xl/sharedStrings.xml": f"<sst {NS}>" + "".join(f"<si><t>{s}</t></si>" for s in shared) + "</sst>",
    }
    for i, rows in enumerate(sheet_rows.values(), 1):
        members[f"xl/worksheets/sheet{i}.xml"] = f"<worksheet {NS}><sheetData>{rows}</sheetData></worksheet>"
    return _zip(members)


ODS_NS = ('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
          'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
          'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"')


def make_ods(tables: str) -> bytes:
    content = f"<office:document-content {ODS_NS}><office:body><office:spreadsheet>{tables}" \
              "</office:spreadsheet></office:body></office:document-content>"
    return _zip({"mimetype": "application/vnd.oasis.opendocument.spreadsheet", "content.xml": content})


def test_xlsx_shared_inline_and_numbers() -> None:
    rows = ('<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c></row>'
            '<row r="2"><c r="A2" t="s"><v>2</v></c><c r="B2" t="inlineStr"><is><t>Bergamo</t></is></c>'
            '<c r="D2"><v>1500</v></c></row>'
            '<row r="3"><c r="A3" t="s"><v>99</v></c></row>')
    text = readers.read(make_xlsx({"Offerte": rows, "Vuoto": ""}, ["Mansione", "Sede", "Magazziniere"]),
                        "a.xlsx").text
    assert text == "## Offerte\nMansione | Sede\nMagazziniere | Bergamo | 1500"


def test_xlsx_skips_phonetic_runs() -> None:
    text = sheets.read_sheet(make_xlsx({"F": '<row><c t="s"><v>0</v></c></row>'}, ["Autista<rPh><t>NO</t></rPh>"]),
                             ".xlsx")
    assert text == "## F\nAutista"
    inline = '<row><c t="inlineStr"><is><t>Cuoco</t><rPh><t>NO</t></rPh></is></c></row>'
    assert sheets.read_sheet(make_xlsx({"G": inline}, []), ".xlsx") == "## G\nCuoco"


def test_xlsx_sheet_outside_the_archive_is_skipped() -> None:
    data = make_xlsx({"A": '<row><c t="inlineStr"><is><t>ok</t></is></c></row>'}, [])
    assert sheets.read_sheet(_patched(data, "xl/_rels/workbook.xml.rels", b"worksheets/sheet1.xml",
                                      b"../../../etc/passwd"), ".xlsx") == ""


def test_ods_cells_paragraphs_and_spaces() -> None:
    table = ('<table:table table:name="Annunci"><table:table-row>'
             '<table:table-cell><text:p>Cuoco<text:s text:c="2"/>capo</text:p><text:p>Riva</text:p></table:table-cell>'
             '<table:table-cell table:number-columns-repeated="2"><text:p>x</text:p></table:table-cell>'
             '</table:table-row><table:table-row table:number-rows-repeated="1048576"><table:table-cell/>'
             '</table:table-row></table:table>')
    assert readers.read(make_ods(table), "a.ods").text == "## Annunci\nCuoco  capo Riva | x | x"


def test_ods_repeats_are_capped() -> None:
    cell = '<table:table-cell table:number-columns-repeated="1000000"><text:p>y</text:p></table:table-cell>'
    row = f'<table:table-row table:number-rows-repeated="1000000">{cell}</table:table-row>'
    text = sheets.read_sheet(make_ods(f'<table:table table:name="T">{row}</table:table>'), ".ods")
    lines = text.splitlines()[1:]
    assert len(lines) == sheets.MAX_REPEAT and lines[0].count("y") == sheets.MAX_REPEAT
    assert len(text) < 30_000


def test_cells_cap_stops_reading() -> None:
    rows = "".join(f'<row><c t="inlineStr"><is><t>v{i}</t></is></c></row>' for i in range(sheets.MAX_CELLS + 50))
    text = sheets.read_sheet(make_xlsx({"Lungo": rows}, []), ".xlsx")
    assert text.count("\n") == sheets.MAX_CELLS and f"v{sheets.MAX_CELLS}" not in text


def test_decompressed_size_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sheets, "MAX_XML", 2000)
    rows = "".join(f'<row><c t="inlineStr"><is><t>{"z" * 50}</t></is></c></row>' for _ in range(100))
    with pytest.raises(ValueError, match="troppo grande"):
        sheets.read_sheet(make_xlsx({"A": rows}, []), ".xlsx")


def test_entities_are_refused() -> None:
    bomb = ('<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;">]>'
            f"<sst {NS}><si><t>&b;</t></si></sst>")
    data = make_xlsx({"A": '<row><c t="s"><v>0</v></c></row>'}, [])
    with pytest.raises(ValueError, match="entità"):
        sheets.read_sheet(_patched(data, "xl/sharedStrings.xml", None, bomb.encode()), ".xlsx")


def test_not_a_sheet_raises_value_error() -> None:
    with pytest.raises(ValueError):
        sheets.read_sheet(b"non uno zip", ".xlsx")
