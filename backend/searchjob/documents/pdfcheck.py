# Parole chiave e nomi esadecimali (`/J#61vaScript`) da pdfid.py 0.2.10 (DidierStevens/DidierStevensSuite commit
# ec10260, pubblico dominio). Idea riscritta: azioni automatiche ammesse solo se cambiano pagina o vista (ISO 32000-1
# §12.6, tipi d'azione della tabella 198).
"""Controllo di un PDF scaricato prima di salvarlo (spec JS e formati §6), usato da `filecheck.check`.

Si rifiutano le parole chiave che fanno partire qualcosa o portano altro dentro il file (JavaScript, avvio di
programmi, file incorporati, XFA). `/OpenAction` e `/AA` (azioni automatiche) passano solo se ogni azione della catena
apre una pagina o cambia la vista (`/GoTo` o una destinazione), in ogni versione scritta nel file (aggiornamenti
incrementali, oggetti fuori dalla tabella xref), letta senza chiavi ripetute; nel dubbio si rifiuta. `problem` restituisce il
motivo in italiano per l'utente, o None se il PDF si può salvare."""

import bisect
import io
import re
from typing import Any

MAX_PDF_OBJECTS = 200_000
MAX_ACTION_CHAIN = 32  # azioni in fila con /Next: nei file veri una o due

PDF_ACTIVE = ("Il PDF contiene azioni automatiche (JavaScript, avvio di programmi, file incorporati o moduli XFA): "
              "per sicurezza non si salva. Puoi aprirlo dal sito dell'annuncio")
PDF_BROKEN = "Il PDF è rovinato o protetto e non si riesce a controllare: per sicurezza non si salva"
PDF_ACTION = ("Il PDF fa partire da solo un'azione automatica pericolosa ({}): per sicurezza non si salva. "
              "Puoi aprirlo dal sito dell'annuncio")
PDF_ACTION_UNCHECKED = ("Il PDF ha un'azione automatica che non si riesce a controllare: per sicurezza non si salva. "
                        "Puoi aprirlo dal sito dell'annuncio")

# da pdfid `keywords`, senza /OpenAction e /AA che si controllano azione per azione
PDF_KEYWORDS = {"/JS", "/JavaScript", "/Launch", "/EmbeddedFile", "/EmbeddedFiles", "/XFA", "/RichMedia"}
AUTO_ACTIONS = {"/OpenAction", "/AA"}
SAFE_ACTION = "/GoTo"  # elenco degli ammessi: ogni altro tipo d'azione si rifiuta
ACTION_LABELS = {
    "/URI": "apertura di un indirizzo web", "/Launch": "avvio di un programma", "/JavaScript": "programma JavaScript",
    "/SubmitForm": "invio di un modulo", "/ImportData": "lettura di dati da un altro file",
    "/GoToR": "apertura di un altro file", "/GoToE": "apertura di un file incorporato",
    "/Rendition": "contenuto multimediale", "/Sound": "suono", "/Movie": "filmato", "/Named": "comando del lettore",
    "/ResetForm": "azzeramento di un modulo", "/Hide": "elementi nascosti", "/SetOCGState": "livelli nascosti",
    "/Thread": "lettura di un articolo", "/Trans": "transizione", "/GoTo3DView": "vista 3D",
    "/RichMediaExecute": "contenuto multimediale",
}
_LABEL = re.compile(r"/([A-Za-z0-9]{1,30})")

_NAME = re.compile(rb"/((?:[A-Za-z0-9]|#[0-9A-Fa-f]{2})+)")
_HEX = re.compile(rb"#([0-9A-Fa-f]{2})")
_STREAM = re.compile(rb"(?<![A-Za-z])stream(?:\r\n|\r|\n)")
_OBJECT = re.compile(rb"\d+\s+\d+\s+obj\b")
_ENDOBJ = re.compile(b"endobj")
_DEFINITION = re.compile(rb"(?<![0-9])(\d+)\s+(\d+)\s+obj\b")


