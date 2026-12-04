# Idea da filetype.py (h2non/filetype.py, MIT, filetype/types/{document,archive,image}.py): tabella riscritta da noi,
# verificata nei test con le righe di puremagic (MIT).
"""Tipo di un file dai primi byte (spec JS e formati §5), condiviso con gli allegati degli annunci (§6).

`detect` restituisce l'estensione del lettore (`.pdf`, `.docx`, `.xlsx`, `.png`…), `.ole` per i vecchi file Office
(Word, Excel e PowerPoint hanno la stessa firma), `exe`/`elf` per i programmi, None per testo, pagine web e tipi
sconosciuti. I file ZIP si distinguono dai nomi che contengono (OOXML) o dal file `mimetype` (ODF)."""

import io
import re
import zipfile

EXECUTABLE = {"exe", "elf"}
_PDF_LATE = re.compile(rb"%PDF-\d\.\d")  # intestazione completa: «%PDF» da solo può stare nel testo di una pagina
_PREFIXES = [
    (b"%PDF", ".pdf"), (b"\r\n%PDF", ".pdf"), (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", ".ole"), (b"{\\rtf", ".rtf"),
    (b"\x89PNG\r\n\x1a\n", ".png"), (b"\xff\xd8\xff", ".jpg"), (b"GIF87a", ".gif"), (b"GIF89a", ".gif"),
    (b"II*\x00", ".tif"), (b"MM\x00*", ".tif"), (b"\x7fELF", "elf"),
]
_HEIC_BRANDS = {b"heic", b"heix", b"hevc", b"hevx", b"heim", b"heis", b"hevm", b"hevs", b"mif1", b"msf1"}
_OOXML = [("word/document.xml", ".docx"), ("xl/workbook.xml", ".xlsx"), ("ppt/presentation.xml", ".pptx")]
_ODF = {"application/vnd.oasis.opendocument.text": ".odt",
        "application/vnd.oasis.opendocument.spreadsheet": ".ods",
        "application/vnd.oasis.opendocument.presentation": ".odp"}
_CONTENT_TYPES = {
    "application/pdf": ".pdf", "application/msword": ".doc", "application/vnd.ms-excel": ".xls",
    "application/vnd.ms-powerpoint": ".ppt", "application/rtf": ".rtf", "text/rtf": ".rtf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": ".xlsx",
    "image/png": ".png", "image/jpeg": ".jpg", "image/gif": ".gif", "image/webp": ".webp", "image/tiff": ".tif",
    "image/bmp": ".bmp", "image/heic": ".heic", "image/heif": ".heic", **_ODF,
}


def _zip_kind(data: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = set(z.namelist())
            for member, kind in _OOXML:
                if member in names:
                    return kind
            if "mimetype" in names:
                with z.open("mimetype") as f:  # pochi byte: mai tutto il file, anche se dichiarato enorme
                    return _ODF.get(f.read(100).decode("ascii", errors="ignore").strip(), ".zip")
    except (zipfile.BadZipFile, OSError, ValueError, NotImplementedError):
        pass
    return ".zip"


def detect(data: bytes) -> str | None:
    for prefix, kind in _PREFIXES:
        if data.startswith(prefix):
            return kind
    if data.startswith(b"PK\x03\x04"):
        return _zip_kind(data)
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    if data[4:8] == b"ftyp" and data[8:12] in _HEIC_BRANDS:
        return ".heic"
    if data.startswith(b"BM") and len(data) >= 26 and data[6:10] == b"\0\0\0\0":  # campi riservati a zero
        return ".bmp"
    if data.startswith(b"MZ") and len(data) >= 64:  # intestazione DOS di 64 byte
        return "exe"
    if _PDF_LATE.search(data[:1024]):  # i lettori PDF accettano byte prima dell'intestazione
        return ".pdf"
    return None


def from_content_type(content_type: str) -> str | None:
    """Estensione dichiarata dal server (`Content-Type`), None per pagine web, testo e tipi sconosciuti."""
    return _CONTENT_TYPES.get(content_type.split(";")[0].strip().lower())
