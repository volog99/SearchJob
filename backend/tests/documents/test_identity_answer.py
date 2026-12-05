"""«È un documento d'identità?» per un documento nel dubbio (spec Provider AI liberi §5.3, decisione del 05/12/2026).

Sì o nessuna risposta: archiviato come identità, testo tolto. No: documento normale, testo pseudonimizzato al cloud e
usato dai ruoli; l'immagine resta dietro la sua conferma monouso. La risposta vale solo per quel documento.
"""

import io
import json
import uuid

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.checks.rules import run_checks
from searchjob.core import tasks
from searchjob.documents import consent
from searchjob.documents.ingest import ingest_upload, run_extract
from searchjob.documents.models import Document
from searchjob.profiles.proposals import Proposal
from tests.documents import test_identity_first as first
from tests.documents.test_identity_first import (
    API,
    BLURRY_ID,
    MRZ,
    READ_CERT,
    _fresh,
    _ocr,
    _photo,
    _tasks,
    analyst,
)
from tests.fakes.fake_provider import FakeProvider

READ_CARD = json.dumps({"testo": "Tessera della biblioteca comunale\nMarco Bianchi"})  # nessun tipo di tipi.yaml

env = first.env  # stesso fixture del file di P4: provider finti, cloud e scelta del Lettore di foto


def _doubt(env, monkeypatch, text: str = BLURRY_ID, width: int = 60) -> Document:  # type: ignore[no-untyped-def]
    _ocr(monkeypatch, text, 31.0)
    buf = io.BytesIO()
    Image.new("RGB", (width, 40), "white").save(buf, format="PNG")  # un file diverso per ogni larghezza
    doc = ingest_upload(env["db"], env["profile"], f"foto{width}.png", buf.getvalue())
    run_extract({"document_id": str(doc.id)})
    doc = _fresh(env, doc.id)
    assert doc.status == consent.PENDING and consent.asks_identity(doc)
    env["db"].exec(delete(tasks.Task))  # type: ignore[call-overload]
    env["db"].commit()
    return doc


def _confirm(client: TestClient, headers: dict[str, str], doc: Document, **body) -> int:  # type: ignore[no-untyped-def]
    r = client.post(f"{API}/documents/{doc.id}/analyze", headers=headers, json={"consent": ["identita"], **body})
    tasks.run_pending(ignore_schedule=True)
    tasks.run_pending(ignore_schedule=True)  # l'analisi messa in coda dalla lettura
    return r.status_code


@pytest.mark.parametrize("answer", [{"is_identity": True}, {}, {"is_identity": None}])
def test_yes_or_no_answer_archives_as_identity(env, monkeypatch, client: TestClient,  # type: ignore[no-untyped-def]
                                               superuser_token_headers, answer) -> None:
    doc = _doubt(env, monkeypatch)
    env["fakes"]["cloud"].responses = [READ_CERT, analyst()]
    assert _confirm(client, superuser_token_headers, doc, **answer) == 200
    doc = _fresh(env, doc.id)
    assert (doc.category, doc.text, doc.status) == ("identita", None, "analizzato")
    assert not doc.identity_user_says_no


@pytest.mark.parametrize(("category", "status"), [("lavoro", "analizzato"), ("altro", "analizzato"),
                                                  (None, "da_verificare")])
def test_no_makes_a_normal_document(env, monkeypatch, client: TestClient,  # type: ignore[no-untyped-def]
                                    superuser_token_headers, category, status) -> None:
    """Categoria dell'Analista, o «altro» se vuota (`null` è fuori schema, errore 647: l'analisi non riesce)."""
    doc = _doubt(env, monkeypatch)
    env["fakes"]["cloud"].responses = [READ_CARD] + [analyst(category=category)] * 3
    assert _confirm(client, superuser_token_headers, doc, is_identity=False) == 200
    doc = _fresh(env, doc.id)
    cloud = env["fakes"]["cloud"]
    assert doc.identity_user_says_no and doc.status == status
    assert doc.category == (category or "altro") and doc.text and "biblioteca" in doc.text
    assert "Bianchi" not in cloud.sent_text() and "Marco" not in cloud.sent_text()  # pseudonimizzato
    assert cloud.sent_images() == []  # «No» non apre l'invio dell'immagine senza la sua conferma
    proposals = env["db"].exec(select(Proposal).where(Proposal.document_id == doc.id)).all()
    assert bool(proposals) is (status == "analizzato")


