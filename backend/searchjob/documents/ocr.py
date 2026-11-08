"""OCR locale con Tesseract (facoltativo: se manca, il documento resta da verificare)."""

import io
import shutil


class OcrUnavailable(Exception):
    pass


def tesseract_available() -> bool:
    return shutil.which("tesseract") is not None


def ocr_image(data: bytes) -> str:
    if not tesseract_available():
        raise OcrUnavailable("Tesseract non installato")
    import pytesseract
    from PIL import Image, ImageOps

    image = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("L")
    return pytesseract.image_to_string(image, lang="ita+eng")
