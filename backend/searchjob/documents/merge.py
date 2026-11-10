"""Più foto dello stesso documento → un solo PDF, una pagina per foto (spec Fase 11 §A.7)."""

import io

from PIL import ImageOps

from searchjob.documents.ocr import open_image
from searchjob.documents.readers import IMAGE_EXT


def _ext(name: str) -> str:
    return "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""


def images_to_pdf(items: list[tuple[str, bytes]]) -> tuple[str, bytes]:
    """Nome e contenuto del PDF unito, nell'ordine dei file; solo foto e immagini."""
    if not items or any(_ext(name) not in IMAGE_EXT for name, _ in items):
        raise ValueError("per unire le pagine in un PDF servono solo foto o immagini")
    pages = [ImageOps.exif_transpose(open_image(data)).convert("RGB") for _, data in items]
    buf = io.BytesIO()
    pages[0].save(buf, format="PDF", save_all=True, append_images=pages[1:], resolution=150)
    return items[0][0].rsplit(".", 1)[0] + "_pagine.pdf", buf.getvalue()
