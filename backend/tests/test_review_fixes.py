"""Test di regressione per i problemi trovati dalla revisione finale della Fase 1."""

import json
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.applications import mailer as mailer_mod
from searchjob.applications import quick_apply as qa
from searchjob.applications.models import Application, MailAccount
from searchjob.core import files, tasks
from searchjob.core.config import settings
from searchjob.core.vault import vault
from searchjob.cv.fidelity import check_fidelity
from searchjob.documents.ingest import ingest_upload
from searchjob.documents.models import Document
from searchjob.jobs.models import Job, JobMatch
from searchjob.models import User
from searchjob.privacy.pseudonymize import PiiMap, pseudonymize
from searchjob.profiles.models import Profile
from searchjob.profiles.sheet import Sheet, split_name
from tests.applications.clicks import apply_and_send
from tests.fakes.fake_mailer import FakeMailer
from tests.fakes.fake_provider import FakeProvider
from tests.utils.docs import make_pdf

API = settings.API_V1_STR


# 1 — dati personali al primo caricamento, senza valori noti
def test_unknown_name_and_written_birth_date_masked_without_known() -> None:
    text = "MARIO ROSSI\nCarrellista\nNato a Bergamo il 3 marzo 1990\nTel 333 1234567\nIl sottoscritto Mario Rossi dichiara"
    out = pseudonymize(text, PiiMap(), {})
    assert "MARIO" not in out and "Mario Rossi" not in out and "3 marzo 1990" not in out
    assert "Carrellista" in out and "Bergamo" in out