class Refused(Exception):
    """PDF da non salvare; il messaggio è per l'utente."""


def problem(data: bytes) -> str | None:
    try:
        spans = _text_spans(data)
        if PDF_KEYWORDS & {name for _, name in _raw_names(data, spans)}:
            raise Refused(PDF_ACTIVE)
        _check_structure(data, spans)
    except Refused as exc:
        return str(exc)
    return None


def _text_spans(data: bytes) -> list[tuple[int, int]]:
    """Il file senza il contenuto dei flussi: byte compressi a caso formano spesso «/JS» o «/AA». Un flusso che
    contiene oggetti scritti in chiaro (un lettore che ricostruisce la tabella li trova) resta da controllare."""
    spans, pos = [], 0
    while m := _STREAM.search(data, pos):
        spans.append((pos, m.start()))
        end = data.find(b"endstream", m.end())
        if end < 0:
            raise Refused(PDF_BROKEN)
        if _OBJECT.search(data, m.end(), end):
            spans.append((m.end(), end))
        pos = end + len(b"endstream")
    spans.append((pos, len(data)))
    return spans


def _raw_names(data: bytes, spans: list[tuple[int, int]]) -> list[tuple[int, str]]:
    """Come pdfid: (posizione, nome) con i codici esadecimali tradotti (`/J#61vaScript` → `/JavaScript`)."""
    return [(m.start(), "/" + _HEX.sub(lambda h: bytes([int(h.group(1), 16)]), m.group(1)).decode("latin-1"))
            for start, end in spans for m in _NAME.finditer(data, start, end)]


def _check_structure(data: bytes, spans: list[tuple[int, int]]) -> None:
    """Tutti gli oggetti letti da pypdf, anche quelli compressi nei flussi di oggetti (`/ObjStm`), che una ricerca nei
    byte non vede: parole chiave e oggetti con `/OpenAction` o `/AA`. Poi ogni definizione nei byte degli oggetti
    con un'azione automatica (`_Objects`). Ogni errore di lettura vale come PDF da non salvare."""
    from pypdf import PdfReader
    from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject, NameObject

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise Refused(PDF_BROKEN)
        refs = [IndirectObject(num, gen, reader) for gen, table in reader.xref.items() for num in table]
        refs += [IndirectObject(num, 0, reader) for num in reader.xref_objStm]
        if len(refs) > MAX_PDF_OBJECTS:
            raise Refused(PDF_BROKEN)
        names: set[str] = set()
        containers: set[tuple[int, int]] = set()  # oggetti con /OpenAction o /AA, anche in un dizionario interno
        for ref in refs:
            stack: list[Any] = [ref.get_object()]
            while stack:
                obj = stack.pop()
                if isinstance(obj, DictionaryObject):  # anche i flussi: il dizionario, non il contenuto
                    names.update(str(k) for k in obj)
                    if AUTO_ACTIONS.intersection(obj):
                        containers.add((ref.idnum, ref.generation))
                    stack.extend(v for v in obj.values() if not isinstance(v, IndirectObject))
                elif isinstance(obj, ArrayObject):
                    stack.extend(v for v in obj if not isinstance(v, IndirectObject))
                elif isinstance(obj, NameObject):
                    names.add(str(obj))
        if PDF_KEYWORDS & names:
            raise Refused(PDF_ACTIVE)
        objects = _Objects(data, spans, reader)
        # dove il nome sta nei byte, la definizione che lo contiene deve averlo come chiave
        required = {objects.enclosing(pos) for pos, name in _raw_names(data, spans) if name in AUTO_ACTIONS}
        touched = required | {start for num, gen in containers for start in objects.definitions(num, gen)}
        actions = _Actions(objects)
        for start in sorted(touched):
            found = actions.check_container(objects.parse(start))
            if not found and start in required:
                raise Refused(PDF_ACTION_UNCHECKED)
    except Refused:
        raise
    except Exception:  # noqa: BLE001 - un PDF rovinato fa uscire di tutto da pypdf (ricorsione, zlib, indici)
        raise Refused(PDF_BROKEN) from None


