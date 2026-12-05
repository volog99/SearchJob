"""Documenti dell'utente con il provider scelto (spec Provider AI liberi §5.3, P4): riconoscimento dell'identità sul
PC prima di ogni invio, «nel dubbio è identità», conferma con un clic come gettone monouso. Provider finti che
registrano testo e immagini ricevuti; solo documenti finti."""

import json
import uuid
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.core import tasks
from searchjob.core.config import settings
from searchjob.documents import consent, ocr
from searchjob.documents.ingest import ingest_upload, run_extract
from searchjob.documents.models import Document
from searchjob.models import User
from searchjob.privacy import Consent, consent_tokens
from searchjob.profiles.models import Profile
from searchjob.profiles.proposals import (  # importato: registra `document.analyze`
    Proposal,
    analyze_document,
)
from tests.fakes.fake_provider import FakeProvider
from tests.utils.docs import make_pdf, make_png

API = settings.API_V1_STR
MRZ = "C<ITACA00000AA0<<<<<<<<<<<<<<<\n8001014M3001019ITA<<<<<<<<<<<0\nBIANCHI<<MARCO<<<<<<<<<<<<<<<<"
BLURRY_ID = "C4RTA D1 1DENT1TA\nB1ANCH1 MARC0"  # OCR sotto la soglia: nessun tipo riconosciuto
CERTIFICATE = "ATTESTATO conduzione CARRELLI ELEVATORI\nlavoratore Marco Bianchi"
READ_ID = json.dumps({"testo": f"CARTA DI IDENTITA\nCognome BIANCHI Nome MARCO\n{MRZ}"})
READ_CERT = json.dumps({"testo": "ATTESTATO conduzione carrelli elevatori, Marco Bianchi"})


def analyst(category: str | None = "lavoro", doc_type: str | None = "Attestato") -> str:
    return json.dumps({"doc_type": doc_type, "category": category, "expiry": None, "patches": [
        {"op": "add", "path": "skills", "value": {"name": "Carrelli elevatori"}}]})


@pytest.fixture()
def env(db: Session, tmp_path, monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    from searchjob.core import files
    from searchjob.core.vault import vault

    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    consent_tokens.clear()
    db.exec(delete(tasks.Task))  # type: ignore[call-overload]
    for table in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    profile = Profile(owner_id=owner.id, name="Marco", sheet={"basics": {"name": "Marco Bianchi"}})
    db.add(profile)
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    db.add(RoleSetting(role="lettore_foto", chosen_at=datetime.now(UTC)))  # scelta iniziale fatta
    db.commit()
    db.refresh(profile)
    fakes: dict[str, FakeProvider] = {"cloud": FakeProvider([]), "locale": FakeProvider([], is_local=True)}
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fakes[conn.label])
    yield {"db": db, "profile": profile, "fakes": fakes, "owner": owner}
    consent_tokens.clear()
    db.rollback()
    for table in (tasks.Task, AiCall, RoleSetting, ProviderConnection):  # niente scelta né provider per i test dopo
        db.exec(delete(table))  # type: ignore[call-overload]
    db.commit()


def _ocr(monkeypatch: pytest.MonkeyPatch, text: str, confidence: float) -> None:
    monkeypatch.setattr(ocr, "ocr_best", lambda image, psm=3: (text, confidence))


def _photo(env, name: str = "foto.png") -> Document:  # type: ignore[no-untyped-def]
    doc = ingest_upload(env["db"], env["profile"], name, make_png())
    run_extract({"document_id": str(doc.id)})
    return _fresh(env, doc.id)


def _fresh(env, doc_id: uuid.UUID) -> Document:  # type: ignore[no-untyped-def]
    env["db"].expire_all()
    return env["db"].get(Document, doc_id)  # type: ignore[return-value]


def _analyze_queued(env) -> bool:  # type: ignore[no-untyped-def]
    return bool(env["db"].exec(select(tasks.Task).where(tasks.Task.kind == "document.analyze",
                                                        tasks.Task.status == "queued")).all())


# --- tipi d'identità di `tipi.yaml`: riconosciuti sul PC, senza scambiare un CV per un documento ---

@pytest.mark.parametrize(("lines", "expected"), [
    (["PATENTE DI GUIDA", "Rilasciata da MIT-UCO", "Data di scadenza 01/2030"], "Patente"),
    (["PERMESSO DI SOGGIORNO", "Questura di Bergamo", "Data di rilascio 03/2024"], "Permesso di soggiorno"),
    (["PASSAPORTO", "Autorita Questura", "Data di emissione 2022"], "Passaporto"),
    (["CARTA D'IDENTITA", "Comune di rilascio Lodi", "Statura 178"], "Carta d'identità")])