def test_profile_name_used_as_known_and_filename_not_sent(db: Session, tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    db.exec(__import__("sqlmodel").delete(tasks.Task))  # type: ignore[call-overload]
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name="Lucia Verdi")  # type: ignore[union-attr]
    db.add_all([profile, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    fake = FakeProvider([json.dumps({"doc_type": "CV", "category": "lavoro", "patches": []})] * 3)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    ingest_upload(db, profile, "CV_Lucia_Verdi.pdf", make_pdf(["Esperienze di Lucia Verdi in magazzino"]))
    tasks.run_pending(ignore_schedule=True)
    tasks.run_pending(ignore_schedule=True)
    sent = json.dumps(fake.calls, ensure_ascii=False)
    assert fake.calls and "Lucia" not in sent and "Verdi" not in sent


# 7 — particelle dei cognomi
def test_surname_particles_not_masked_alone() -> None:
    assert split_name("Maria La Rosa") == ("Maria", "La Rosa")
    known = {"nome_completo": "Maria La Rosa", "nome": "Maria", "cognome": "La Rosa"}
    out = pseudonymize("Maria La Rosa ha lavorato con la squadra di La Rosa", PiiMap(), known)
    assert " la squadra" in out and "Rosa" not in out


# 2 — patente con la maiuscola
def test_fidelity_catches_capitalized_patente() -> None:
    master = Sheet.model_validate({"patenti": [{"categorie": ["B"]}]})
    assert check_fidelity(master, "Possiedo la Patente CE e la Patente C.")
    assert check_fidelity(master, "Ho la Patente B.") == []


@pytest.fixture()
def apply_env(db: Session, tmp_path, monkeypatch):  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    db.exec(__import__("sqlmodel").delete(MailAccount))  # type: ignore[call-overload]
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name="Marco Bianchi", contacts={"email": "m@mail.it"},  # type: ignore[union-attr]
                      sheet={"basics": {"name": "Marco Bianchi"}, "patenti": [{"categorie": ["B"]}]})
    db.add_all([profile, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    job = Job(profile_id=profile.id, status="pronto", raw_text="Cercasi carrellista",
              data={"title": "Carrellista", "company": "X", "apply_channel": "email", "apply_email": "hr@x.it"})
    db.add(job)
    db.flush()
    db.add(JobMatch(job_id=job.id, profile_id=profile.id, score=80, scam_flags=["Annuncio anonimo"]))
    db.commit()
    tailor = {"label": "Carrellista", "summary": "Carrellista.", "skills_order": [], "highlights": {}}
    letter = {"paragraphs": ["Gentili responsabili,", "sono un carrellista."]}
    fake = FakeProvider([json.dumps(tailor), json.dumps(letter)] * 5)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    mail = FakeMailer()
    monkeypatch.setattr(mailer_mod, "mailer", mail)
    monkeypatch.setattr(qa, "link_checker", lambda url: True)
    return {"db": db, "profile": profile, "job": job, "mail": mail, "owner": owner}


def _account(db: Session, owner_id: uuid.UUID, address: str = "m@mail.it") -> None:
    db.add(MailAccount(address=address, smtp_host="smtp", owner_id=owner_id))
    db.commit()
    vault.put_secret(f"smtp:{address}", "pw")


# 3 — conferma mentre un invio è in corso
def test_confirm_while_in_progress_does_not_send(apply_env) -> None:  # type: ignore[no-untyped-def]
    db = apply_env["db"]
    _account(db, apply_env["owner"].id)
    app = qa.quick_apply(db, apply_env["profile"], apply_env["job"].id)
    assert app.status == "serve_intervento"
    app.status = "preparazione"
    db.add(app)
    db.commit()
    again = qa.quick_apply(db, apply_env["profile"], apply_env["job"].id, accept_risk=True)
    assert again.status == "preparazione" and apply_env["mail"].sent == []


# 4 — riprova dopo aver risolto la causa; errori imprevisti non bloccano
def test_retry_after_fixing_cause(apply_env) -> None:  # type: ignore[no-untyped-def]
    db = apply_env["db"]
    first = qa.quick_apply(db, apply_env["profile"], apply_env["job"].id, accept_risk=True)
    assert "account email" in (first.reason or "")
    _account(db, apply_env["owner"].id)
    second = apply_and_send(db, apply_env["profile"], apply_env["job"].id, accept_risk=True)
    assert second.status == "inviata" and second.id == first.id


def test_unexpected_error_becomes_serve_intervento(apply_env, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    db = apply_env["db"]
    _account(db, apply_env["owner"].id)

    def boom(*_a, **_k):  # type: ignore[no-untyped-def]
        raise RuntimeError("Chromium non trovato")

    monkeypatch.setattr(qa, "save_cv", boom)  # PDF del CV (cv.service)
    app = qa.quick_apply(db, apply_env["profile"], apply_env["job"].id, accept_risk=True)
    assert app.status == "serve_intervento" and "Chromium" in (app.reason or "")


# 5 — account email per utente
def test_mail_account_of_other_user_never_used(apply_env, db: Session) -> None:  # type: ignore[no-untyped-def]
    other = User(email=f"altro-{uuid.uuid4().hex[:12]}@x.it", hashed_password="x")
    db.add(other)
    db.commit()
    _account(db, other.id, "altro@mail.it")
    app = qa.quick_apply(db, apply_env["profile"], apply_env["job"].id, accept_risk=True)
    assert "account email" in (app.reason or "") and apply_env["mail"].sent == []


# 6 — documenti illeggibili e nuova analisi
def test_corrupt_pdf_sets_error_with_message(db: Session, tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name="Doc")  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    doc = ingest_upload(db, profile, "rotto.pdf", b"%PDF-1.4 non e un pdf valido")
    tasks.run_pending(ignore_schedule=True)
    db.refresh(doc)
    assert doc.status == "errore" and doc.status_message


def test_reanalyze_endpoint_requeues(client: TestClient, normal_user_token_headers: dict[str, str], tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    h = normal_user_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Rianalisi {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    doc = client.post(f"{API}/profiles/{pid}/documents", headers=h,
                      files=[("files", ("cv.pdf", make_pdf(["testo"]), "application/pdf"))]).json()[0]
    r = client.post(f"{API}/documents/{doc['id']}/analyze", headers=h)
    assert r.status_code == 200 and r.json()["status"] == "queued"


# 8 — testo dei documenti d'identità non conservato in chiaro
def test_identity_text_not_stored(db: Session, tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name="Id")  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    doc = ingest_upload(db, profile, "ci.pdf", make_pdf(["CARTA D'IDENTITA'", "Numero CA12345AB"]))
    tasks.run_pending(ignore_schedule=True)
    tasks.run_pending(ignore_schedule=True)
    db.refresh(doc)
    assert doc.category == "identita" and doc.text is None


# 9 — download con nome non Latin-1
def test_download_unicode_filename(client: TestClient, normal_user_token_headers: dict[str, str], tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    h = normal_user_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Uni {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    doc = client.post(f"{API}/profiles/{pid}/documents", headers=h,
                      files=[("files", ("CV – Rossi.pdf", make_pdf(["x"]), "application/pdf"))]).json()[0]
    r = client.get(f"{API}/documents/{doc['id']}/download", headers=h)
    assert r.status_code == 200 and "filename*=UTF-8''" in r.headers["content-disposition"]
    assert isinstance(db_doc := doc, dict) and db_doc["original_name"] == "CV – Rossi.pdf"
    assert Document  # tabella importata
    assert Application  # tabella importata


def test_company_heading_not_masked_as_name() -> None:
    out = pseudonymize("Logistica Nord Srl\nBusta paga di novembre", PiiMap(), {})
    assert "Logistica Nord Srl" in out
