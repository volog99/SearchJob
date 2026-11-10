"""Pagine scansionate dei PDF rilette dall'AI locale con visione (lavori rimandati R1): mai il cloud."""

import io

import pytest
from pypdf import PdfReader, PdfWriter
from sqlmodel import Session

from searchjob.documents import ingest, ocr
from searchjob.documents.ingest import ingest_upload, run_extract
from searchjob.documents.models import Document
from searchjob.documents.readers import pdf
from searchjob.profiles.models import Profile
from tests.documents.test_ingest import profile  # noqa: F401  (fixture condivisa)
from tests.documents.test_vision import _local, fakes  # noqa: F401  (fixture condivisa)
from tests.utils.docs import make_pdf


def _pdf(text_pages: int, blank_pages: int) -> bytes:
    writer = PdfWriter()
    for _ in range(text_pages):
        writer.add_page(PdfReader(io.BytesIO(make_pdf(["Marco Bianchi", "Carrellista a Bergamo dal 2022"]))).pages[0])
    for _ in range(blank_pages):
        writer.add_blank_page(width=595, height=842)  # pagina «scansionata»: nessun testo
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def _extract(db: Session, profile: Profile, data: bytes) -> Document:  # noqa: F811
    doc = ingest_upload(db, profile, "scansione.pdf", data)
    run_extract({"document_id": str(doc.id)})
    db.expire_all()
    return db.get(Document, doc.id)  # type: ignore[return-value]


def test_scanned_page_read_by_local_ai_text_page_kept(db: Session, profile: Profile, fakes, monkeypatch) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _local(db)
    monkeypatch.setattr(ocr, "ocr_best", lambda image, psm=3: ("ATT3ST4T0", 92.0))  # anche con OCR sicuro
    doc = _extract(db, profile, _pdf(1, 1))
    assert doc.read_method == "testo+ai_locale" and doc.status == "testo_estratto"
    assert "Carrellista a Bergamo" in (doc.text or "") and "carrelli elevatori" in (doc.text or "")
    assert "ATT3ST4T0" not in (doc.text or "")
    assert len(fakes["locale"].calls) == 1 and fakes["cloud"].calls == []


def test_without_tesseract_scanned_pdf_read_by_local_ai(db: Session, profile: Profile, fakes, monkeypatch) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _local(db)
    monkeypatch.setattr(ocr.shutil, "which", lambda _name: None)
    doc = _extract(db, profile, _pdf(0, 2))
    assert doc.status == "testo_estratto" and doc.read_method == "ai_locale" and len(fakes["locale"].calls) == 2


def test_no_local_model_no_page_rendered(db: Session, profile: Profile, fakes, monkeypatch) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    monkeypatch.setattr(ocr, "ocr_best", lambda image, psm=3: ("Testo OCR della pagina", 70.0))

    def boom(*_a, **_k):  # type: ignore[no-untyped-def]
        raise AssertionError("pagina disegnata senza modello locale")

    monkeypatch.setattr(pdf, "render_page", boom)
    doc = _extract(db, profile, _pdf(1, 1))
    assert doc.read_method == "testo+ocr" and fakes["cloud"].calls == [] and fakes["locale"].calls == []


def test_page_limit_keeps_ocr_for_the_rest(db: Session, profile: Profile, fakes, monkeypatch) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _local(db)
    monkeypatch.setattr(ingest, "MAX_VISION_PAGES", 1)
    monkeypatch.setattr(ocr, "ocr_best", lambda image, psm=3: ("Testo OCR della pagina", 70.0))
    doc = _extract(db, profile, _pdf(0, 2))
    assert len(fakes["locale"].calls) == 1 and "Testo OCR della pagina" in (doc.text or "")
    assert "prime 1 pagine" in (doc.status_message or "")


@pytest.mark.parametrize("pages", [0])
def test_render_page_gives_an_image(pages: int) -> None:
    from PIL import Image

    image = Image.open(io.BytesIO(pdf.render_page(_pdf(0, 1), pages)))
    assert image.width > 1000  # 200 DPI su A4