def test_no_sends_the_image_only_with_its_own_consent(env, monkeypatch, client: TestClient,  # type: ignore[no-untyped-def]
                                                      superuser_token_headers) -> None:
    doc = _doubt(env, monkeypatch)
    env["fakes"]["cloud"].responses = [READ_CARD, analyst()]
    _confirm(client, superuser_token_headers, doc, is_identity=False, consent=["identita", "immagine"])
    assert len(env["fakes"]["cloud"].sent_images()) == 1 and not _fresh(env, doc.id).cloud_image_ok
    env["fakes"]["cloud"].responses = [READ_CARD, analyst()]
    client.post(f"{API}/documents/{doc.id}/analyze", headers=superuser_token_headers)  # dopo: nessun gettone
    tasks.run_pending(ignore_schedule=True)
    tasks.run_pending(ignore_schedule=True)
    assert len(env["fakes"]["cloud"].sent_images()) == 1


def test_no_on_a_recognized_identity_is_ignored(env, monkeypatch, client: TestClient,  # type: ignore[no-untyped-def]
                                                superuser_token_headers) -> None:
    """La domanda è solo per il dubbio: un «No» su un documento con la MRZ non cambia nulla."""
    _ocr(monkeypatch, f"{BLURRY_ID}\n{MRZ}", 31.0)
    doc = _photo(env)
    assert doc.status == consent.PENDING and not consent.asks_identity(doc)
    env["db"].exec(delete(tasks.Task))  # type: ignore[call-overload]
    env["db"].commit()
    env["fakes"]["cloud"].responses = [READ_CERT, analyst()]
    _confirm(client, superuser_token_headers, doc, is_identity=False)
    doc = _fresh(env, doc.id)
    assert (doc.category, doc.text, doc.identity_user_says_no) == ("identita", None, False)


def test_no_without_the_send_consent_starts_nothing(env, monkeypatch, client: TestClient,  # type: ignore[no-untyped-def]
                                                     superuser_token_headers) -> None:
    doc = _doubt(env, monkeypatch)
    r = client.post(f"{API}/documents/{doc.id}/analyze", headers=superuser_token_headers,
                    json={"consent": [], "is_identity": False})
    assert r.status_code == 409 and r.json()["in_doubt"] and _tasks(env) == []
    assert not _fresh(env, doc.id).identity_user_says_no and env["fakes"]["cloud"].calls == []


def test_answer_is_only_for_that_document(env, monkeypatch, client: TestClient,  # type: ignore[no-untyped-def]
                                          superuser_token_headers) -> None:
    doc = _doubt(env, monkeypatch)
    other = _doubt(env, monkeypatch, "", width=61)  # foto senza testo, un altro file
    assert other.id != doc.id
    env["fakes"]["cloud"].responses = [READ_CERT, analyst()]
    _confirm(client, superuser_token_headers, doc, is_identity=False)
    other = _fresh(env, other.id)
    assert other.status == consent.PENDING and not other.identity_user_says_no
    r = client.post(f"{API}/documents/{other.id}/analyze", headers=superuser_token_headers)
    assert r.status_code == 409 and r.json()["in_doubt"]


def test_route_says_in_doubt_only_for_doubt(env, monkeypatch, client: TestClient,  # type: ignore[no-untyped-def]
                                            superuser_token_headers) -> None:
    doc = _doubt(env, monkeypatch)
    r = client.post(f"{API}/documents/{doc.id}/analyze", headers=superuser_token_headers)
    assert r.status_code == 409 and r.json()["ask"] == "identita" and r.json()["in_doubt"] is True
    assert consent.pending(doc) == ("identita", "cloud")


def test_said_no_is_not_identity_but_mrz_and_category_still_are() -> None:
    def make(**kw) -> Document:  # type: ignore[no-untyped-def]
        return Document(profile_id=uuid.uuid4(), sha256="x", original_name="foto.png", storage_path="x",
                        identity_user_says_no=True, **kw)

    assert consent.sensitivity(make(text="", read_method="ocr", ocr_confidence=0.0)) is None
    assert consent.sensitivity(make(text="CARTA D'IDENTITA\nComune di rilascio Lodi\nStatura 178")) is None
    assert consent.sensitivity(make(text=f"Marco\n{MRZ}"))[0] == "identita"  # type: ignore[index]
    assert consent.sensitivity(make(text="x", category="identita"))[0] == "identita"  # type: ignore[index]


