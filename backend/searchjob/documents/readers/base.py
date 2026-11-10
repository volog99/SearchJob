"""Risultato della lettura di un file (spec Fase 11 §A)."""

from dataclasses import dataclass, field

from searchjob.documents.ocr import OcrUnavailable


@dataclass
class Extraction:
    text: str
    confidence: float | None = None  # media dell'OCR (0–100), None se il testo era già nel file
    method: str = "testo"  # testo | ocr | testo+ocr | ai_locale | testo+ai_locale
    children: list[tuple[str, bytes]] = field(default_factory=list)  # allegati di EML, file di ZIP
    pages: list[str] = field(default_factory=list)  # PDF: testo pagina per pagina
    scanned: list[int] = field(default_factory=list)  # PDF: pagine senza testo (scansioni)


class ScannedWithoutOcr(OcrUnavailable):
    """PDF solo scansionato e Tesseract assente: le pagine si possono ancora leggere con l'AI locale."""

    def __init__(self, extraction: Extraction) -> None:
        super().__init__("Tesseract non installato")
        self.extraction = extraction
