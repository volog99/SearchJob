# Adattato da oletools/oletools/ftguess.py (`FType_Generic_OpenXML.recognize`, `CTYPE_VBAPROJECT`) e
# oletools/oletools/oleobj.py (`find_external_relationships`, `BLACKLISTED_RELATIONSHIP_TYPES`), decalage2/oletools
# commit 6ed6567, licenza BSD-2 (Philippe Lagadec); rifiuto di DTD ed entità con expat da
# defusedxml/defusedxml/expatreader.py (PSF-2.0); i PDF in `pdfcheck` (da pdfid). Idee riscritte: ODF con `Basic/` e `Scripts/`, RTF con `\object`
# (rtfobj, BSD-2), zip-bomb.
"""Controllo di un file scaricato da un sito esterno prima di salvarlo nei documenti (spec JS e formati §6).

L'estensione non basta: tipo ammesso, firma dei primi byte uguale all'estensione (`readers.filetype`), poi il
contenuto: niente macro, niente modelli o oggetti caricati da internet, nei PDF niente azioni automatiche
pericolose (`pdfcheck`), niente
oggetti incorporati in RTF e Word 97, niente archivi che si gonfiano una volta aperti. `check` restituisce il tipo
riconosciuto o solleva `UnsafeFile` con il motivo in italiano per l'utente."""

import io
import re
import zipfile
from xml.parsers import expat

from searchjob.documents import pdfcheck
from searchjob.documents.readers import filetype

MAX_BYTES = 10 * 1024 * 1024  # come `webpolicy.MAX_BYTES`, sotto i 25 MB del caricamento a mano
MAX_UNZIPPED = 100 * 1024 * 1024  # somma dei file dentro un DOCX/XLSX/ODT/ODS
MAX_RATIO = 100  # compressione oltre 100 volte: archivio gonfiato apposta
MAX_MEMBERS = 5000
MAX_XML = 2 * 1024 * 1024  # [Content_Types].xml e relazioni: pochi KB nei file veri

# estensione del nome → tipo dai primi byte (`filetype.detect`)
ALLOWED = {
    ".pdf": ".pdf", ".doc": ".ole", ".docx": ".docx", ".odt": ".odt", ".rtf": ".rtf", ".xlsx": ".xlsx", ".ods": ".ods",
    ".png": ".png", ".jpg": ".jpg", ".jpeg": ".jpg", ".gif": ".gif", ".webp": ".webp", ".tif": ".tif", ".tiff": ".tif",
    ".bmp": ".bmp", ".heic": ".heic", ".heif": ".heic",
}

NOT_ALLOWED = "Tipo di file non ammesso per gli allegati: si salvano PDF, Word, ODT, RTF, Excel, ODS e immagini"
MISMATCH = "Il contenuto del file non corrisponde alla sua estensione: per sicurezza non si salva"
TOO_BIG = "File troppo grande: gli allegati si salvano fino a 10 MB"
SWOLLEN = "Archivio troppo grande una volta aperto: per sicurezza non si salva"
MACRO = "Il documento contiene macro o oggetti incorporati: per sicurezza non si salva"
REMOTE = "Il documento carica contenuti da internet (modello o oggetto esterno): per sicurezza non si salva"
UNCHECKED = "Il documento non si riesce a controllare (struttura rovinata o non ammessa): per sicurezza non si salva"
RTF_OBJECTS = "Il documento RTF contiene oggetti incorporati: per sicurezza non si salva"


class UnsafeFile(ValueError):
    """File che non si salva; il messaggio è per l'utente."""


def check(data: bytes, filename: str) -> str:
    if len(data) > MAX_BYTES:
        raise UnsafeFile(TOO_BIG)
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED:
        raise UnsafeFile(NOT_ALLOWED)
    kind = filetype.detect(data)
    if kind != ALLOWED[ext]:
        raise UnsafeFile(MISMATCH)
    if kind in (".docx", ".xlsx"):
        _check_ooxml(_open_zip(data))
    elif kind in (".odt", ".ods"):
        _check_odf(_open_zip(data))
    elif kind == ".pdf" and (reason := pdfcheck.problem(data)):
        raise UnsafeFile(reason)
    elif kind == ".rtf":
        _check_rtf(data)
    elif kind == ".ole":
        _check_ole(data)
    return kind


# --- ZIP (OOXML e ODF) ---

