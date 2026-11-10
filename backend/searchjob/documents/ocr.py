"""OCR locale con Tesseract (facoltativo: se manca, il documento resta da verificare).

Spec Fase 11 §A.4: immagine raddrizzata (OSD), due versioni preparate (`preprocess.variants`), parametri per
l'italiano (`--oem 1 --dpi 300`, `--psm` secondo il tipo), si tiene il testo con la confidenza media più alta.
"""

import io
import shutil
from typing import Any

from PIL import Image

PSM_PAGE, PSM_COLUMNS, PSM_SPARSE = 3, 4, 11  # pagina intera, colonne (cedolini, estratti), tessere
LANG = "ita+eng"


class OcrUnavailable(Exception):
    pass


def tesseract_available() -> bool:
    return shutil.which("tesseract") is not None


def open_image(data: bytes) -> Image.Image:
    """Apre anche le foto HEIC del telefono (pi-heif, solo lettura)."""
    try:
        import pi_heif

        pi_heif.register_heif_opener()
    except ImportError:  # pragma: no cover - dipendenza presente nell'installazione normale
        pass
    return Image.open(io.BytesIO(data))


def _rotate_upright(image: Image.Image) -> Image.Image:
    """Raddrizza le foto girate di 90/180/270 gradi con il rilevamento dell'orientamento di Tesseract."""
    import pytesseract

    try:
        osd: dict[str, Any] = pytesseract.image_to_osd(image, config="--psm 0",
                                                       output_type=pytesseract.Output.DICT)
    except Exception:  # noqa: BLE001 - poco testo o modello OSD mancante: si lascia com'è
        return image
    angle = int(osd.get("rotate") or 0)
    return image.rotate(-angle, expand=True) if angle and float(osd.get("orientation_conf") or 0) > 2 else image


def _ocr_variant(image: Any, psm: int) -> tuple[str, float]:
    import pytesseract

    data = pytesseract.image_to_data(image, lang=LANG, output_type=pytesseract.Output.DICT,
                                     config=f"--oem 1 --psm {psm} --dpi 300 -c preserve_interword_spaces=1")
    lines: dict[tuple[int, int, int], list[str]] = {}
    confs: list[float] = []
    for i, word in enumerate(data["text"]):
        if not str(word).strip():
            continue
        lines.setdefault((data["block_num"][i], data["par_num"][i], data["line_num"][i]), []).append(str(word))
        conf = float(data["conf"][i])
        if conf >= 0:
            confs.append(conf)
    text = "\n".join(" ".join(words) for words in lines.values())
    return text, round(sum(confs) / len(confs), 1) if confs else 0.0


def ocr_best(image: Image.Image, psm: int = PSM_PAGE) -> tuple[str, float]:
    """Testo e confidenza media (0–100) della versione letta meglio."""
    if not tesseract_available():
        raise OcrUnavailable("Tesseract non installato")
    from searchjob.documents import preprocess

    upright = _rotate_upright(image)
    results = [_ocr_variant(variant, psm) for variant in preprocess.variants(upright)]
    return max(results, key=lambda r: r[1])


def ocr_image(data: bytes) -> str:
    """Compatibilità: solo il testo di un'immagine (usato dal controllo dei documenti d'identità)."""
    return ocr_best(open_image(data))[0]
