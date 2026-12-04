# Adattato da xlsx2csv/xlsx2csv.py (github.com/dilshod/xlsx2csv, MIT, © 2025 Dilshod Temirkhodjaev, commit 532438a):
# classi Workbook, Relationships, SharedStrings e Sheet ridotte al testo delle celle (niente CSV, date, stili,
# collegamenti e celle unite) e lette tutte con expat; la parte ODS (content.xml) è nostra.
"""Fogli di calcolo XLSX e ODS (spec JS e formati §5) con la sola libreria standard.

Ogni foglio diventa `## <nome>` e una riga di testo per riga non vuota, celle separate da ` | `. Tetti contro i file
costruiti per riempire la memoria: byte decompressi (MAX_XML in tutto l'archivio), celle (MAX_CELLS, poi si smette di
leggere), ripetizioni ODS (`number-columns-repeated`/`number-rows-repeated`, che possono valere un milione), fogli;
le entità XML (DOCTYPE) si rifiutano."""

import io
import posixpath
import xml.parsers.expat
import zipfile
from collections.abc import Callable
from typing import Any

SHEET_EXT = {".xlsx", ".ods"}
MAX_XML = 50 * 1024 * 1024  # byte decompressi letti in tutto l'archivio
MAX_CELLS = 20_000
MAX_REPEAT = 50  # ripetizioni ODS di una cella o di una riga con testo (le vuote non si scrivono)
MAX_SHEETS = 20
MAX_SHARED = 200_000  # stringhe condivise XLSX
CHUNK = 64 * 1024

Handler = Callable[..., Any]


class _Full(Exception):
    """Tetto delle celle raggiunto: si tiene ciò che è stato letto."""


def _local(name: str) -> str:
    return name.rsplit("}", 1)[-1]  # il parser separa lo spazio dei nomi con «}»: conta solo il nome locale


def _attr(attrs: dict[str, str], name: str) -> str | None:
    return next((value for key, value in attrs.items() if _local(key) == name), None)


def _count(value: str | None) -> int:
    try:
        return max(1, int(value or 1))
    except ValueError:
        return 1


def _refuse_entities(*_args: Any) -> None:
    raise ValueError("Foglio di calcolo con entità XML: rifiutato (può essere costruito per riempire la memoria)")


class _Book:
    """Archivio aperto, byte ancora leggibili e righe di testo raccolte."""

    def __init__(self, z: zipfile.ZipFile) -> None:
        self.z, self.left, self.cells = z, MAX_XML, 0
        self.lines: list[str] = []
        self.title, self.started = "", False

    def parse(self, name: str, start: Handler, end: Handler | None = None, chars: Handler | None = None) -> bool:
        if name not in self.z.namelist():
            return False
        parser = xml.parsers.expat.ParserCreate(namespace_separator="}")
        parser.buffer_text = True
        parser.SetParamEntityParsing(xml.parsers.expat.XML_PARAM_ENTITY_PARSING_NEVER)
        parser.EntityDeclHandler = _refuse_entities
        parser.StartElementHandler = start
        if end:
            parser.EndElementHandler = end
        if chars:
            parser.CharacterDataHandler = chars
        with self.z.open(name) as f:
            while chunk := f.read(CHUNK):
                self.left -= len(chunk)
                if self.left < 0:
                    raise ValueError(f"Foglio di calcolo troppo grande da leggere: il testo supera i "
                                     f"{MAX_XML // (1024 * 1024)} MB")
                parser.Parse(chunk, False)
        parser.Parse(b"", True)
        return True

    def sheet(self, title: str) -> None:
        self.title, self.started = title, False

    def row(self, cells: list[str], times: int = 1) -> None:
        cells = [c for c in cells if c]
        if not cells:
            return
        if not self.started:
            self.lines.append(f"## {self.title}".rstrip())
            self.started = True
        for _ in range(min(times, MAX_REPEAT)):
            if self.cells + len(cells) > MAX_CELLS:
                raise _Full
            self.cells += len(cells)
            self.lines.append(" | ".join(cells))


class _SharedStrings:
    """Da xlsx2csv `SharedStrings`: testo di ogni `<si>`, senza le letture fonetiche `<rPh>`."""

    def __init__(self) -> None:
        self.strings: list[str] = []
        self.si = self.t = self.rph = False
        self.value: list[str] = []

    def start(self, name: str, _attrs: dict[str, str]) -> None:
        name = _local(name)
        if name == "si":
            self.si, self.value = True, []
        elif name == "t" and self.rph:
            self.t = False
        elif name == "t" and self.si:
            self.t = True
        elif name == "rPh":
            self.rph = True

    def end(self, name: str) -> None:
        name = _local(name)
        if name == "si":
            self.si = False
            if len(self.strings) < MAX_SHARED:
                self.strings.append("".join(self.value))
        elif name == "t":
            self.t = False
        elif name == "rPh":
            self.rph = False

    def chars(self, data: str) -> None:
        if self.t:
            self.value.append(data)


