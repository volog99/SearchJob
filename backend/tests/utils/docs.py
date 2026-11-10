"""Generatori di documenti finti per i test (nessun dato reale)."""

import io

from docx import Document as DocxDocument
from PIL import Image


def make_pdf(lines: list[str]) -> bytes:
    """PDF minimale con testo estraibile (Helvetica)."""
    text_ops = "BT /F1 12 Tf 50 750 Td " + " ".join(
        f"({line.replace('(', '').replace(')', '')}) Tj 0 -16 Td" for line in lines) + " ET"
    return _pdf(text_ops)


def make_pdf_at(items: list[tuple[float, float, str]], size: float = 11) -> bytes:
    """PDF con testi in posizioni date (x, y in punti): per provare colonne e ordine di lettura."""
    text_ops = " ".join(f"BT /F1 {size} Tf 1 0 0 1 {x} {y} Tm ({t.replace('(', '').replace(')', '')}) Tj ET"
                        for x, y, t in items)
    return _pdf(text_ops)


def _pdf(text_ops: str) -> bytes:
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
        "/Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(text_ops)} >>\nstream\n{text_ops}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    out, offsets = io.BytesIO(), []
    out.write(b"%PDF-1.4\n")
    for i, obj in enumerate(objects, 1):
        offsets.append(out.tell())
        out.write(f"{i} 0 obj\n{obj}\nendobj\n".encode("cp1252"))
    xref = out.tell()
    out.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for off in offsets:
        out.write(f"{off:010d} 00000 n \n".encode())
    out.write(f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
    return out.getvalue()


def make_docx(paragraphs: list[str]) -> bytes:
    doc = DocxDocument()
    for p in paragraphs:
        doc.add_paragraph(p)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def make_png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (60, 40), "white").save(buf, format="PNG")
    return buf.getvalue()