def test_identity_types_are_recognized_on_the_pc(lines, expected) -> None:  # type: ignore[no-untyped-def]
    from searchjob.documents.classify import classify

    found = classify("\n".join(lines))
    assert found is not None and (found.category, found.doc_type) == ("identita", expected)
    assert consent.identity_type(Document(profile_id=uuid.uuid4(), sha256="x", original_name="d",
                                          storage_path="x", text="\n".join(lines))) == expected


def test_a_cv_citing_the_driving_licence_is_not_identity() -> None:
    """Testo lungo (come `test_identity.test_cv_with_patente_is_not_identity`): un segno solo non basta."""
    text = ("Marco Bianchi\nPatente di guida B, automunito\n" + "Magazziniere con carrelli elevatori. " * 80
            + "\nAttestato HACCP, data di scadenza 05/2027")
    assert consent.identity_type(Document(profile_id=uuid.uuid4(), sha256="x", original_name="cv.pdf",
                                          storage_path="x", text=text)) is None


# --- nel dubbio è identità: con il cloud nessuna chiamata, il documento aspetta la conferma ---

@pytest.mark.parametrize(("text", "confidence"), [(BLURRY_ID, 31.0), ("", 0.0)])
def test_blurry_identity_photo_makes_no_cloud_call(env, monkeypatch, text, confidence) -> None:  # type: ignore[no-untyped-def]
    _ocr(monkeypatch, text, confidence)
    doc = _photo(env)
    assert env["fakes"]["cloud"].calls == []
    assert doc.status == consent.PENDING and consent.pending(doc) == ("identita", "cloud")
    assert not _analyze_queued(env)


def test_real_blurred_fake_identity_photo_makes_no_cloud_call(env) -> None:  # type: ignore[no-untyped-def]
    """Foto finta d'identità sfocata, letta dall'OCR vero (o senza Tesseract): sotto la soglia, nessuna chiamata."""
    import io

    from PIL import Image, ImageDraw, ImageFilter

    image = Image.new("RGB", (640, 400), "white")
    draw = ImageDraw.Draw(image)
    for y, line in enumerate(("CARTA DI IDENTITA", "COGNOME ROSSI", "NOME MARIO", "C<ITACA00000AA0<<<<<<<")):
        draw.text((40, 40 + 70 * y), line, fill="black")
    buf = io.BytesIO()
    image.filter(ImageFilter.GaussianBlur(4)).save(buf, format="PNG")
    doc = ingest_upload(env["db"], env["profile"], "documento-sfocato.png", buf.getvalue())
    run_extract({"document_id": str(doc.id)})
    doc = _fresh(env, doc.id)
    assert env["fakes"]["cloud"].calls == [] and doc.status == consent.PENDING and not _analyze_queued(env)


