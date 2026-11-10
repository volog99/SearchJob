import pytest
from sqlmodel import Session, select

from searchjob.core import files, tasks
from searchjob.core.vault import vault
from searchjob.documents import ocr
from searchjob.documents.extract import extract_text
from searchjob.documents.ingest import ingest_upload, run_extract
from searchjob.documents.models import Document
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.utils.docs import make_docx, make_pdf, make_png


@pytest.fixture()
def profile(db: Session, tmp_path, monkeypatch) -> Profile:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name="Doc")  # type: ignore[union-attr]
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


def test_pdf_text_extracted() -> None:
    assert "Carrellista" in extract_text(make_pdf(["Marco Bianchi", "Carrellista"]), "cv.pdf")


def test_docx_text_extracted() -> None:
    assert "Magazziniere" in extract_text(make_docx(["Esperienze", "Magazziniere"]), "cv.docx")


def test_same_file_twice_returns_same_document(db: Session, profile: Profile) -> None:
    data = make_pdf(["uguale"])
    a = ingest_upload(db, profile, "cv.pdf", data)
    b = ingest_upload(db, profile, "copia.pdf", data)
    assert a.id == b.id
    assert len(db.exec(select(Document).where(Document.profile_id == profile.id)).all()) == 1


def test_file_stored_encrypted(db: Session, profile: Profile, tmp_path) -> None:  # type: ignore[no-untyped-def]
    doc = ingest_upload(db, profile, "cv.pdf", make_pdf(["SEGRETO-VISIBILE"]))
    assert doc.encrypted and b"SEGRETO-VISIBILE" not in (tmp_path / doc.storage_path).read_bytes()


def test_extract_task_sets_text(db: Session, profile: Profile) -> None:
    doc = ingest_upload(db, profile, "cv.pdf", make_pdf(["Logistica Nord"]))
    tasks.run_pending(ignore_schedule=True)
    db.refresh(doc)
    assert doc.status in {"testo_estratto", "analizzato", "errore"} and "Logistica Nord" in (doc.text or "")


def test_image_without_tesseract_marks_da_verificare(db: Session, profile: Profile, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(ocr.shutil, "which", lambda _name: None)
    doc = ingest_upload(db, profile, "foto.png", make_png())
    tasks.run_pending(ignore_schedule=True)
    db.refresh(doc)
    assert doc.status == "da_verificare" and "Tesseract" in (doc.status_message or "")


def test_zip_becomes_one_document_per_file(db: Session, profile: Profile) -> None:
    import io
    import zipfile

    from searchjob.documents.ingest import ingest_many

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("cv.pdf", make_pdf(["Curriculum"]))
        z.writestr("attestati/muletto.pdf", make_pdf(["Attestato muletto"]))
    docs = ingest_many(db, profile, "documenti.zip", buf.getvalue())
    assert sorted(d.original_name for d in docs) == ["cv.pdf", "muletto.pdf"]  # lo ZIP non resta in archivio


def test_email_is_kept_and_its_attachment_is_a_document(db: Session, profile: Profile) -> None:
    from email.message import EmailMessage

    from searchjob.documents.ingest import ingest_many

    msg = EmailMessage()
    msg["Subject"] = "Contratto"
    msg.set_content("Ecco il contratto firmato.")
    msg.add_attachment(make_pdf(["Contratto di lavoro"]), maintype="application", subtype="pdf",
                       filename="contratto.pdf")
    docs = ingest_many(db, profile, "posta.eml", msg.as_bytes())
    assert [d.original_name for d in docs] == ["posta.eml", "contratto.pdf"]


def test_extract_saves_ocr_confidence_and_method(db: Session, profile: Profile, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(ocr, "ocr_best", lambda image, psm=3: ("Attestato carrelli elevatori", 71.5))
    doc = ingest_upload(db, profile, "attestato.png", make_png())
    run_extract({"document_id": str(doc.id)})
    db.expire_all()
    done = db.get(Document, doc.id)
    assert (done.ocr_confidence, done.read_method) == (71.5, "ocr")  # type: ignore[union-attr]
    assert "carrelli" in (done.text or "")  # type: ignore[union-attr]