class _StrictReader:
    """Per `read_object` di pypdf: in modo rigoroso una chiave ripetuta (`<< /S /GoTo /S /URI >>`, pypdf terrebbe la
    prima, un altro lettore l'ultima) o un oggetto rovinato è un errore invece di un avviso."""

    strict = True

    def __init__(self, reader: Any) -> None:
        self.reader = reader

    def get_object(self, ref: Any) -> Any:  # la lunghezza di un flusso scritta in un altro oggetto
        return self.reader.get_object(ref)


class _Objects:
    """Ogni definizione `N G obj` scritta nei byte fuori dai flussi: anche le versioni vecchie di un aggiornamento
    incrementale e gli oggetti fuori dalla tabella xref, che un lettore potrebbe usare al posto di quella di pypdf."""

    def __init__(self, data: bytes, spans: list[tuple[int, int]], reader: Any) -> None:
        self.data, self.reader = data, reader
        self.stream, self.pdf = io.BytesIO(data), _StrictReader(reader)
        self.bodies: dict[int, int] = {}  # inizio della definizione → inizio dell'oggetto
        self.by_ref: dict[tuple[int, int], list[int]] = {}
        for start, end in spans:
            for m in _DEFINITION.finditer(data, start, end):
                self.bodies[m.start()] = m.end()
                self.by_ref.setdefault((int(m.group(1)), int(m.group(2))), []).append(m.start())
        self.starts = sorted(self.bodies)
        # il primo `endobj` dopo ogni definizione, calcolato una volta: cercarlo per ogni nome sarebbe quadratico
        endobjs = [m.start() for m in _ENDOBJ.finditer(data)]
        self.ends: dict[int, int] = {}
        for start, body in self.bodies.items():
            i = bisect.bisect_left(endobjs, body)
            self.ends[start] = endobjs[i] if i < len(endobjs) else len(data)
        self.parsed: dict[int, Any] = {}

    def enclosing(self, pos: int) -> int:
        """La definizione che contiene la posizione; fuori da ogni oggetto (es. nel trailer) nel dubbio no."""
        i = bisect.bisect_right(self.starts, pos) - 1
        if i < 0 or self.ends[self.starts[i]] < pos:
            raise Refused(PDF_ACTION_UNCHECKED)
        return self.starts[i]

    def definitions(self, num: int, gen: int) -> list[int]:
        if num in self.reader.xref_objStm:  # compresso in un flusso di oggetti: nel dubbio no
            raise Refused(PDF_ACTION_UNCHECKED)
        if not (starts := self.by_ref.get((num, gen))):  # riferimento a un oggetto che non c'è
            raise Refused(PDF_ACTION_UNCHECKED)
        return starts

    def parse(self, start: int) -> Any:
        from pypdf.generic import read_object

        if start not in self.parsed:
            pos = self.bodies[start]
            while pos < len(self.data) and self.data[pos] in b" \t\r\n\f\x00":
                pos += 1
            self.stream.seek(pos)
            try:
                self.parsed[start] = read_object(self.stream, self.pdf)  # type: ignore[arg-type]
            except Exception:  # noqa: BLE001 - definizione che non si legge: nel dubbio no
                raise Refused(PDF_ACTION_UNCHECKED) from None
        return self.parsed[start]

    def versions(self, num: int, gen: int) -> list[Any]:
        return [self.parse(start) for start in self.definitions(num, gen)]


