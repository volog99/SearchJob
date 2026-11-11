"""Lettura dei documenti in ogni formato (spec Fase 11 §A): PDF pagina per pagina, TIFF su più pagine, ODT, RTF,
HTML, EML con allegati, ZIP con i limiti di sicurezza. L'OCR vero non c'è nei test: si usa un OCR finto."""

import io
import zipfile
from email.message import EmailMessage

import pytest
from PIL import Image
from pypdf import PdfReader, PdfWriter

from searchjob.documents import ocr, readers
from searchjob.documents.readers import Extraction, read
from tests.utils.docs import make_pdf


@pytest.fixture()
def fake_ocr(monkeypatch: pytest.MonkeyPatch) -> list[tuple[int, int]]:
    seen: list[tuple[int, int]] = []

    def fake(image: Image.Image, psm: int = 3) -> tuple[str, float]:
        seen.append(image.size)
        return f"TESTO OCR {len(seen)}", 88.0

    monkeypatch.setattr(ocr, "ocr_best", fake)
    return seen


def _pdf_with_blank_second_page() -> bytes:
    writer = PdfWriter()
    for page in PdfReader(io.BytesIO(make_pdf(["Marco Bianchi", "Carrellista a Bergamo dal 2022"]))).pages:
        writer.add_page(page)
    writer.add_blank_page(width=595, height=842)  # pagina «scansionata»: nessun testo
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def test_mixed_pdf_reads_text_and_ocrs_only_the_scanned_page(fake_ocr: list) -> None:
    result = read(_pdf_with_blank_second_page(), "misto.pdf")
    assert result.text.index("Carrellista") < result.text.index("TESTO OCR 1")  # l'ordine delle pagine resta
    assert len(fake_ocr) == 1 and result.method == "testo+ocr" and result.confidence == 88.0


def test_pdf_protected_only_by_owner_password_opens() -> None:
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(make_pdf(["Attestato sicurezza lavoratori"]))))
    writer.encrypt(user_password="", owner_password="proprietario")
    out = io.BytesIO()
    writer.write(out)
    assert "Attestato" in read(out.getvalue(), "protetto.pdf").text


def test_pdf_with_opening_password_explains_what_to_do() -> None:
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(make_pdf(["segreto"]))))
    writer.encrypt(user_password="apri", owner_password="apri")
    out = io.BytesIO()
    writer.write(out)
    with pytest.raises(ValueError, match="password"):
        read(out.getvalue(), "chiuso.pdf")


def test_multipage_tiff_reads_every_page(fake_ocr: list) -> None:
    buf = io.BytesIO()
    pages = [Image.new("RGB", (400, 300), "white"), Image.new("RGB", (300, 400), "white")]
    pages[0].save(buf, format="TIFF", save_all=True, append_images=pages[1:])
    result = read(buf.getvalue(), "scansione.tiff")
    assert len(fake_ocr) == 2 and "TESTO OCR 2" in result.text


def test_odt_rtf_and_html() -> None:
    odt = io.BytesIO()
    with zipfile.ZipFile(odt, "w") as z:
        z.writestr("mimetype", "application/vnd.oasis.opendocument.text")
        z.writestr("content.xml", "<office:document-content><text:p>Patente C con CQC</text:p>"
                                  "<text:p>Muletto</text:p></office:document-content>")
    assert read(odt.getvalue(), "cv.odt").text.split("\n") == ["Patente C con CQC", "Muletto"]
    rtf = rb"{\rtf1\ansi Magazziniere esperto\par Bergamo}"
    assert "Magazziniere esperto" in read(rtf, "cv.rtf").text
    html = b"<html><head><style>p{}</style></head><body><h1>CV</h1><p>Carrellista</p></body></html>"
    assert read(html, "cv.html").text.split() == ["CV", "Carrellista"]


def test_email_body_and_attachments_become_separate_documents() -> None:
    msg = EmailMessage()
    msg["Subject"] = "Attestato del corso"
    msg.set_content("In allegato l'attestato del corso carrelli.")
    msg.add_attachment(make_pdf(["Attestato carrelli elevatori"]), maintype="application", subtype="pdf",
                       filename="attestato.pdf")
    result = read(msg.as_bytes(), "posta.eml")
    assert "attestato del corso" in result.text.lower()
    assert [name for name, _ in result.children] == ["attestato.pdf"]


def test_zip_children_and_safety_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    ok = io.BytesIO()
    with zipfile.ZipFile(ok, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("cv.pdf", make_pdf(["CV"]))
        z.writestr("__MACOSX/._cv.pdf", b"x")  # file di servizio: ignorato
        z.writestr("cartella/", b"")
    result = read(ok.getvalue(), "documenti.zip")
    assert [name for name, _ in result.children] == ["cv.pdf"] and result.text == ""
    bomb = io.BytesIO()
    with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("zeri.txt", b"0" * 5_000_000)  # rapporto di compressione sospetto
    with pytest.raises(ValueError, match="sospett"):
        read(bomb.getvalue(), "bomba.zip")
    monkeypatch.setattr(readers.containers, "MAX_FILES", 2)
    many = io.BytesIO()
    with zipfile.ZipFile(many, "w") as z:
        for i in range(3):
            z.writestr(f"f{i}.txt", "x")
    with pytest.raises(ValueError, match="troppi"):
        read(many.getvalue(), "tanti.zip")


def test_doc_without_libreoffice_says_how_to_fix(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(readers.office.shutil, "which", lambda name: None)
    with pytest.raises(ValueError, match="DOCX o PDF"):
        read(b"\xd0\xcf\x11\xe0vecchio word", "cv.doc")


def test_unknown_format_is_explained() -> None:
    with pytest.raises(ValueError, match="Formato non supportato"):
        read(b"x", "foto.psd")


def test_extraction_defaults() -> None:
    assert Extraction(text="x").children == [] and Extraction(text="x").method == "testo"


def test_office_zip_bomb_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """DOCX e ODT con un testo interno enorme non si decomprimono in memoria (analisi S16)."""
    from searchjob.documents.readers import office

    monkeypatch.setattr(office, "MAX_XML", 1000)
    for inner, name in (("word/document.xml", "bomba.docx"), ("content.xml", "bomba.odt")):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(inner, "<w:p>" + "A" * 5000 + "</w:p>")
        with pytest.raises(ValueError, match="troppo grande"):
            read(buf.getvalue(), name)
