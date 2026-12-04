"""Annunci scaricati come file (spec JS e formati §5): dal tipo dei primi byte al testo, con l'OCR e, se c'è, l'AI
sul PC per locandine e scansioni. Interfaccia per gli altri moduli: `searchjob.documents.document_text`."""

from pathlib import PurePosixPath
from urllib.parse import urlsplit

from searchjob.documents import ScanReader, readers, vision
from searchjob.documents.ocr import OcrUnavailable, open_image
from searchjob.documents.readers import Extraction, ScannedWithoutOcr, filetype

MAX_DOCUMENT_PAGES = 30  # annuncio o bando in PDF: oltre è un documento troppo lungo (e troppo OCR) per un giro
UNREADABLE = "Il file dell'annuncio è rovinato o in una forma che non si legge: incolla il testo dell'annuncio"


def document_text(data: bytes, content_type: str, url: str, read_scan: ScanReader | None = None) -> str | None:
    """Testo di un annuncio in PDF, Word, Excel o immagine (spec JS e formati §5), None per pagine web e testo.
    Il tipo viene dai primi byte (`filetype`), il `Content-Type` serve solo per i vecchi file Office e per scoprire un
    file che non è ciò che dichiara. `read_scan` (solo AI sul PC) rilegge locandine e pagine scansionate."""
    kind, declared = filetype.detect(data), filetype.from_content_type(content_type)
    if kind is None:
        if declared:
            raise ValueError(f"Il file non è un {declared.lstrip('.').upper()} valido: non si legge")
        return None
    if kind in filetype.EXECUTABLE:
        raise ValueError("Il link porta a un programma, non a un annuncio: non si apre")
    if kind == ".ole":  # Word, Excel e PowerPoint vecchi hanno la stessa firma: decide ciò che dichiara il sito
        hint = declared or PurePosixPath(urlsplit(url).path).suffix.lower()
        kind = hint if hint in {".xls", ".ppt"} else ".doc"
    if kind not in readers.IMAGE_EXT | readers.OFFICE_EXT | readers.SHEET_EXT | {".pdf"}:
        raise ValueError(f"Formato {kind.lstrip('.').upper()} non si legge per gli annunci: incolla il testo")
    try:
        extraction = readers.read(data, f"annuncio{kind}", max_pages=MAX_DOCUMENT_PAGES)
    except ScannedWithoutOcr as exc:  # PDF solo scansionato e Tesseract assente
        extraction = exc.extraction
    except OcrUnavailable:  # immagine e Tesseract assente
        extraction = Extraction("")
    except ValueError:  # messaggi in italiano dei lettori (password, troppo lungo, foglio rovinato)
        raise
    except Exception as exc:  # noqa: BLE001 - PDF, immagine o archivio rovinati: mai il nome dell'eccezione
        raise ValueError(UNREADABLE) from exc
    if read_scan is None:
        return extraction.text
    return vision.improve(data, extraction, kind in readers.IMAGE_EXT, read_scan)


def is_large_image(data: bytes, min_side: int) -> bool:
    """Immagine (dai primi byte) con il lato lungo di almeno `min_side` pixel: una locandina, non un'icona."""
    return filetype.detect(data) in readers.IMAGE_EXT and max(open_image(data).size) >= min_side