class _Actions:
    """Una catena di azioni (ISO 32000-1 §12.6.2): ogni azione ammessa solo se `/GoTo`, poi le seguenti in `/Next`.
    Un riferimento vale per tutte le versioni dell'oggetto scritte nei byte."""

    def __init__(self, objects: _Objects) -> None:
        self.objects = objects
        self.seen: set[tuple[int, int, bool]] = set()

    def check_container(self, root: Any) -> bool:
        """Ogni `/OpenAction` e `/AA` dell'oggetto e dei suoi dizionari interni; False se non ce n'è nessuno."""
        from pypdf.generic import ArrayObject, DictionaryObject

        found, stack = False, [root]
        while stack:
            obj = stack.pop()
            if isinstance(obj, DictionaryObject):
                for key, value in dict.items(obj):
                    if key == "/OpenAction":
                        self.check(value, 0, destination_ok=True)
                    elif key == "/AA":
                        self.check_triggers(value)
                    found = found or key in AUTO_ACTIONS
                stack.extend(dict.values(obj))
            elif isinstance(obj, ArrayObject):
                stack.extend(list.__iter__(obj))
        return found

    def check_triggers(self, value: Any) -> None:
        """`/AA`: dizionario di azioni (/O, /C, /K, /F, /V, /PO, /PC, /WC…), ognuna controllata."""
        from pypdf.generic import DictionaryObject

        for table in self.versions(value):
            if not isinstance(table, DictionaryObject):
                raise Refused(PDF_ACTION_UNCHECKED)
            for trigger in dict.values(table):
                self.check(trigger, 0, destination_ok=False)

    def versions(self, value: Any) -> list[Any]:
        from pypdf.generic import IndirectObject

        if isinstance(value, IndirectObject):
            return self.objects.versions(value.idnum, value.generation)
        return [value]

    def check(self, value: Any, depth: int, *, destination_ok: bool) -> None:
        """`destination_ok`: per `/OpenAction` vale anche una destinazione (array, nome o stringa); in `/AA` e in
        `/Next` un array è un elenco di azioni."""
        from pypdf.generic import IndirectObject

        if depth > MAX_ACTION_CHAIN:
            raise Refused(PDF_ACTION_UNCHECKED)
        if isinstance(value, IndirectObject):
            key = (value.idnum, value.generation, destination_ok)
            if key in self.seen:  # già controllato: catena circolare
                return
            self.seen.add(key)
        for version in self.versions(value):
            self._check_one(version, depth, destination_ok=destination_ok)

    def _check_one(self, obj: Any, depth: int, *, destination_ok: bool) -> None:
        from pypdf.generic import (
            ArrayObject,
            ByteStringObject,
            DictionaryObject,
            IndirectObject,
            NameObject,
            NumberObject,
            TextStringObject,
        )

        if destination_ok and isinstance(obj, (NameObject, TextStringObject, ByteStringObject)):
            return  # destinazione con nome
        if isinstance(obj, ArrayObject):
            if destination_ok:  # destinazione: [pagina /Fit], con la pagina come riferimento o numero
                if obj and isinstance(list.__getitem__(obj, 0), (IndirectObject, NumberObject)):
                    return
                raise Refused(PDF_ACTION_UNCHECKED)
            for item in list.__iter__(obj):
                self.check(item, depth + 1, destination_ok=False)
            return
        if not isinstance(obj, DictionaryObject):
            raise Refused(PDF_ACTION_UNCHECKED)
        kind = dict.get(obj, "/S")
        if not isinstance(kind, NameObject):
            raise Refused(PDF_ACTION_UNCHECKED)
        if kind != SAFE_ACTION:
            raise Refused(PDF_ACTION.format(_label(str(kind))))
        following = dict.get(obj, "/Next")
        if following is not None:
            self.check(following, depth + 1, destination_ok=False)


def _label(kind: str) -> str:
    """«URI, apertura di un indirizzo web»: il nome viene dal file, quindi solo lettere e cifre."""
    if not (m := _LABEL.fullmatch(kind)):
        return "tipo sconosciuto"
    return f"{m.group(1)}, {ACTION_LABELS.get(kind, 'azione non ammessa')}"
