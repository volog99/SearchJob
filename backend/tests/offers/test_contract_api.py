"""Rotte di «Leggi il contratto» (spec Funzioni prima del collaudo §2.4): proprietà, caricamento senza analisi per la
scheda, conferma nel dubbio, rifiuti, esito salvato."""

import hashlib
import json
import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete

from searchjob.ai import runner
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.applications.models import Application
from searchjob.core import files, tasks
from searchjob.core.config import settings
from searchjob.core.vault import vault
from searchjob.documents.models import Document
from searchjob.jobs.models import Job
from tests.fakes.fake_provider import FakeProvider
from tests.utils.docs import make_pdf

API = settings.API_V1_STR
TEXT = "PROPOSTA DI ASSUNZIONE\nIl periodo di prova è di 8 mesi.\nSede di lavoro: Borgoliveto."
ANSWER = {"clausole": [{"nome": "prova", "trovata": True, "valore": "8 mesi", "numero": 8, "unita": "mesi",
                        "citazione": "Il periodo di prova è di 8 mesi"}]}


@pytest.fixture()
def fake(monkeypatch: pytest.MonkeyPatch, db: Session, tmp_path) -> FakeProvider:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    for table in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    db.commit()
    provider = FakeProvider([json.dumps(ANSWER), json.dumps(ANSWER)])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: provider)
    return provider


def _setup(client: TestClient, h: dict[str, str], db: Session, status: str = "offerta") -> tuple[str, Application]:
    pid = client.post(f"{API}/profiles/", json={"name": f"Contratto {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    job = Job(profile_id=uuid.UUID(pid), source="manuale", data={"title": "Magazziniere"})
    db.add(job)
    db.commit()
    app = Application(profile_id=uuid.UUID(pid), job_id=job.id, status=status)
    db.add(app)
    db.commit()
    return pid, app


def _doc(db: Session, pid: str, text: str = TEXT, **fields: Any) -> Document:
    values: dict[str, Any] = {"original_name": "offerta.pdf", "status": "testo_estratto", "read_method": "testo",
                              "purpose": "contratto", **fields}
    doc = Document(profile_id=uuid.UUID(pid), sha256=hashlib.sha256(uuid.uuid4().bytes).hexdigest(),
                   storage_path="finto", text=text, **values)
    db.add(doc)
    db.commit()
    return doc


def test_upload_read_and_get_back(client: TestClient, normal_user_token_headers: dict[str, str], db: Session,
                                  fake: FakeProvider) -> None:
    h = normal_user_token_headers
    pid, app = _setup(client, h, db)
    url = f"{API}/applications/{app.id}/offer/contract"
    assert client.get(url, headers=h).json() is None  # nessuna lettura ancora: nessun errore
    pdf = make_pdf(TEXT.split("\n"))
    up = client.post(f"{API}/applications/{app.id}/offer/contract/file", headers=h,
                     files=[("file", ("offerta.pdf", pdf, "application/pdf"))])
    assert up.status_code == 200 and up.json()["ready"] is False
    doc_id = up.json()["id"]
    assert client.post(url, json={"document_id": doc_id}, headers=h).status_code == 409  # ancora in lettura
    tasks.run_pending(ignore_schedule=True)
    listed = client.get(f"{url}/documents", headers=h).json()
    assert [(d["id"], d["ready"]) for d in listed] == [(doc_id, True)]
    out = client.post(url, json={"document_id": doc_id}, headers=h)
    assert out.status_code == 200, out.text
    body = out.json()
    prova = next(i for i in body["items"] if i["name"] == "prova")
    assert prova["status"] == "attenzione" and prova["source"] and "CAF" in body["advice"]
    assert client.get(url, headers=h).json()["document_id"] == doc_id
    assert len(fake.calls) == 1  # una sola chiamata AI: il Lettore di documenti non è partito


def test_ownership_status_and_refusals(client: TestClient, normal_user_token_headers: dict[str, str],
                                       superuser_token_headers: dict[str, str], db: Session,
                                       fake: FakeProvider) -> None:
    h, stranger = superuser_token_headers, normal_user_token_headers  # l'amministratore vede tutti i profili
    pid, app = _setup(client, h, db)
    url = f"{API}/applications/{app.id}/offer/contract"
    doc = _doc(db, pid)
    other_pid, _ = _setup(client, stranger, db)
    foreign = _doc(db, other_pid)
    for path in ("", "/documents"):
        assert client.get(url + path, headers=stranger).status_code == 404
    assert client.post(url, json={"document_id": str(doc.id)}, headers=stranger).status_code == 404
    assert client.post(f"{url}/file", headers=stranger, files=[("file", ("x.pdf", b"%PDF", "application/pdf"))]
                       ).status_code == 404
    assert client.post(url, json={"document_id": str(foreign.id)}, headers=h).status_code == 404  # di un altro profilo
    identity = _doc(db, pid, "Carta d'identità", category="identita", purpose=None)
    refused = client.post(url, json={"document_id": str(identity.id)}, headers=h)
    assert refused.status_code == 422 and "identità" in refused.json()["detail"]
    _, sent = _setup(client, h, db, status="inviata")
    assert client.post(f"{API}/applications/{sent.id}/offer/contract", json={"document_id": str(doc.id)},
                       headers=h).status_code == 409
    assert fake.calls == []


def test_document_waiting_in_the_archive_says_why(client: TestClient, normal_user_token_headers: dict[str, str],
                                                  db: Session, fake: FakeProvider) -> None:
    h = normal_user_token_headers
    pid, app = _setup(client, h, db)
    message = "Si legge male e può essere un documento d'identità: per leggerlo con cloud serve la tua conferma"
    _doc(db, pid, None, status="da_confermare", status_message=message)
    _doc(db, pid, "  ")
    listed = client.get(f"{API}/applications/{app.id}/offer/contract/documents", headers=h).json()
    assert sorted((d["ready"], d["note"]) for d in listed) == sorted(
        [(False, message), (False, "Nel documento non c'è testo leggibile")])


def test_doubtful_document_asks_then_reads_with_consent(client: TestClient, normal_user_token_headers: dict[str, str],
                                                        db: Session, fake: FakeProvider) -> None:
    h = normal_user_token_headers
    pid, app = _setup(client, h, db)
    url = f"{API}/applications/{app.id}/offer/contract"
    doc = _doc(db, pid, "il periodo di prova e di 8 mesi", read_method="ocr", ocr_confidence=30.0,
               original_name="foto.jpg")
    asked = client.post(url, json={"document_id": str(doc.id)}, headers=h)
    assert asked.status_code == 409 and asked.json()["ask"] == "identita" and asked.json()["provider"] == "cloud"
    assert fake.calls == []
    assert client.post(url, json={"document_id": str(doc.id), "consent": True}, headers=h).status_code == 200
    assert len(fake.calls) == 1
