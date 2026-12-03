"""Script dei raccordi ISTAT (T17): lettura degli xlsx con la sola libreria standard, senza rete."""

import importlib.util
import io
import zipfile
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "raccordi_istat.py"
spec = importlib.util.spec_from_file_location("raccordi_istat", SCRIPT)
assert spec and spec.loader
raccordi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(raccordi)

_NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'


def _xlsx(*sheets: list[list[str]], doctype: str = "") -> bytes:
    """xlsx minimo: testi in sharedStrings, una cella vuota saltata come fa Excel."""
    strings: list[str] = []
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for i, rows in enumerate(sheets, start=1):
            xml_rows = []
            for r, row in enumerate(rows, start=1):
                cells = []
                for c, value in enumerate(row):
                    if value == "":
                        continue
                    strings.append(value)
                    cells.append(f'<c r="{"ABCDEFGH"[c]}{r}" t="s"><v>{len(strings) - 1}</v></c>')
                xml_rows.append(f'<row r="{r}">{"".join(cells)}</row>')
            z.writestr(f"xl/worksheets/sheet{i}.xml",
                       f'{doctype}<worksheet {_NS}><sheetData>{"".join(xml_rows)}</sheetData></worksheet>')
        sst = "".join(f"<si><t>{s}</t></si>" for s in strings)
        z.writestr("xl/sharedStrings.xml", f"<sst {_NS}>{sst}</sst>")
    return buf.getvalue()


def test_read_xlsx_keeps_columns_when_cells_are_missing() -> None:
    sheets = raccordi.read_xlsx(_xlsx([["a", "", "c"], ["d", "e"]]))
    assert sheets == [[["a", "", "c"], ["d", "e"]]]


def test_read_xlsx_refuses_doctype() -> None:
    with pytest.raises(ValueError):
        raccordi.read_xlsx(_xlsx([["a"]], doctype='<!DOCTYPE x [<!ENTITY a "b">]>'))


def test_cp2021_units_with_isco() -> None:
    units = [["cod_5", "nome_5", "descr_5"], ["2.1.1.4.1", "Informatici", "lungo testo"],
             ["5.1.2.2.0", "Commessi delle vendite al minuto", "x"]]
    cp = _xlsx([["cod_1"]], [["cod_2"]], [["cod_3"]], [["cod_4"]], units)
    bridge = _xlsx([["codice Isco 08", "nome Isco 08", "codice CP2021", "nome CP2021"],
                    ["251", "Software developers", "2.1.1.4.1", "Informatici"],
                    ["522", "Shop salespersons", "5.1.2.2.0", "Commessi"]])
    rows = raccordi.cp2021_rows(raccordi.read_xlsx(cp), raccordi.read_xlsx(bridge))
    assert rows == [("2.1.1.4.1", "Informatici", "251"), ("5.1.2.2.0", "Commessi delle vendite al minuto", "522")]


def test_ateco_rows_stop_at_the_class() -> None:
    head = ["ORDINE", "CODICE_ATECO_2025", "TITOLO_ITALIANO_ATECO_2025", "EN", "DE", "GERARCHIA_ATECO_2025"]
    data = [head, ["1", "G", "COMMERCIO", "", "", "1"], ["2", "47", "Commercio al dettaglio", "", "", "2"],
            ["3", "47.1", "Dettaglio non specializzato", "", "", "3"], ["4", "47.11", "Supermercati", "", "", "4"],
            ["5", "47.11.1", "Ipermercati", "", "", "5"], ["6", "47.11.10", "Ipermercati", "", "", "6"]]
    rows = raccordi.ateco_rows(raccordi.read_xlsx(_xlsx([["nota"]], data)))
    assert [r[0] for r in rows] == ["G", "47", "47.1", "47.11"]


def test_write_csv_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "out.csv"
    raccordi.write_csv(path, ("codice", "nome"), [("1", "Àèì, «virgolette»")])
    assert path.read_text(encoding="utf-8").splitlines() == ["codice,nome", '1,"Àèì, «virgolette»"']
