"""Lettura dei documenti in ogni formato, sul PC (spec Fase 11 §A).

`read(data, nome)` restituisce il testo, la confidenza dell'OCR, come è stato letto e, per EML e ZIP, i file
contenuti (diventano documenti a sé).
"""

from dataclasses import dataclass, field
from pathlib import Path

from searchjob.documents.readers import containers, images, office, pdf

IMAGE_EXT = images.IMAGE_EXT
OFFICE_EXT = office.OFFICE_EXT
CONTAINER_EXT = containers.CONTAINER_EXT


@dataclass
class Extraction:
    text: str
    confidence: float | None = None  # media dell'OCR (0–100), None se il testo era già nel file
    method: str = "testo"  # testo | ocr | testo+ocr | ai_locale
    children: list[tuple[str, bytes]] = field(default_factory=list)  # allegati di EML, file di ZIP


def read(data: bytes, filename: str) -> Extraction:
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        text, conf, method = pdf.read_pdf(data)
        return Extraction(text, conf, method)
    if ext in IMAGE_EXT:
        text, conf = images.read_image(data)
        return Extraction(text, conf, "ocr")
    if ext in OFFICE_EXT:
        return Extraction(office.read_office(data, ext))
    if ext in CONTAINER_EXT:
        text, children = containers.read_container(data, ext)
        return Extraction(text, children=children)
    raise ValueError(f"Formato non supportato: {ext or 'sconosciuto'}. Si leggono PDF, foto e immagini, "
                     "Word, OpenOffice, RTF, testo, pagine web, email (.eml) e archivi ZIP")
