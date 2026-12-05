"""Lotto di caricamento e riepilogo «Dati trovati» (spec Fase 11 §C), più foto unite in un PDF (§A.7)."""

import io
import uuid
import zipfile

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlmodel import Session, delete

from searchjob.core import files, tasks
from searchjob.core.config import settings
from searchjob.core.vault import vault
from searchjob.documents.models import Document
from searchjob.profiles.proposals import Proposal
from tests.utils.docs import make_pdf, make_png

API = settings.API_V1_STR


@pytest.fixture()
def pid(client: TestClient, normal_user_token_headers: dict[str, str], tmp_path, monkeypatch, db: Session) -> str:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    db.exec(delete(tasks.Task))  # type: ignore[call-overload]
    db.commit()
    return client.post(f"{API}/profiles/", json={"name": f"Lotto {uuid.uuid4().hex[:12]}"}, headers=normal_user_token_headers).json()["id"]


def _upload(client: TestClient, h: dict[str, str], pid: str, batch: str, *items: tuple[str, bytes], **query: str):  # type: ignore[no-untyped-def]
    return client.post(f"{API}/profiles/{pid}/documents", headers=h, params={"batch": batch, **query},
                       files=[("files", (name, data, "application/octet-stream")) for name, data in items])


def test_summary_waits_for_analysis_then_lists_documents_and_data(client: TestClient, normal_user_token_headers, pid, db) -> None:  # type: ignore[no-untyped-def]
    h, batch = normal_user_token_headers, str(uuid.uuid4())
    [doc] = _upload(client, h, pid, batch, ("cv.pdf", make_pdf(["Marco Bianchi", "Carrellista"]))).json()
    summary = client.get(f"{API}/profiles/{pid}/uploads/{batch}", headers=h).json()
    assert summary["done"] is False and [d["id"] for d in summary["documents"]] == [doc["id"]]
    db.add(Proposal(profile_id=uuid.UUID(pid), document_id=uuid.UUID(doc["id"]), status="automatica",
                    patch={"op": "add", "path": "skills", "value": {"name": "WMS"}}))
    db.commit()
    tasks.run_pending(ignore_schedule=True)
    tasks.run_pending(ignore_schedule=True)
    summary = client.get(f"{API}/profiles/{pid}/uploads/{batch}", headers=h).json()
    [found] = summary["documents"]
    assert summary["done"] is True and found["status"] in {"analizzato", "da_verificare"}
    assert [(p["status"], p["patch"]["path"]) for p in found["proposals"]] == [("automatica", "skills")]
    assert client.get(f"{API}/profiles/{pid}/uploads/latest", headers=h).json() == {"batch": batch}


def test_a_document_waiting_for_consent_ends_the_wait(client: TestClient, normal_user_token_headers, pid, db) -> None:  # type: ignore[no-untyped-def]
    """«Da confermare» (Provider AI liberi §5.3) è un punto d'arrivo: la finestra «Dati trovati» non aspetta per sempre."""
    h, batch = normal_user_token_headers, str(uuid.uuid4())
    [doc] = _upload(client, h, pid, batch, ("ci.pdf", make_pdf(["documento"]))).json()
    row = db.get(Document, uuid.UUID(doc["id"]))
    row.status = "da_confermare"  # type: ignore[union-attr]
    db.commit()
    assert client.get(f"{API}/profiles/{pid}/uploads/{batch}", headers=h).json()["done"] is True


def test_zip_children_belong_to_the_batch(client: TestClient, normal_user_token_headers, pid) -> None:  # type: ignore[no-untyped-def]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("a.pdf", make_pdf(["Uno"]))
        z.writestr("b.pdf", make_pdf(["Due"]))
    batch = str(uuid.uuid4())
    _upload(client, normal_user_token_headers, pid, batch, ("docs.zip", buf.getvalue()))
    summary = client.get(f"{API}/profiles/{pid}/uploads/{batch}", headers=normal_user_token_headers).json()
    assert sorted(d["original_name"] for d in summary["documents"]) == ["a.pdf", "b.pdf"]


def test_photos_merged_into_one_pdf(client: TestClient, normal_user_token_headers, pid, db) -> None:  # type: ignore[no-untyped-def]
    batch = str(uuid.uuid4())
    out = _upload(client, normal_user_token_headers, pid, batch, ("pag1.png", make_png()), ("pag2.jpg", make_png()),
                  merge_images="true").json()
    assert len(out) == 1 and out[0]["original_name"] == "pag1_pagine.pdf"
    stored = db.get(Document, uuid.UUID(out[0]["id"]))
    assert len(PdfReader(io.BytesIO(files.read_file(stored.storage_path))).pages) == 2  # type: ignore[union-attr]


def test_merge_with_a_non_image_is_refused(client: TestClient, normal_user_token_headers, pid) -> None:  # type: ignore[no-untyped-def]
    r = _upload(client, normal_user_token_headers, pid, str(uuid.uuid4()), ("pag1.png", make_png()),
                ("cv.pdf", make_pdf(["x"])), merge_images="true")
    assert r.status_code == 422 and "foto" in r.json()["detail"]


def test_other_users_batch_is_hidden(client: TestClient, normal_user_token_headers, superuser_token_headers, pid) -> None:  # type: ignore[no-untyped-def]
    batch = str(uuid.uuid4())
    _upload(client, normal_user_token_headers, pid, batch, ("cv.pdf", make_pdf(["Riservato"])))
    other = client.post(f"{API}/profiles/", json={"name": f"Altro {uuid.uuid4().hex[:12]}"}, headers=superuser_token_headers).json()["id"]
    assert client.get(f"{API}/profiles/{other}/uploads/{batch}", headers=superuser_token_headers).json()["documents"] == []
    assert client.get(f"{API}/profiles/{other}/uploads/latest", headers=superuser_token_headers).json() == {"batch": None}