def _open_zip(data: bytes) -> zipfile.ZipFile:
    """Somme e rapporto di compressione dall'indice, prima di aprire qualunque file dell'archivio."""
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        infos = z.infolist()
    except (zipfile.BadZipFile, OSError, ValueError, NotImplementedError):
        raise UnsafeFile(UNCHECKED) from None
    swollen = any(i.file_size > 1024 * 1024 and i.file_size > MAX_RATIO * max(i.compress_size, 1) for i in infos)
    if swollen or len(infos) > MAX_MEMBERS or sum(i.file_size for i in infos) > MAX_UNZIPPED:
        raise UnsafeFile(SWOLLEN)
    return z


def _read_member(z: zipfile.ZipFile, name: str) -> bytes:
    try:
        with z.open(name) as f:  # mai più di MAX_XML, qualunque cosa dichiari l'indice
            body = f.read(MAX_XML + 1)
    except (zipfile.BadZipFile, OSError, ValueError, NotImplementedError, RuntimeError, EOFError):
        raise UnsafeFile(UNCHECKED) from None  # cifrato, compressione sconosciuta, CRC sbagliato
    if len(body) > MAX_XML:
        raise UnsafeFile(UNCHECKED)
    return body


class _Forbidden(Exception):
    pass


def _forbid(*_: object) -> None:
    raise _Forbidden


def _elements(data: bytes) -> list[tuple[str, dict[str, str]]]:
    """(nome locale, attributi) di ogni elemento, con riferimenti a carattere già risolti; DTD ed entità rifiutate."""
    found: list[tuple[str, dict[str, str]]] = []
    parser = expat.ParserCreate(namespace_separator=" ")
    parser.StartDoctypeDeclHandler = _forbid
    parser.EntityDeclHandler = _forbid
    parser.UnparsedEntityDeclHandler = _forbid
    parser.ExternalEntityRefHandler = _forbid  # type: ignore[assignment]
    parser.StartElementHandler = lambda name, attrs: found.append((name.rsplit(" ", 1)[-1], attrs))
    try:
        parser.Parse(data, True)
    except (_Forbidden, expat.ExpatError):
        raise UnsafeFile(UNCHECKED) from None
    return found


CTYPE_VBAPROJECT = "application/vnd.ms-office.vbaProject"
# da oleobj `BLACKLISTED_RELATIONSHIP_TYPES`, senza `hyperlink`: un link si apre solo col clic dell'utente, mentre
# modelli, oggetti, cornici e sottodocumenti esterni Word li scarica da solo all'apertura
REMOTE_RELATIONSHIPS = {
    "attachedTemplate", "externalLink", "externalLinkPath", "externalReference", "frame", "officeDocument",
    "oleObject", "package", "slideUpdateUrl", "slideMaster", "slide", "slideUpdateInfo", "subDocument", "worksheet",
}


def _check_ooxml(z: zipfile.ZipFile) -> None:
    names = z.namelist()
    lower = [n.lower() for n in names]
    if any(n.endswith(("vbaproject.bin", "vbadata.xml")) or "embeddings/" in n or "activex/" in n
           for n in lower):  # macro, oggetti OLE incorporati (anche fogli e documenti) e controlli ActiveX
        raise UnsafeFile(MACRO)
    if "[Content_Types].xml" not in names:
        raise UnsafeFile(UNCHECKED)
    for _, attrs in _elements(_read_member(z, "[Content_Types].xml")):
        ctype = attrs.get("ContentType", "")
        if ctype == CTYPE_VBAPROJECT or "macroenabled" in ctype.lower():
            raise UnsafeFile(MACRO)
    for name in names:
        if not name.lower().endswith(".rels"):
            continue
        for tag, attrs in _elements(_read_member(z, name)):
            if (tag == "Relationship" and attrs.get("TargetMode") == "External"
                    and attrs.get("Type", "").rsplit("/", 1)[-1] in REMOTE_RELATIONSHIPS):
                raise UnsafeFile(REMOTE)


def _check_odf(z: zipfile.ZipFile) -> None:
    if any(n.startswith(("Basic/", "Scripts/")) for n in z.namelist()):
        raise UnsafeFile(MACRO)


# --- RTF e Word 97 ---

_RTF_OBJECT = re.compile(rb"\\obj[a-z]", re.IGNORECASE)  # \object, \objdata, \objemb, \objclass…
_OLE_STORAGES = [s.encode("utf-16-le") for s in ("Macros", "_VBA_PROJECT", "ObjectPool")]


def _check_rtf(data: bytes) -> None:
    if _RTF_OBJECT.search(data):
        raise UnsafeFile(RTF_OBJECTS)


def _check_ole(data: bytes) -> None:
    """Word 97: i nomi delle cartelle interne (in UTF-16) dicono se ci sono macro o oggetti incorporati."""
    if any(s in data for s in _OLE_STORAGES):
        raise UnsafeFile(MACRO)
