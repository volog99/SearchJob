#!/usr/bin/env python3
"""Rigenera i raccordi ISTAT in backend/searchjob/classifications/data/ (T17, spec connettori e carriera §2.8).

Fonte: ISTAT, licenza CC BY 4.0 (https://www.istat.it/note-legali/). Estratti ridotti nel repository:
- cp2021.csv: le 800 unità professionali CP2021 (5 cifre) con il gruppo ISCO-08 (3 cifre) del raccordo ufficiale;
- ateco2025.csv: ATECO 2025 fino alla classe (4 cifre, ~1.000 voci); le sottocategorie si leggono dalla classe.
Uso:
  python3 scripts/raccordi_istat.py              # scarica i tre xlsx dai link ufficiali
  python3 scripts/raccordi_istat.py <cartella>   # usa gli xlsx già scaricati (stessi nomi dei link)
Solo libreria standard: gli xlsx si leggono come ZIP di XML, rifiutando DTD ed entità.
"""

import csv
import io
import re
import sys
import urllib.request
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.parsers import expat

URLS = {
    "cp2021": "https://www.istat.it/wp-content/uploads/2011/03/CP2021.xlsx",
    "isco": "https://www.istat.it/wp-content/uploads/2011/03/raccordo-ISCO08_III-Cp2021_V.xlsx",
    "ateco": "https://www.istat.it/wp-content/uploads/2025/02/StrutturaATECO-2025-IT-EN-DE.xlsx",
}
DEST = Path(__file__).resolve().parents[1] / "backend" / "searchjob" / "classifications" / "data"
MAX_ATECO_LEVEL = 4  # sezione, divisione, gruppo, classe
_M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


class _Forbidden(Exception):
    pass


def _forbid(*_: object) -> None:
    raise _Forbidden


def _xml(data: bytes) -> ET.Element:
    """Adattato da defusedxml/defusedxml/expatreader.py (licenza PSF-2.0), come `profiles/imports/europass.py`."""
    parser = expat.ParserCreate()
    parser.StartDoctypeDeclHandler = _forbid
    parser.EntityDeclHandler = _forbid
    parser.UnparsedEntityDeclHandler = _forbid
    parser.ExternalEntityRefHandler = _forbid  # type: ignore[assignment]
    try:
        parser.Parse(data, True)
    except _Forbidden:
        raise ValueError("xlsx con una DTD: non si legge") from None
    return ET.fromstring(data)


def _column(ref: str) -> int:
    n = 0
    for ch in re.sub(r"\d", "", ref):
        n = n * 26 + ord(ch) - 64
    return n - 1


def read_xlsx(data: bytes) -> list[list[list[str]]]:
    """Fogli → righe → celle come testo; le celle vuote saltate da Excel tornano stringhe vuote."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = z.namelist()
        shared = ["".join(t.text or "" for t in si.iter(f"{_M}t"))
                  for si in _xml(z.read("xl/sharedStrings.xml")).findall(f"{_M}si")] \
            if "xl/sharedStrings.xml" in names else []
        sheets = sorted((n for n in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)),
                        key=lambda n: int(re.sub(r"\D", "", n)))
        out = []
        for name in sheets:
            rows = []
            for row in _xml(z.read(name)).iter(f"{_M}row"):
                cells: list[str] = []
                for c in row.findall(f"{_M}c"):
                    v = c.find(f"{_M}v")
                    if c.get("t") == "s" and v is not None and v.text:
                        text = shared[int(v.text)]
                    elif c.get("t") == "inlineStr":
                        text = "".join(t.text or "" for t in c.iter(f"{_M}t"))
                    else:
                        text = v.text or "" if v is not None else ""
                    col = _column(c.get("r") or "") if c.get("r") else len(cells)
                    cells.extend([""] * (col - len(cells)))
                    cells.append(text.strip())
                rows.append(cells)
            out.append(rows)
        return out


def cp2021_rows(cp: list[list[list[str]]], bridge: list[list[list[str]]]) -> list[tuple[str, str, str]]:
    """Unità professionali (ultimo foglio di CP2021.xlsx) con il gruppo ISCO-08 del raccordo."""
    isco = {r[2]: r[0] for r in bridge[0][1:] if len(r) > 2 and r[0] and r[2]}
    return [(r[0], r[1], isco.get(r[0], "")) for r in cp[-1][1:] if len(r) > 1 and r[0]]


def ateco_rows(sheets: list[list[list[str]]]) -> list[tuple[str, str, str]]:
    """Codice, titolo italiano e livello dal foglio della struttura (il primo è la nota di lettura)."""
    rows = sheets[-1]
    head = rows[0]
    code, title, level = (head.index(k) for k in ("CODICE_ATECO_2025", "TITOLO_ITALIANO_ATECO_2025",
                                                  "GERARCHIA_ATECO_2025"))
    return [(r[code], r[title], r[level]) for r in rows[1:]
            if len(r) > level and r[code] and r[level].isdigit() and int(r[level]) <= MAX_ATECO_LEVEL]


def write_csv(path: Path, header: tuple[str, ...], rows: list[tuple[str, ...]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def _load(name: str, folder: Path | None) -> bytes:
    url = URLS[name]
    if folder is not None:
        return (folder / url.rsplit("/", 1)[1]).read_bytes()
    with urllib.request.urlopen(url, timeout=120) as r:  # noqa: S310 (link ufficiali ISTAT)
        return r.read()


def main(argv: list[str]) -> int:
    folder = Path(argv[1]) if len(argv) > 1 else None
    cp = cp2021_rows(read_xlsx(_load("cp2021", folder)), read_xlsx(_load("isco", folder)))
    ateco = ateco_rows(read_xlsx(_load("ateco", folder)))
    write_csv(DEST / "cp2021.csv", ("codice", "nome", "isco"), cp)
    write_csv(DEST / "ateco2025.csv", ("codice", "titolo", "livello"), ateco)
    sys.stdout.write(f"CP2021: {len(cp)} unità ({sum(1 for r in cp if not r[2])} senza ISCO); "
                     f"ATECO 2025: {len(ateco)} voci, scritte in {DEST}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