class _XlsxSheet:
    """Da xlsx2csv `Sheet`: valori `<v>` e stringhe in linea `<is><t>`, indice nelle stringhe condivise per `t="s"`."""

    def __init__(self, book: _Book, shared: list[str]) -> None:
        self.book, self.shared = book, shared
        self.row: list[str] | None = None
        self.cell: list[str] | None = None
        self.type: str | None = None
        self.value = self.phonetic = False

    def start(self, name: str, attrs: dict[str, str]) -> None:
        name = _local(name)
        if name == "row":
            self.row = []
        elif name == "c" and self.row is not None:
            self.type, self.cell = _attr(attrs, "t"), []
        elif name == "rPh" and self.cell is not None:
            self.phonetic = True
        elif name in ("v", "t") and self.cell is not None:
            self.value = not self.phonetic

    def end(self, name: str) -> None:
        name = _local(name)
        if name == "rPh":
            self.phonetic = False
        elif name in ("v", "t"):
            self.value = False
        elif name == "c" and self.cell is not None and self.row is not None:
            text = "".join(self.cell).strip()
            if self.type == "s":  # indice fuori dall'elenco (file rovinato): cella vuota, come xlsx2csv
                text = self.shared[int(text)] if text.isdigit() and int(text) < len(self.shared) else ""
            self.row.append(text.strip())
            self.cell = None
        elif name == "row" and self.row is not None:
            self.book.row(self.row)
            self.row = None

    def chars(self, data: str) -> None:
        if self.value and self.cell is not None:
            self.cell.append(data)


def _xlsx(book: _Book) -> None:
    sheets: list[tuple[str, str | None]] = []

    def workbook(name: str, attrs: dict[str, str]) -> None:  # da xlsx2csv `Workbook`
        if _local(name) == "sheet" and len(sheets) < MAX_SHEETS:
            sheets.append((_attr(attrs, "name") or "", _attr(attrs, "id")))

    rels: dict[str, str] = {}

    def relationship(name: str, attrs: dict[str, str]) -> None:  # da xlsx2csv `Relationships`
        if _local(name) == "Relationship" and attrs.get("Id"):
            rels[attrs["Id"]] = attrs.get("Target") or ""

    book.parse("xl/workbook.xml", workbook)
    book.parse("xl/_rels/workbook.xml.rels", relationship)
    shared = _SharedStrings()
    book.parse("xl/sharedStrings.xml", shared.start, shared.end, shared.chars)
    for index, (title, rid) in enumerate(sheets, 1):
        target = rels.get(rid or "")
        if target is None:
            path = f"xl/worksheets/sheet{index}.xml"
        else:
            path = target.lstrip("/") if target.startswith("/") else posixpath.normpath(f"xl/{target}")
        sheet = _XlsxSheet(book, shared.strings)
        book.sheet(title)
        book.parse(path, sheet.start, sheet.end, sheet.chars)  # un foglio che non è nell'archivio si salta


class _OdsContent:
    """`content.xml` di ODF: `table:table` → `table:table-row` → `table:table-cell` → `text:p`."""

    def __init__(self, book: _Book) -> None:
        self.book, self.tables = book, 0
        self.row: list[str] | None = None
        self.paras: list[str] | None = None
        self.para: list[str] | None = None
        self.rows_rep = self.cols_rep = 1

    def start(self, name: str, attrs: dict[str, str]) -> None:
        name = _local(name)
        if name == "table":
            self.tables += 1
            if self.tables > MAX_SHEETS:
                raise _Full
            self.book.sheet(_attr(attrs, "name") or "")
        elif name == "table-row":
            self.row, self.rows_rep = [], _count(_attr(attrs, "number-rows-repeated"))
        elif name in ("table-cell", "covered-table-cell") and self.row is not None:
            self.paras, self.cols_rep = [], _count(_attr(attrs, "number-columns-repeated"))
        elif name in ("p", "h") and self.paras is not None:
            self.para = []
        elif self.para is not None and name in ("s", "tab", "line-break"):
            self.para.append(" " * min(_count(_attr(attrs, "c")), 100) if name == "s" else " ")

    def end(self, name: str) -> None:
        name = _local(name)
        if name in ("p", "h") and self.para is not None and self.paras is not None:
            self.paras.append("".join(self.para).strip())
            self.para = None
        elif name in ("table-cell", "covered-table-cell") and self.paras is not None and self.row is not None:
            text = " ".join(p for p in self.paras if p)
            if text:
                self.row.extend([text] * min(self.cols_rep, MAX_REPEAT))
                if len(self.row) > MAX_CELLS:
                    raise _Full
            self.paras = None
        elif name == "table-row" and self.row is not None:
            self.book.row(self.row, self.rows_rep)
            self.row = None

    def chars(self, data: str) -> None:
        if self.para is not None:
            self.para.append(data)


def read_sheet(data: bytes, ext: str) -> str:
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ValueError("Foglio di calcolo rovinato o non valido") from exc
    with z:
        book = _Book(z)
        try:
            if ext == ".xlsx":
                _xlsx(book)
            else:
                content = _OdsContent(book)
                book.parse("content.xml", content.start, content.end, content.chars)
        except _Full:
            pass  # tetto delle celle: basta per trovare gli annunci
        except xml.parsers.expat.ExpatError as exc:
            raise ValueError("Foglio di calcolo rovinato: XML non valido") from exc
        except (RuntimeError, NotImplementedError) as exc:  # cifrato o compresso in un modo non previsto
            raise ValueError("Foglio di calcolo protetto da password o compresso in un formato non letto") from exc
    return "\n".join(book.lines)
