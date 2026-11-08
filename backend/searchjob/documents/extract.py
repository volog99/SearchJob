# Lettura DOCX senza dipendenze adattata da AIHawk/src/aihawk/profile.py (read_resume)
"""Estrazione del testo da PDF, DOCX e immagini."""

import io
import re
import zipfile
from pathlib import Path

from pypdf import PdfReader

from searchjob.documents.ocr import ocr_image

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp", ".heic"}


def _pdf_text(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    text = "\n".join((page.extract_text() or "") for page in reader.pages).strip()
    if len(text) >= 20:
        return text
    images = [img.data for page in reader.pages for img in page.images]
    return "\n".join(ocr_image(img) for img in images) if images else text


def _docx_text(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        xml = z.read("word/document.xml").decode("utf-8", errors="ignore")
    xml = re.sub(r"</w:p>", "\n", xml)
    return re.sub(r"<[^>]+>", "", xml).strip()


def extract_text(data: bytes, filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        return _pdf_text(data)
    if ext == ".docx":
        return _docx_text(data)
    if ext in IMAGE_EXT:
        return ocr_image(data)
    if ext in {".txt", ".md"}:
        return data.decode("utf-8", errors="ignore")
    raise ValueError(f"Formato non supportato: {ext or 'sconosciuto'}")
