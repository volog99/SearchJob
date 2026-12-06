"""Lettura animata (F36): dove sta ogni parola su una pagina, per mostrare cosa si è letto e da dove.

Tutto resta sul PC: le posizioni si calcolano al momento da file già cifrato nell'archivio, non si salvano e non
vanno mai a un'AI. PDF con testo: parole del file; foto e scansioni: OCR locale (se Tesseract manca, la pagina si
vede senza parole). Coordinate normalizzate (0–1) rispetto alla pagina.
"""

import io
import re
from typing import Any, Literal

from pydantic import BaseModel

from searchjob.documents import ocr
from searchjob.documents.readers import IMAGE_EXT
from searchjob.documents.readers import pdf as readers_pdf

MIN_TEXT_WORDS = 3  # sotto questo una pagina PDF si legge come scansione
MAX_SIDE = 2000  # lato lungo massimo dell'immagine servita


class NoLayout(ValueError):
    """Formato senza pagine da mostrare (testo, DOCX…) oppure OCR non disponibile."""


class NoSuchPage(LookupError):
    pass


class Unreadable(ValueError):
    """Il file non si apre (PDF rovinato o protetto da password, immagine non valida): errore chiaro, non un 500."""

    def __init__(self) -> None:
        super().__init__("Questo file non si può mostrare: è rovinato o protetto da password")


class Word(BaseModel):
    t: str
    x: float
    y: float
    w: float
    h: float


class ReadingPage(BaseModel):
    page: int
    pages: int
    method: Literal["testo", "ocr", "nessuna"]
    words: list[Word]


class FoundField(BaseModel):
    label: str
    value: str
    words: list[int]  # indici in `ReadingPage.words`
    section: str = ""  # sezione della scheda (work, attestati…): la finestra mette il dato nella sua colonna


class UnplacedField(BaseModel):
    """Dato letto ma non riportato su questa pagina (altra pagina, o letto male): da verificare."""

    label: str
    value: str
    section: str = ""


def _ext(filename: str) -> str:
    return "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def _norm(token: str) -> str:
    return re.sub(r"^[\W_]+|[\W_]+$", "", token.lower())


def _word(t: str, left: float, top: float, width: float, height: float, size: tuple[float, float]) -> Word:
    sw, sh = size
    return Word(t=t, x=round(left / sw, 4), y=round(top / sh, 4), w=round(width / sw, 4), h=round(height / sh, 4))


def _ocr_words(image: Any) -> list[tuple[str, float, float, float, float]]:
    """(testo, sinistra, alto, larghezza, altezza) in pixel, dall'OCR locale."""
    if not ocr.tesseract_available():
        raise NoLayout("Tesseract non installato")
    import pytesseract

    data = pytesseract.image_to_data(image, lang=ocr.LANG, output_type=pytesseract.Output.DICT,
                                     config=f"--oem 1 --psm {ocr.PSM_PAGE}")
    return [(str(t), data["left"][i], data["top"][i], data["width"][i], data["height"][i])
            for i, t in enumerate(data["text"]) if str(t).strip() and float(data["conf"][i]) >= 0]


def _upright(data: bytes, filename: str, index: int) -> Any:
    ext = _ext(filename)
    try:
        if ext == ".pdf":
            from PIL import Image

            _check_page(_pdf_pages(data), index)
            return Image.open(io.BytesIO(readers_pdf.render_page(data, index))).convert("RGB")
        if ext in IMAGE_EXT:
            if index != 0:
                raise NoSuchPage("Questo file ha una sola pagina")
            image = ocr.open_image(data).convert("RGB")
            return ocr._rotate_upright(image) if ocr.tesseract_available() else image  # noqa: SLF001
    except (NoSuchPage, NoLayout):
        raise
    except Exception as exc:  # noqa: BLE001 - file rovinato o con password: l'utente lo vede, il server non cade
        raise Unreadable from exc
    raise NoLayout("Di questo formato non si mostrano le pagine")


def _check_page(pages: int, index: int) -> None:
    if not 0 <= index < pages:
        raise NoSuchPage(f"Il documento ha {pages} pagine")


def _pdf_pages(data: bytes) -> int:
    import pypdfium2 as pdfium

    document = pdfium.PdfDocument(data, password="")
    try:
        return len(document)
    finally:
        document.close()


def _pdf_words(data: bytes, index: int) -> tuple[int, list[Word]]:
    import pdfplumber

    try:
        with pdfplumber.open(io.BytesIO(data), password="") as doc:
            pages = len(doc.pages)
            _check_page(pages, index)
            page = doc.pages[index]
            size = (float(page.width), float(page.height))
            return pages, [_word(str(w["text"]), w["x0"], w["top"], w["x1"] - w["x0"], w["bottom"] - w["top"], size)
                           for w in page.extract_words()]
    except NoSuchPage:
        raise
    except Exception as exc:  # noqa: BLE001
        raise Unreadable from exc


def read_page(data: bytes, filename: str, index: int) -> ReadingPage:
    ext = _ext(filename)
    if ext != ".pdf" and ext not in IMAGE_EXT:
        raise NoLayout("Di questo formato non si mostrano le pagine")
    pages = 1
    if ext == ".pdf":
        pages, words = _pdf_words(data, index)
        if len(words) >= MIN_TEXT_WORDS:
            return ReadingPage(page=index, pages=pages, method="testo", words=words)
    image = _upright(data, filename, index)
    try:
        found = _ocr_words(image)
    except NoLayout:
        return ReadingPage(page=index, pages=pages, method="nessuna", words=[])
    return ReadingPage(page=index, pages=pages, method="ocr",
                       words=[_word(t, left, top, w, h, image.size) for t, left, top, w, h in found])


def page_image(data: bytes, filename: str, index: int) -> bytes:
    """La pagina come JPEG: la stessa su cui sono calcolate le posizioni (foto raddrizzata)."""
    image = _upright(data, filename, index)
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    out = io.BytesIO()
    image.convert("RGB").save(out, format="JPEG", quality=85)
    return out.getvalue()


def _variants(value: str) -> list[str]:
    """Il valore com'è nella scheda e, per le date ISO, com'è scritto di solito nei documenti italiani."""
    m = re.fullmatch(r"(\d{4})-(\d{2})(?:-(\d{2}))?", value.strip())
    if not m:
        return [value]
    year, month, day = m.groups()
    if day:
        return [f"{day}/{month}/{year}", f"{day}.{month}.{year}", f"{day}-{month}-{year}", value]
    return [f"{month}/{year}", f"{month}.{year}", value]


def find_fields(words: list[Word], fields: list[tuple[str, str] | tuple[str, str, str]]) -> list[FoundField]:
    """Per ogni dato letto le parole consecutive della pagina che lo riportano (la prima volta che compare):
    un dato che non si trova non si illumina, mai a occhio."""
    tokens = [_norm(w.t) for w in words]
    found: list[FoundField] = []
    for field in fields:
        section, label, value = field if len(field) == 3 else ("", *field)
        for variant in _variants(str(value)):
            wanted = [t for t in (_norm(t) for t in variant.split()) if t]
            at = next((s for s in range(len(tokens) - len(wanted) + 1)
                       if wanted and tokens[s:s + len(wanted)] == wanted), None)
            if at is not None:
                found.append(FoundField(label=label, value=str(value), section=section,
                                        words=list(range(at, at + len(wanted)))))
                break
    return found