def test_reviewer_reads_documents_the_user_said_are_not_identity(db: Session,  # type: ignore[no-untyped-def]
                                                                 monkeypatch: pytest.MonkeyPatch, env) -> None:
    fake = FakeProvider(['{"findings": []}'])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    profile = env["profile"]
    profile.sheet = {"work": [{"name": "A", "startDate": "2019-01"}]}
    db.add(profile)
    text = "CARTA D'IDENTITA\nComune di rilascio Lodi\nStatura 178\nTessera associativa"
    for n, says_no in enumerate((True, False)):
        db.add(Document(profile_id=profile.id, sha256=f"n{n}", original_name=f"{n}.pdf", storage_path="x",
                        category="altro", text=f"{text} {n}", status="analizzato", identity_user_says_no=says_no))
    db.commit()
    run_checks(db, profile)
    db.commit()
    sent = str(fake.calls)
    assert "Tessera associativa 0" in sent and "Tessera associativa 1" not in sent


def test_migration_keeps_existing_documents_in_doubt(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:  # type: ignore[no-untyped-def]
    """0102: i documenti già presenti hanno la risposta «No» falsa, mai vuota (nel dubbio è identità come prima)."""
    import sqlite3
    from pathlib import Path

    from alembic import command
    from alembic.config import Config

    from searchjob.core.config import settings

    backend = Path(__file__).parents[2]
    db = tmp_path / "risposta.db"
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite:///{db.as_posix()}")  # mai il database dei test
    cfg = Config(str(backend / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend / "searchjob" / "alembic"))
    command.upgrade(cfg, "0101")
    with sqlite3.connect(db) as con:
        con.execute("INSERT INTO document (id, profile_id, sha256, original_name, storage_path, encrypted, status, "
                    "created_at) VALUES ('d1', 'p1', 'abc', 'foto-finta.png', 'x/y', 1, 'da_confermare', "
                    "'2026-12-01 10:00:00')")
    command.upgrade(cfg, "0102")
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT identity_user_says_no FROM document").fetchall() == [(0,)]
    command.downgrade(cfg, "0101")
    with sqlite3.connect(db) as con:
        assert "identity_user_says_no" not in {r[1] for r in con.execute("PRAGMA table_info(document)")}


def test_no_wins_over_identity_keywords_read_later(env, monkeypatch, client: TestClient,  # type: ignore[no-untyped-def]
                                                   superuser_token_headers) -> None:
    """Il testo letto dopo il «No» cita parole d'identità (falso positivo): categoria dell'Analista, mai «identita»."""
    doc = _doubt(env, monkeypatch)
    read = json.dumps({"testo": "CARTA D'IDENTITA\nComune di rilascio Lodi\nStatura 178\nTessera associativa"})
    env["fakes"]["cloud"].responses = [read, analyst(category="altro")]
    _confirm(client, superuser_token_headers, doc, is_identity=False)
    doc = _fresh(env, doc.id)
    assert (doc.category, doc.status) == ("altro", "analizzato") and doc.text and "Tessera" in doc.text


def test_no_with_empty_profile_and_empty_text(env, monkeypatch, client: TestClient,  # type: ignore[no-untyped-def]
                                              superuser_token_headers) -> None:
    """Profilo vuoto e foto senza testo: il «No» non rompe nulla e il documento resta normale."""
    env["profile"].sheet = {}
    env["db"].add(env["profile"])
    env["db"].commit()
    doc = _doubt(env, monkeypatch, "")
    env["fakes"]["cloud"].responses = [json.dumps({"testo": ""}), analyst(category="altro")]
    assert _confirm(client, superuser_token_headers, doc, is_identity=False) == 200
    doc = _fresh(env, doc.id)
    assert doc.identity_user_says_no and doc.category != "identita" and doc.status != consent.PENDING
    assert env["fakes"]["cloud"].sent_images() == []


def test_no_wins_over_an_analyst_saying_identity(env, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Revisione di #79: dopo il «No» una categoria in SENSITIVE dall'Analista diventa «altro» (lo schema oggi non
    ammette «identita»: la risposta si finge già valida per provare la guardia)."""
    from searchjob.profiles import proposals

    monkeypatch.setattr(proposals, "run_role", lambda *a, **k: {"category": "identita", "doc_type": "Carta",
                                                                "expiry": None, "patches": []})
    doc = Document(profile_id=env["profile"].id, sha256=uuid.uuid4().hex, original_name="foto.png", storage_path="x",
                   status="testo_estratto", text="Tessera della biblioteca comunale", read_method="ocr",
                   ocr_confidence=31.0, identity_user_says_no=True)
    env["db"].add(doc)
    env["db"].commit()
    proposals.analyze_document(env["db"], doc)
    env["db"].commit()
    assert (doc.category, doc.status) == ("altro", "analizzato") and doc.text
    assert consent.sensitivity(doc) is None
