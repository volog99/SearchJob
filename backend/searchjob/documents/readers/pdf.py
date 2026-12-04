"""PDF pagina per pagina (spec Fase 11 §A.1–2): testo dove c'è, OCR delle pagine scansionate, tabelle in chiaro."""

import io
import logging
from typing import Any

from pypdf import PdfReader

from searchjob.documents import ocr
from searchjob.documents.readers.base import Extraction, ScannedWithoutOcr

MIN_PAGE_TEXT = 30  # sotto questo una pagina si considera scansionata
RENDER_SCALE = 300 / 72  # 300 DPI
VISION_SCALE = 200 / 72  # 200 DPI: basta al modello locale e pesa meno


def _open(data: bytes) -> PdfReader:
    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted and not reader.decrypt(""):  # protetto solo dal proprietario: si apre senza password
        raise ValueError("Il PDF è protetto da una password di apertura: aprilo, salvalo senza password e "
                         "ricaricalo")
    return reader


class _Tables:
    """Tabelle (es. estratto INPS, scheda anagrafica): ogni riga diventa «intestazione: valore; …».
    Il PDF si apre con pdfplumber una volta sola, alla prima pagina che serve (P11)."""

    def __init__(self, data: bytes) -> None:
        self.data, self.failed = data, False
        self.doc: Any = None

    def close(self) -> None:
        if self.doc is not None:
            self.doc.close()

    def __call__(self, page_index: int) -> list[str]:
        try:
            if self.doc is None and not self.failed:
                import pdfplumber

                self.doc = pdfplumber.open(io.BytesIO(self.data), password="")
            if self.doc is None:
                return []
            return _table_lines(self.doc.pages[page_index].extract_tables())
        except Exception:  # noqa: BLE001 - le tabelle sono un aiuto, mai un errore
            self.failed = self.doc is None
            return []


def _table_lines(tables: list[Any]) -> list[str]:
    lines: list[str] = []
    for table in tables:
        if len(table) < 2:
            continue
        header = [str(h or "").strip() for h in table[0]]
        for row in table[1:]:
            cells = [f"{h}: {str(v).strip()}" for h, v in zip(header, row, strict=False) if h and v and str(v).strip()]
            if cells:
                lines.append("; ".join(cells))
    return lines


def _render(data: bytes, index: int, scale: float) -> Any:
    import pypdfium2 as pdfium

    document = pdfium.PdfDocument(data, password="")
    try:
        return document[index].render(scale=scale).to_pil()
    finally:
        document.close()


def _ocr_page(data: bytes, index: int) -> tuple[str, float]:
    return ocr.ocr_best(_render(data, index, RENDER_SCALE), ocr.PSM_PAGE)


def render_page(data: bytes, index: int) -> bytes:
    """Una pagina come immagine JPEG a 200 DPI, per l'AI locale con la visione."""
    buf = io.BytesIO()
    _render(data, index, VISION_SCALE).convert("RGB").save(buf, format="JPEG", quality=85)
    return buf.getvalue()


def read_pdf(data: bytes, *, max_pages: int | None = None) -> Extraction:
    reader = _open(data)
    if max_pages is not None and len(reader.pages) > max_pages:
        raise ValueError(f"PDF troppo lungo da leggere: più di {max_pages} pagine")
    tables = _Tables(data)
    try:
        return _read_pages(reader, data, tables)
    finally:
        tables.close()


def _read_pages(reader: PdfReader, data: bytes, tables: _Tables) -> Extraction:
    pages: list[str] = []
    scanned: list[int] = []
    confidences: list[float] = []
    text_pages, missing_ocr = 0, False
    for index, page in enumerate(reader.pages):
        text = (page.extract_text() or "").strip()
        if len(text) >= MIN_PAGE_TEXT:
            text_pages += 1
            pages.append("\n".join([text, *tables(index)]))
            continue
        scanned.append(index)
        try:
            ocr_text, conf = _ocr_page(data, index)
        except ocr.OcrUnavailable:
            missing_ocr = True  # senza Tesseract si tiene il poco testo della pagina
            pages.append(text)
            continue
        except Exception:  # noqa: BLE001 - una pagina che non si disegna non ferma le altre
            logging.getLogger("searchjob").warning("Pagina %s del PDF non disegnata", index + 1)
            pages.append(text)
            continue
        pages.append(ocr_text if len(ocr_text.strip()) >= len(text) else text)
        confidences.append(conf)
    joined = "\n\n".join(p for p in pages if p).strip()
    method = "testo" if not confidences else ("ocr" if text_pages == 0 else "testo+ocr")
    conf_mean = round(sum(confidences) / len(confidences), 1) if confidences else None
    result = Extraction(joined, conf_mean, method, pages=pages, scanned=scanned)
    if not joined and missing_ocr:
        raise ScannedWithoutOcr(result)
    return result