def test_without_tesseract_the_photo_waits_for_consent(env, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(ocr.shutil, "which", lambda _name: None)
    doc = _photo(env)
    assert env["fakes"]["cloud"].calls == [] and doc.status == consent.PENDING


@pytest.mark.parametrize("tesseract", [True, False])
def test_blank_pdf_with_empty_category_waits_and_no_analyst(env, monkeypatch, tesseract) -> None:  # type: ignore[no-untyped-def]
    """Categoria vuota e testo vuoto: `document.analyze` non parte, Analista e Lettore non chiamati."""
    if tesseract:
        _ocr(monkeypatch, "", 0.0)
    else:
        monkeypatch.setattr(ocr.shutil, "which", lambda _name: None)
    doc = ingest_upload(env["db"], env["profile"], "vuoto.pdf", make_pdf([" "]))
    run_extract({"document_id": str(doc.id)})
    doc = _fresh(env, doc.id)
    assert doc.status == consent.PENDING and env["fakes"]["cloud"].calls == [] and not _analyze_queued(env)


def test_doubt_is_read_on_the_pc_when_a_local_model_exists(env, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    env["db"].add(ProviderConnection(kind="api", provider="ollama", label="locale"))
    env["db"].commit()
    env["fakes"]["locale"].responses = [READ_CERT]
    _ocr(monkeypatch, BLURRY_ID, 31.0)
    doc = _photo(env)
    assert doc.read_method == "ai_locale" and doc.status == "testo_estratto"
    assert env["fakes"]["cloud"].calls == []


# --- documento non d'identità: al cloud solo il testo, l'immagine con la conferma o il ricordo ---

def test_certificate_photo_sends_only_text_to_the_cloud(env, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    env["fakes"]["cloud"].responses = [READ_CERT]
    _ocr(monkeypatch, CERTIFICATE, 41.0)
    doc = _photo(env)
    cloud = env["fakes"]["cloud"]
    assert cloud.sent_images() == [] and "Bianchi" not in cloud.sent_text()
    assert doc.read_method == "ai_testo" and doc.status == "testo_estratto" and _analyze_queued(env)


def test_remembered_image_sends_the_certificate_image(env, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    env["fakes"]["cloud"].responses = [READ_CERT]
    _ocr(monkeypatch, CERTIFICATE, 41.0)
    doc = ingest_upload(env["db"], env["profile"], "foto.png", make_png())
    doc.cloud_image_ok = True
    env["db"].add(doc)
    env["db"].commit()
    run_extract({"document_id": str(doc.id)})
    assert len(env["fakes"]["cloud"].sent_images()) == 1 and _fresh(env, doc.id).read_method == "ai_immagine"


# --- analisi: identità fuori dai ruoli automatici, Salute analizzata, conferma = sempre identità ---

def _doc(env, **kw) -> Document:  # type: ignore[no-untyped-def]
    doc = Document(profile_id=env["profile"].id, sha256=uuid.uuid4().hex, original_name="d.pdf", storage_path="x",
                   status="testo_estratto", **kw)
    env["db"].add(doc)
    env["db"].commit()
    return doc


def _analyze(env, doc: Document, consents: tuple[Consent, ...] = ()) -> None:  # type: ignore[no-untyped-def]
    analyze_document(env["db"], doc, consents)
    env["db"].commit()  # niente scritture aperte nella sessione condivisa (blocco SQLite per il test dopo)


def test_identity_category_chosen_by_the_user_is_respected(env) -> None:  # type: ignore[no-untyped-def]
    doc = _doc(env, category="identita", text="Attestato di corso sicurezza", read_method="testo")
    env["fakes"]["cloud"].responses = [analyst(doc_type="Carta d'identità")]
    _analyze(env, doc)
    assert env["fakes"]["cloud"].calls == [] and (doc.category, doc.text, doc.status) == ("identita", None, "analizzato")


def test_doubt_without_consent_never_reaches_the_cloud_analyst(env) -> None:  # type: ignore[no-untyped-def]
    doc = _doc(env, text=BLURRY_ID, read_method="ocr", ocr_confidence=31.0)
    _analyze(env, doc)
    assert env["fakes"]["cloud"].calls == [] and doc.status == consent.PENDING


@pytest.mark.parametrize("category", [None, "lavoro"])
def test_after_consent_a_doubtful_document_is_archived_as_identity(env, category) -> None:  # type: ignore[no-untyped-def]
    """Qualunque sia la risposta dell'Analista (categoria vuota o diversa): identità, testo tolto."""
    doc = _doc(env, text=f"{BLURRY_ID}\nMarco Bianchi", read_method="ocr", ocr_confidence=31.0)
    env["fakes"]["cloud"].responses = [analyst(category=category, doc_type=None)]
    _analyze(env, doc, (Consent("identita", doc.id),))
    assert (doc.category, doc.text, doc.doc_type, doc.status) == ("identita", None, "Documento d'identità", "analizzato")
    assert "Bianchi" not in env["fakes"]["cloud"].sent_text()  # pseudonimizzato
    assert not env["db"].exec(select(Proposal).where(Proposal.document_id == doc.id)).all()


def test_empty_profile_and_empty_fields_do_not_break(env, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Profilo vuoto, categoria, tipo e testo vuoti: si aspetta la conferma e, confermato, si archivia."""
    env["profile"].sheet = {}
    env["db"].add(env["profile"])
    env["db"].commit()
    _ocr(monkeypatch, "", 0.0)
    doc = _photo(env)
    assert doc.status == consent.PENDING and env["fakes"]["cloud"].calls == []
    env["fakes"]["cloud"].responses = [analyst(doc_type="Carta d'identità")]
    _analyze(env, doc, (Consent("identita", doc.id),))
    assert (doc.category, doc.text, doc.doc_type) == ("identita", None, "Carta d'identità")


def test_consent_of_another_document_does_not_count(env) -> None:  # type: ignore[no-untyped-def]
    doc = _doc(env, text=BLURRY_ID, read_method="ocr", ocr_confidence=31.0)
    _analyze(env, doc, (Consent("identita", uuid.uuid4()),))
    assert env["fakes"]["cloud"].calls == [] and doc.status == consent.PENDING


# --- rotta: 409 dallo stato salvato, conferma come gettone monouso ---

def _pending(env, monkeypatch) -> Document:  # type: ignore[no-untyped-def]
    _ocr(monkeypatch, f"{BLURRY_ID}\n{MRZ}", 31.0)
    doc = _photo(env)
    assert doc.status == consent.PENDING
    assert doc.text is None  # d'identità (MRZ): il testo dell'OCR non resta in chiaro mentre si aspetta il clic
    env["db"].exec(delete(tasks.Task))  # type: ignore[call-overload]
    env["db"].commit()
    return doc


def test_reading_again_an_archived_identity_keeps_no_text(env, monkeypatch, client: TestClient,  # type: ignore[no-untyped-def]
                                                          superuser_token_headers) -> None:
    """«Leggi con l'AI» su un'identità già archiviata: l'OCR rifatto dal file non resta nel database."""
    doc = _pending(env, monkeypatch)
    env["fakes"]["cloud"].responses = [READ_ID, analyst()]
    client.post(f"{API}/documents/{doc.id}/analyze", headers=superuser_token_headers, json={"consent": ["identita"]})
    tasks.run_pending(ignore_schedule=True)
    assert _fresh(env, doc.id).category == "identita"
    r = client.post(f"{API}/documents/{doc.id}/analyze", headers=superuser_token_headers)
    assert r.status_code == 200
    tasks.run_pending(ignore_schedule=True)
    doc = _fresh(env, doc.id)
    assert doc.status == consent.PENDING and doc.text is None and len(env["fakes"]["cloud"].calls) == 2


@pytest.mark.parametrize(("name", "doubt"), [("vuoto.docx", False), ("vuoto.txt", False), ("foto.png", True),
                                             ("scansione.pdf", True)])
def test_empty_doubt_only_for_images_and_scans(name, doubt) -> None:  # type: ignore[no-untyped-def]
    doc = Document(profile_id=uuid.uuid4(), sha256="x", original_name=name, storage_path="x", text="")
    assert consent.in_doubt(doc) is doubt

def _tasks(env) -> list[tasks.Task]:  # type: ignore[no-untyped-def]
    env["db"].expire_all()
    return list(env["db"].exec(select(tasks.Task)).all())


def test_route_answers_409_from_the_saved_state(env, monkeypatch, client: TestClient,  # type: ignore[no-untyped-def]
                                                superuser_token_headers) -> None:
    doc = _pending(env, monkeypatch)
    monkeypatch.setattr(ocr, "ocr_best", lambda *a, **k: pytest.fail("nessun OCR nella rotta"))
    r = client.post(f"{API}/documents/{doc.id}/analyze", headers=superuser_token_headers)
    assert r.status_code == 409 and (r.json()["ask"], r.json()["provider"]) == ("identita", "cloud")
    r = client.post(f"{API}/documents/{doc.id}/analyze", headers=superuser_token_headers,
                    json={"consent": ["immagine"], "remember_image": True})  # «immagine» da sola non basta
    assert r.status_code == 409 and _tasks(env) == [] and not _fresh(env, doc.id).cloud_image_ok


def test_consent_reads_and_archives_without_mrz_and_name(env, monkeypatch, client: TestClient,  # type: ignore[no-untyped-def]
                                                         superuser_token_headers) -> None:
    doc = _pending(env, monkeypatch)
    env["fakes"]["cloud"].responses = [READ_ID, analyst()]
    r = client.post(f"{API}/documents/{doc.id}/analyze", headers=superuser_token_headers,
                    json={"consent": ["identita"], "remember_image": True})
    assert r.status_code == 200
    queued = _tasks(env)
    assert len(queued) == 1 and "consent" not in json.dumps(queued[0].payload) and "identita" not in json.dumps(
        queued[0].payload)
    tasks.run_pending(ignore_schedule=True)
    doc = _fresh(env, doc.id)
    cloud = env["fakes"]["cloud"]
    assert len(cloud.calls) == 2 and cloud.sent_images() == []  # solo il testo, poi l'Analista
    assert "<<<" not in cloud.sent_text() and "BIANCHI" not in cloud.sent_text()
    assert (doc.category, doc.text, doc.status) == ("identita", None, "analizzato") and not doc.cloud_image_ok


def test_identity_with_image_consent_sends_the_image_once(env, monkeypatch, client: TestClient,  # type: ignore[no-untyped-def]
                                                          superuser_token_headers) -> None:
    doc = _pending(env, monkeypatch)
    env["fakes"]["cloud"].responses = [READ_ID, analyst()]
    client.post(f"{API}/documents/{doc.id}/analyze", headers=superuser_token_headers,
                json={"consent": ["identita", "immagine"]})
    tasks.run_pending(ignore_schedule=True)
    assert len(env["fakes"]["cloud"].sent_images()) == 1 and _fresh(env, doc.id).category == "identita"


@pytest.mark.parametrize("again", ["restart", "requeue"])
def test_token_is_not_found_again(env, monkeypatch, client: TestClient, superuser_token_headers, again) -> None:  # type: ignore[no-untyped-def]
    """Riavvio (memoria persa) o «Riprova» dopo il primo giro: nessun invio al cloud, si torna a «da confermare»."""
    doc = _pending(env, monkeypatch)
    env["fakes"]["cloud"].responses = [READ_ID, analyst()] * 2
    client.post(f"{API}/documents/{doc.id}/analyze", headers=superuser_token_headers, json={"consent": ["identita"]})
    task = _tasks(env)[0]
    sent = 0
    if again == "restart":
        consent_tokens.clear()  # il processo riparte: il gettone era solo in memoria
    else:  # primo giro con la conferma, poi il lavoro finisce in errore e l'utente preme «Riprova»
        tasks.run_pending(ignore_schedule=True)
        sent = len(env["fakes"]["cloud"].calls)
        assert sent == 2
        env["db"].exec(delete(tasks.Task).where(tasks.Task.id != task.id))  # type: ignore[call-overload]
        stored = env["db"].get(tasks.Task, task.id)
        stored.status = "error"  # type: ignore[union-attr]
        env["db"].commit()
        assert tasks.requeue(task.id) is not None
    tasks.run_pending(ignore_schedule=True)
    assert len(env["fakes"]["cloud"].calls) == sent and _fresh(env, doc.id).status == consent.PENDING


def test_remember_image_only_for_non_identity_documents(env, monkeypatch, client: TestClient,  # type: ignore[no-untyped-def]
                                                        superuser_token_headers) -> None:
    h = superuser_token_headers
    cert = _doc(env, text=CERTIFICATE, read_method="ocr", ocr_confidence=88.0, category="formazione")
    ident = _doc(env, text="x", category="identita")
    client.post(f"{API}/documents/{cert.id}/analyze", headers=h, json={"consent": [], "remember_image": True})
    assert not _fresh(env, cert.id).cloud_image_ok  # senza «immagine» nessun ricordo
    client.post(f"{API}/documents/{ident.id}/analyze", headers=h,
                json={"consent": ["identita", "immagine"], "remember_image": True})
    assert not _fresh(env, ident.id).cloud_image_ok  # l'identità non si ricorda mai
    client.post(f"{API}/documents/{cert.id}/analyze", headers=h, json={"consent": ["immagine"], "remember_image": True})
    assert _fresh(env, cert.id).cloud_image_ok
    r = client.delete(f"{API}/documents/{cert.id}/cloud-image", headers=h)  # si toglie dal menu del documento
    assert r.status_code == 200 and not _fresh(env, cert.id).cloud_image_ok


def test_empty_body_still_works_for_a_normal_document(env, client: TestClient, superuser_token_headers) -> None:  # type: ignore[no-untyped-def]
    doc = _doc(env, text="Curriculum vitae", read_method="testo", category="lavoro")
    r = client.post(f"{API}/documents/{doc.id}/analyze", headers=superuser_token_headers)
    assert r.status_code == 200 and r.json()["status"] == "queued"


def test_another_user_cannot_confirm(env, monkeypatch, client: TestClient, normal_user_token_headers) -> None:  # type: ignore[no-untyped-def]
    doc = _pending(env, monkeypatch)
    r = client.post(f"{API}/documents/{doc.id}/analyze", headers=normal_user_token_headers,
                    json={"consent": ["identita"]})
    assert r.status_code == 404 and _tasks(env) == []
