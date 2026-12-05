# Parole chiave e nomi esadecimali (`/J#61vaScript`) da pdfid.py 0.2.10 (DidierStevens/DidierStevensSuite commit
# ec10260, pubblico dominio). Idea riscritta: azioni automatiche ammesse solo se cambiano pagina o vista (ISO 32000-1
# §12.6, tipi d'azione della tabella 198).
"""Controllo di un PDF scaricato prima di salvarlo (spec JS e formati §6), usato da `filecheck.check`.

Si rifiutano le parole chiave che fanno partire qualcosa o portano altro dentro il file (JavaScript, avvio di
programmi, file incorporati, XFA). `/OpenAction` e `/AA` (azioni automatiche) passano solo se ogni azione della catena
apre una pagina o cambia la vista (`/GoTo` o una destinazione); nel dubbio si rifiuta. `problem` restituisce il
motivo in italiano per l'utente, o None se il PDF si può salvare."""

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


class Refused(Exception):
    """PDF da non salvare; il messaggio è per l'utente."""


def problem(data: bytes) -> str | None:
    try:
        raw = _raw_names(data)
        if PDF_KEYWORDS & raw:
            raise Refused(PDF_ACTIVE)
        _check_structure(data, raw & AUTO_ACTIONS)
    except Refused as exc:
        return str(exc)
    return None


def _pdf_text(data: bytes) -> bytes:
    """Il file senza il contenuto dei flussi: byte compressi a caso formano spesso «/JS» o «/AA». Un flusso che
    contiene oggetti scritti in chiaro (un lettore che ricostruisce la tabella li trova) resta da controllare."""
    parts, pos = [], 0
    while m := _STREAM.search(data, pos):
        parts.append(data[pos:m.start()])
        end = data.find(b"endstream", m.end())
        if end < 0:
            raise Refused(PDF_BROKEN)
        if _OBJECT.search(data, m.end(), end):
            parts.append(data[m.end():end])
        pos = end + len(b"endstream")
    parts.append(data[pos:])
    return b" ".join(parts)


def _raw_names(data: bytes) -> set[str]:
    """Come pdfid: nomi con i codici esadecimali tradotti (`/J#61vaScript` → `/JavaScript`)."""
    return {"/" + _HEX.sub(lambda h: bytes([int(h.group(1), 16)]), m.group(1)).decode("latin-1")
            for m in _NAME.finditer(_pdf_text(data))}


def _check_structure(data: bytes, raw_auto: set[str]) -> None:
    """Tutti gli oggetti letti da pypdf, anche quelli compressi nei flussi di oggetti (`/ObjStm`), che una ricerca nei
    byte non vede: parole chiave, poi ogni `/OpenAction` e `/AA`. Ogni errore di lettura vale come PDF da non
    salvare."""
    from pypdf import PdfReader
    from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject, NameObject

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise Refused(PDF_BROKEN)
        refs = [IndirectObject(num, gen, reader) for gen, table in reader.xref.items() for num in table]
        # solo la tabella xref, prima di leggere: pypdf cerca nel file anche gli oggetti che lì non ci sono
        known = {(ref.generation, ref.idnum) for ref in refs}
        refs += [IndirectObject(num, 0, reader) for num in reader.xref_objStm]
        if len(refs) > MAX_PDF_OBJECTS:
            raise Refused(PDF_BROKEN)
        names: set[str] = set()
        auto: list[tuple[int, str, Any]] = []  # (oggetto che lo contiene, chiave, valore non risolto)
        for ref in refs:
            stack: list[Any] = [ref.get_object()]
            while stack:
                obj = stack.pop()
                if isinstance(obj, DictionaryObject):  # anche i flussi: il dizionario, non il contenuto
                    names.update(str(k) for k in obj)
                    auto += [(ref.idnum, str(k), dict.get(obj, k)) for k in obj if k in AUTO_ACTIONS]
                    stack.extend(v for v in obj.values() if not isinstance(v, IndirectObject))
                elif isinstance(obj, ArrayObject):
                    stack.extend(v for v in obj if not isinstance(v, IndirectObject))
                elif isinstance(obj, NameObject):
                    names.add(str(obj))
        if PDF_KEYWORDS & names:
            raise Refused(PDF_ACTIVE)
        if raw_auto - {key for _, key, _ in auto}:  # nei byte sì, nella struttura no: un lettore potrebbe trovarlo
            raise Refused(PDF_ACTION_UNCHECKED)
        actions = _Actions(known)
        for container, key, value in auto:
            if container in reader.xref_objStm:  # compresso in un flusso di oggetti: nel dubbio no
                raise Refused(PDF_ACTION_UNCHECKED)
            if key == "/OpenAction":
                actions.check(value, 0, destination_ok=True)
            else:
                table = actions.resolve(value)
                if not isinstance(table, DictionaryObject):
                    raise Refused(PDF_ACTION_UNCHECKED)
                for trigger in dict.values(table):  # /O, /C, /K, /F, /V, /PO, /PC, /WC…
                    actions.check(trigger, 0, destination_ok=False)
    except Refused:
        raise
    except Exception:  # noqa: BLE001 - un PDF rovinato fa uscire di tutto da pypdf (ricorsione, zlib, indici)
        raise Refused(PDF_BROKEN) from None


class _Actions:
    """Una catena di azioni (ISO 32000-1 §12.6.2): ogni azione ammessa solo se `/GoTo`, poi le seguenti in `/Next`."""

    def __init__(self, known: set[tuple[int, int]]) -> None:
        self.known = known
        self.seen: set[tuple[int, bool]] = set()

    def resolve(self, value: Any) -> Any:
        """Il valore di un riferimento; un oggetto vuoto (null) non è né azione né destinazione e si rifiuta dopo."""
        from pypdf.generic import IndirectObject

        if not isinstance(value, IndirectObject):
            return value
        if (value.generation, value.idnum) not in self.known:  # inesistente o dentro un /ObjStm
            raise Refused(PDF_ACTION_UNCHECKED)
        return value.get_object()

    def check(self, value: Any, depth: int, *, destination_ok: bool) -> None:
        """`destination_ok`: per `/OpenAction` vale anche una destinazione (array, nome o stringa); in `/AA` e in
        `/Next` un array è un elenco di azioni."""
        from pypdf.generic import (
            ArrayObject,
            ByteStringObject,
            DictionaryObject,
            IndirectObject,
            NameObject,
            NumberObject,
            TextStringObject,
        )

        if depth > MAX_ACTION_CHAIN:
            raise Refused(PDF_ACTION_UNCHECKED)
        if isinstance(value, IndirectObject):
            if (value.idnum, destination_ok) in self.seen:  # già controllato: catena circolare
                return
            self.seen.add((value.idnum, destination_ok))
        obj = self.resolve(value)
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
