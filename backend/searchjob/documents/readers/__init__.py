"""Lettura dei documenti in ogni formato, sul PC (spec Fase 11 §A).

`read(data, nome)` restituisce il testo, la confidenza dell'OCR, come è stato letto e, per EML e ZIP, i file
contenuti (diventano documenti a sé).
"""

from pathlib import Path

from searchjob.documents.readers import (
    containers,
    credentials,
    images,
    office,
    pdf,
    sheets,
)
from searchjob.documents.readers.base import Extraction, ScannedWithoutOcr

IMAGE_EXT = images.IMAGE_EXT
OFFICE_EXT = office.OFFICE_EXT
CONTAINER_EXT = containers.CONTAINER_EXT
CREDENTIAL_EXT = credentials.CREDENTIAL_EXT  # credenziali digitali europee (EDC)
SHEET_EXT = sheets.SHEET_EXT
__all__ = ["CONTAINER_EXT", "CREDENTIAL_EXT", "IMAGE_EXT", "OFFICE_EXT", "SHEET_EXT", "Extraction", "ScannedWithoutOcr",
           "read"]


def read(data: bytes, filename: str, *, max_pages: int | None = None) -> Extraction:
    """`max_pages`: un PDF più lungo si rifiuta prima di leggerlo (annunci scaricati: niente OCR di cento pagine)."""
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        return pdf.read_pdf(data, max_pages=max_pages)
    if ext in IMAGE_EXT:
        text, conf = images.read_image(data)
        return Extraction(text, conf, "ocr")
    if ext in OFFICE_EXT:
        return Extraction(office.read_office(data, ext))
    if ext in SHEET_EXT:
        return Extraction(sheets.read_sheet(data, ext))
    if ext in CONTAINER_EXT:
        text, children = containers.read_container(data, ext)
        return Extraction(text, children=children)
    if ext in CREDENTIAL_EXT:
        return Extraction(credentials.read_credential(data))
    raise ValueError(f"Formato non supportato: {ext or 'sconosciuto'}. Si leggono PDF, foto e immagini, "
                     "Word, OpenOffice, fogli Excel e OpenOffice, RTF, testo, pagine web, email (.eml), archivi ZIP e credenziali Europass (EDC)")
