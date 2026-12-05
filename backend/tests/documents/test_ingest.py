import pytest
from sqlmodel import Session, delete, select

from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.core import files, tasks
from searchjob.core.vault import vault
from searchjob.documents import ocr
from searchjob.documents.extract import extract_text
from searchjob.documents.ingest import (
    VAULT_WAIT,
    ingest_upload,
    resume_after_unlock,
    run_extract,
)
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
    """Senza AI configurata. Con un provider in cloud (lasciato nel database da un altro file dello stesso processo)
    la foto vuota è «nel dubbio» e va, giustamente, in «da confermare» (spec Provider AI liberi §5.3)."""
    for table in (AiCall, RoleSetting, ProviderConnection):  # il database è condiviso da tutta la sessione
        db.exec(delete(table))  # type: ignore[call-overload]
    db.commit()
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


def test_locked_vault_waits_then_resumes_on_unlock(db: Session, profile: Profile) -> None:
    """Dopo un riavvio la cassaforte è chiusa: il documento aspetta (niente «File non leggibile») e riparte."""
    doc = ingest_upload(db, profile, "cv.pdf", make_pdf(["Carrellista Verona"]))
    vault.lock()
    tasks.run_pending(ignore_schedule=True)
    db.refresh(doc)
    assert doc.status != "errore" and doc.phase == VAULT_WAIT
    assert "Sblocca la cassaforte e riprova" in (doc.status_message or "")
    assert "VaultLocked" not in (doc.status_message or "")
    vault.unlock("password-test")
    assert resume_after_unlock(db) == 1
    tasks.run_pending(ignore_schedule=True)
    db.refresh(doc)
    assert "Carrellista Verona" in (doc.text or "") and doc.phase != VAULT_WAIT


def test_old_vault_error_is_retried_on_unlock(db: Session, profile: Profile) -> None:
    doc = ingest_upload(db, profile, "cv.pdf", make_pdf(["Magazziniere"]))
    tasks.run_pending(ignore_schedule=True)
    doc.status, doc.status_message = "errore", "File non leggibile (VaultLocked): se è protetto da password…"
    db.add(doc)
    db.commit()
    assert resume_after_unlock(db) == 1
    db.refresh(doc)
    assert doc.status == "caricato" and doc.status_message is None


def test_job_attachment_is_read_but_never_analyzed_for_the_profile(db: Session, profile: Profile,
                                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    """Un allegato di un annuncio (spec JS e formati §6) non è un documento dell'utente: niente analisi per il profilo,
    che ne farebbe proposte di dati personali presi dal bando."""
    from searchjob.jobs.models import Job
    from searchjob.profiles import proposals  # noqa: F401  (registra document.analyze)

    job = Job(profile_id=profile.id, url="https://ente-finto.it/bando", data={"title": "Magazziniere"})
    db.add(job)
    db.commit()
    submitted: list[str] = []
    real_submit = tasks.submit
    monkeypatch.setattr(tasks, "submit", lambda kind, payload, **kw: (submitted.append(kind),
                                                                       real_submit(kind, payload, **kw))[1])
    doc = ingest_upload(db, profile, "bando.pdf", make_pdf(["Requisiti: patente B"]), category="annuncio",
                        job_id=job.id)
    assert (doc.category, doc.job_id) == ("annuncio", job.id)
    tasks.run_pending(ignore_schedule=True)
    db.refresh(doc)
    assert "patente B" in (doc.text or "") and doc.status == "testo_estratto"
    assert (doc.phase, doc.progress) == ("fatto", 100)
    assert "document.analyze" not in submitted


def test_same_file_already_in_the_archive_gets_the_job_link(db: Session, profile: Profile) -> None:
    from searchjob.jobs.models import Job

    job = Job(profile_id=profile.id, url="https://ente-finto.it/bando-2")
    db.add(job)
    db.commit()
    data = make_pdf(["Bando caricato a mano"])
    mine = ingest_upload(db, profile, "bando.pdf", data)
    again = ingest_upload(db, profile, "bando.pdf", data, category="annuncio", job_id=job.id)
    assert again.id == mine.id and again.job_id == job.id
    assert again.category != "annuncio"  # la categoria scelta prima resta


def test_identity_document_is_never_linked_to_a_job(db: Session, profile: Profile) -> None:
    from searchjob.jobs.models import Job

    job = Job(profile_id=profile.id, url="https://ente-finto.it/bando-3")
    db.add(job)
    db.commit()
    data = make_pdf(["Documento finto"])
    mine = ingest_upload(db, profile, "documento.pdf", data)
    mine.category = "identita"
    db.add(mine)
    db.commit()
    again = ingest_upload(db, profile, "allegato.pdf", data, category="annuncio", job_id=job.id)
    assert again.id == mine.id and again.job_id is None
