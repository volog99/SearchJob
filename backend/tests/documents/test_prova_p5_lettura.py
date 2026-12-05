"""Difetti della prova reale P5: foto senza testo OCR (D3) e dove è stato analizzato il testo (D5).
Provider finti, solo documenti finti."""

import pytest
from fastapi.testclient import TestClient
from sqlmodel import delete, select

from searchjob.ai.models import ProviderConnection
from searchjob.core import tasks
from searchjob.core.files import save_file
from searchjob.documents import consent
from searchjob.documents.ingest import run_extract
from searchjob.documents.models import Document
from searchjob.profiles.proposals import analyze_document
from tests.documents import test_identity_first as first
from tests.documents.test_identity_first import (
    API,
    CERTIFICATE,
    READ_CERT,
    _analyze_queued,
    _doc,
    _fresh,
    _ocr,
    _photo,
    analyst,
)
from tests.utils.docs import make_png

env = first.env


def _analyze(client: TestClient, headers: dict[str, str], doc: Document, **body):  # type: ignore[no-untyped-def]
    return client.post(f"{API}/documents/{doc.id}/analyze", headers=headers, json=body)


def _local(env) -> None:  # type: ignore[no-untyped-def]
    env["db"].add(ProviderConnection(kind="api", provider="ollama", label="locale"))
    env["db"].commit()


def test_text_only_is_refused_when_the_ocr_read_nothing(env, monkeypatch, client: TestClient,  # type: ignore[no-untyped-def]
                                                        superuser_token_headers) -> None:
    _ocr(monkeypatch, "", 0.0)
    doc = _photo(env)
    assert doc.status == consent.PENDING
    env["db"].exec(delete(tasks.Task))  # type: ignore[call-overload]
    env["db"].commit()
    r = _analyze(client, superuser_token_headers, doc, consent=["identita"])
    assert r.status_code == 422 and "serve l'immagine" in r.json()["detail"]
    assert env["db"].exec(select(tasks.Task)).all() == [] and _fresh(env, doc.id).status == consent.PENDING
    assert _analyze(client, superuser_token_headers, doc, consent=["identita", "immagine"]).status_code == 200


def test_empty_text_never_reaches_the_cloud_after_the_pc_fails(env, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Documento normale, modello sul PC che non risponde bene: al cloud non parte un testo vuoto."""
    _local(env)
    env["fakes"]["locale"].responses = ["non è JSON"] * 4
    env["fakes"]["cloud"].responses = [READ_CERT, analyst()]
    _ocr(monkeypatch, "", 0.0)
    doc = _doc(env, category="lavoro", identity_user_says_no=True)
    doc.original_name = "a.png"
    doc.storage_path = save_file(f"{doc.id}.png", make_png(), encrypted=True)
    env["db"].add(doc)
    env["db"].commit()
    run_extract({"document_id": str(doc.id)})
    doc = _fresh(env, doc.id)
    assert env["fakes"]["cloud"].calls == []
    assert doc.status == "da_verificare" and "serve l'immagine" in (doc.status_message or "")
    assert not _analyze_queued(env)


def test_remembered_image_still_goes_with_empty_ocr(env, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    env["fakes"]["cloud"].responses = [READ_CERT]
    _ocr(monkeypatch, "", 0.0)
    doc = _doc(env, category="lavoro", cloud_image_ok=True, identity_user_says_no=True)
    doc.original_name = "a.png"
    doc.storage_path = save_file(f"{doc.id}.png", make_png(), encrypted=True)
    env["db"].add(doc)
    env["db"].commit()
    run_extract({"document_id": str(doc.id)})
    assert len(env["fakes"]["cloud"].sent_images()) == 1 and _fresh(env, doc.id).read_method == "ai_immagine"


@pytest.mark.parametrize(("label", "expected"), [("cloud", "cloud"), ("locale", "pc")])
def test_the_document_says_where_its_text_was_analyzed(env, label, expected) -> None:  # type: ignore[no-untyped-def]
    if label == "locale":
        _local(env)
    env["fakes"][label].responses = [analyst()]
    doc = _doc(env, text=CERTIFICATE, ocr_confidence=95.0, read_method="ocr")
    analyze_document(env["db"], doc)
    env["db"].commit()
    assert _fresh(env, doc.id).analyzed_on == expected


def test_no_analysis_no_place(env) -> None:  # type: ignore[no-untyped-def]
    env["db"].exec(delete(ProviderConnection))  # type: ignore[call-overload]
    env["db"].commit()
    doc = _doc(env, text=CERTIFICATE, analyzed_on="cloud")  # valore di un giro precedente
    analyze_document(env["db"], doc)
    env["db"].commit()
    assert _fresh(env, doc.id).analyzed_on is None
