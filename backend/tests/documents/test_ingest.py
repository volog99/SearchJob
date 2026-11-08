import pytest
from sqlmodel import Session, select

from searchjob.core import files, tasks
from searchjob.core.vault import vault
from searchjob.documents import ocr
from searchjob.documents.extract import extract_text
from searchjob.documents.ingest import ingest_upload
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
