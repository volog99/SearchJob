"""PDF pagina per pagina (spec Fase 11 §A.1–2): testo dove c'è, OCR delle pagine scansionate, tabelle in chiaro."""

import io
import logging

from pypdf import PdfReader

from searchjob.documents import ocr

MIN_PAGE_TEXT = 30  # sotto questo una pagina si considera scansionata
RENDER_SCALE = 300 / 72  # 300 DPI


def _open(data: bytes) -> PdfReader:
    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted and not reader.decrypt(""):  # protetto solo dal proprietario: si apre senza password
        raise ValueError("Il PDF è protetto da una password di apertura: aprilo, salvalo senza password e "
                         "ricaricalo")
    return reader


def _tables(data: bytes, page_index: int) -> list[str]:
    """Tabelle (es. estratto INPS, scheda anagrafica): ogni riga diventa «intestazione: valore; …»."""
    try:
        import pdfplumber

        with pdfplumber.open(io.BytesIO(data), password="") as doc:
            tables = doc.pages[page_index].extract_tables()
    except Exception:  # noqa: BLE001 - le tabelle sono un aiuto, mai un errore
        return []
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


def _ocr_page(data: bytes, index: int) -> tuple[str, float]:
    import pypdfium2 as pdfium

    document = pdfium.PdfDocument(data, password="")
    try:
        image = document[index].render(scale=RENDER_SCALE).to_pil()
    finally:
        document.close()
    return ocr.ocr_best(image, ocr.PSM_PAGE)


def read_pdf(data: bytes) -> tuple[str, float | None, str]:
    reader = _open(data)
    parts: list[str] = []
    confidences: list[float] = []
    text_pages, missing_ocr = 0, False
    for index, page in enumerate(reader.pages):
        text = (page.extract_text() or "").strip()
        if len(text) >= MIN_PAGE_TEXT:
            text_pages += 1
            parts.append("\n".join([text, *_tables(data, index)]))
            continue
        try:
            ocr_text, conf = _ocr_page(data, index)
        except ocr.OcrUnavailable:
            missing_ocr = True  # senza Tesseract si tiene il poco testo della pagina
            parts.append(text)
            continue
        except Exception:  # noqa: BLE001 - una pagina che non si disegna non ferma le altre
            logging.getLogger("searchjob").warning("Pagina %s del PDF non disegnata", index + 1)
            parts.append(text)
            continue
        parts.append(ocr_text if len(ocr_text.strip()) >= len(text) else text)
        confidences.append(conf)
    joined = "\n\n".join(p for p in parts if p).strip()
    if not joined and missing_ocr:
        raise ocr.OcrUnavailable("Tesseract non installato")
    method = "testo" if not confidences else ("ocr" if text_pages == 0 else "testo+ocr")
    conf_mean = round(sum(confidences) / len(confidences), 1) if confidences else None
    return joined, conf_mean, method
