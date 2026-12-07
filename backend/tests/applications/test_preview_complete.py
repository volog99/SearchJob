"""Collaudo C0d: l'anteprima di «Candidatura veloce» mostra la candidatura completa (precisazione del capo del
05/12/2026, spec §8.1): ogni allegato con ruolo e tipo, i documenti dell'archivio apribili, e per il modulo web i dati
del profilo che verranno compilati. Solo dati finti."""

import json
import uuid

from sqlmodel import Session, select

from searchjob.applications import preview
from searchjob.applications.forms.fields import preview_values
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.documents.models import Document
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.models import Profile


def _app(db: Session, **profile_fields: object) -> tuple[Profile, Application]:
    owner = db.exec(select(User)).first()
    assert owner is not None
    profile = Profile(owner_id=owner.id, name=f"Anteprima {uuid.uuid4().hex[:12]}", **profile_fields)
    db.add(profile)
    db.flush()
    job = Job(profile_id=profile.id, status="pronto", data={"title": "Carrellista"})
    db.add(job)
    db.flush()
    app = Application(profile_id=profile.id, job_id=job.id, status=preview.KIND)
    db.add(app)
    db.commit()
    return profile, app


def _doc(db: Session, profile: Profile, name: str, mime: str, category: str) -> Document:
    doc = Document(profile_id=profile.id, sha256=uuid.uuid4().hex, original_name=name, archive_name=name,
                   storage_path=f"documenti/{uuid.uuid4().hex}", category=category, mime=mime)
    db.add(doc)
    db.commit()
    return doc


def test_email_files_have_role_type_and_the_archive_document(db: Session) -> None:
    profile, app = _app(db)
    cv = _doc(db, profile, "CV_Marco_Finto.pdf", "application/pdf", "cv")
    card = _doc(db, profile, "Carta_Finta.jpg", "image/jpeg", "identita")
    preview.save(db, app, channel="email", recipient="hr@azienda-finta.example", subject="Candidatura", body="Testo",
                 attachments=["CV_Marco_Finto.pdf", "Carta_Finta.jpg"], cv_document_id=cv.id,
                 identity_document_ids=[card.id], kinds=["cv", "identita"])
    db.commit()
    shown = preview.latest(db, app)
    assert shown is not None
    assert preview.files(db, shown) == [
        preview.PreviewFile("CV_Marco_Finto.pdf", "cv", "application/pdf", cv.id),
        preview.PreviewFile("Carta_Finta.jpg", "identita", "image/jpeg", card.id)]


def test_form_files_without_archive_documents_keep_name_and_type(db: Session) -> None:
    _, app = _app(db)
    preview.save(db, app, channel="form", recipient="https://lavora.azienda-finta.example", subject=None,
                 body="Lettera", attachments=["CV.pdf", "Lettera.pdf"], kinds=["cv", "lettera"])
    db.commit()
    shown = preview.latest(db, app)
    assert shown is not None
    assert preview.files(db, shown) == [preview.PreviewFile("CV.pdf", "cv", "application/pdf", None),
                                        preview.PreviewFile("Lettera.pdf", "lettera", "application/pdf", None)]


def test_the_cited_sentences_travel_with_the_preview_and_survive_an_edit(db: Session) -> None:
    """Spec dell'invio §6.5: i riferimenti del Copywriter restano con l'anteprima; una modifica del capo li tiene,
    `cv.align` li toglie solo alle frasi cambiate. Anteprime vecchie: nessun riferimento."""
    from searchjob.cv import Cited

    _, app = _app(db)
    cited = (Cited("Gentili responsabili,"), Cited("Lavoro come carrellista.", "work[0]"))
    preview.save(db, app, channel="email", recipient="hr@azienda-finta.example", subject="Candidatura",
                 body="Gentili responsabili,\n\nLavoro come carrellista.", attachments=[], cited=cited)
    db.commit()
    shown = preview.latest(db, app)
    assert shown is not None and shown.cited == cited
    assert preview.edit(db, app, "Candidatura", "Testo nuovo.").cited == cited
    rewritten = (Cited("Testo rifatto.", None),)
    assert preview.edit(db, app, "Candidatura", "Testo rifatto.", cited=rewritten).cited == rewritten


def test_preview_saved_before_c0d_still_shows_its_files(db: Session) -> None:
    """Un'anteprima salvata da #130 (senza ruoli) si apre lo stesso: nome e tipo dal nome del file."""
    _, app = _app(db)
    detail = {"channel": "form", "recipient": "https://x.example", "subject": None, "body": "Lettera",
              "attachments": ["CV.pdf"], "cv_document_id": None, "identity_document_ids": []}
    db.add(ApplicationEvent(application_id=app.id, kind=preview.EVENT, detail=json.dumps(detail)))
    db.commit()
    shown = preview.latest(db, app)
    assert shown is not None
    assert preview.files(db, shown) == [preview.PreviewFile("CV.pdf", None, "application/pdf", None)]


def test_form_fields_list_the_profile_data_that_will_be_filled(db: Session) -> None:
    profile, _ = _app(db, sheet={"basics": {"name": "Marco Finto", "location": {"city": "Dalmine"}}},
                      contacts={"email": "marco.finto@example.com", "phone": "+39 000 0000000"})
    assert preview_values(profile) == [("Nome", "Marco"), ("Cognome", "Finto"), ("Email", "marco.finto@example.com"),
                                       ("Telefono", "+390000000000"), ("Città", "Dalmine")]  # numero normalizzato


def test_form_fields_with_an_empty_profile(db: Session) -> None:
    """Nessun campo del profilo è obbligatorio: un profilo vuoto mostra solo i dati che ci sono, senza errori."""
    profile, _ = _app(db, sheet={}, contacts={})
    values = preview_values(profile)
    assert all(label and value for label, value in values)
    assert {label for label, _ in values} <= {"Nome", "Cognome"}  # il nome del profilo, se non c'è quello del CV
