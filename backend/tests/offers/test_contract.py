"""Lettura del contratto (spec Funzioni prima del collaudo §2.4): documenti rifiutati, nel dubbio solo con
conferma, nessun dato in chiaro verso il cloud finto, esito salvato e cancellato con documento e candidatura."""

import hashlib
import json
import uuid
from typing import Any

import pytest
from sqlmodel import Session, delete

from searchjob.ai import runner
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.ai.runner import ConsentRequired
from searchjob.applications.models import Application
from searchjob.documents.models import Document
from searchjob.offers import contract
from searchjob.offers.models import ContractReading
from searchjob.privacy import Consent
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider
from tests.fakes.hostile import HOSTILE, leaks

from .test_service import _offer, profile  # noqa: F401 - fixture condivisa

LETTER = ("PROPOSTA DI ASSUNZIONE\nGentile Giulia Finta, codice fiscale FRNGLI87D43H501Q, nata il 03/04/1987, "
          "residente in Via dei Tigli 14.\nLe proponiamo l'assunzione a tempo indeterminato, CCNL Commercio "
          "Confcommercio, livello 4. Retribuzione annua lorda: 22.000 euro su 14 mensilità.\n"
          "Il periodo di prova è di 8 mesi.\nSede di lavoro: Borgoliveto.")
SECRETS = ("FRNGLI87D43H501Q", "03/04/1987", "Tigli")
ANSWER = {"clausole": [
    {"nome": "prova", "trovata": True, "valore": "8 mesi", "numero": 8, "unita": "mesi",
     "citazione": "Il periodo di prova è di 8 mesi"},
    {"nome": "ral", "trovata": True, "valore": "22.000 €", "numero": 22000, "unita": "euro",
     "citazione": "Retribuzione annua lorda: 22.000 euro"},
    {"nome": "ccnl", "trovata": True, "valore": "Commercio Confcommercio", "citazione": "CCNL Commercio Confcommercio"},
    {"nome": "livello", "trovata": True, "valore": "4", "citazione": "livello 4"},
    {"nome": "sede", "trovata": True, "valore": "Borgoliveto", "citazione": "Sede di lavoro: Borgoliveto"},
    {"nome": "non_concorrenza", "trovata": True, "valore": "1 anno", "numero": 1, "unita": "anni",
     "citazione": "Patto di non concorrenza per un anno"}]}  # citazione inventata: non è nel testo


@pytest.fixture()
def fake(monkeypatch: pytest.MonkeyPatch, db: Session) -> FakeProvider:
    for table in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    db.commit()
    provider = FakeProvider([json.dumps(ANSWER)])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: provider)
    return provider


def _doc(db: Session, profile: Profile, text: str | None = LETTER, **fields: Any) -> Document:  # noqa: F811
    values: dict[str, Any] = {"original_name": "offerta.pdf", "status": "testo_estratto", "read_method": "testo",
                              "purpose": contract.PURPOSE, **fields}
    doc = Document(profile_id=profile.id, sha256=hashlib.sha256(uuid.uuid4().bytes).hexdigest(),
                   storage_path="finto/offerta.pdf", text=text, **values)
    db.add(doc)
    db.commit()
    return doc


def test_review_saves_items_and_sends_no_personal_data(db: Session, profile: Profile, fake: FakeProvider) -> None:  # noqa: F811
    app = _offer(db, profile)
    doc = _doc(db, profile)
    out = contract.review(db, app, doc.id)
    sent = fake.sent_text()
    assert "periodo di prova" in sent and not [s for s in SECRETS if s in sent]
    items = {i.name: i for i in out.items}
    assert items["prova"].status == "attenzione" and items["ral"].status == "attenzione"
    assert items["non_concorrenza"].status == "non_verificabile"  # frase inventata dall'AI
    assert items["preavviso"].status == "manca"
    assert out.analyzed_on == "cloud" and "CAF" in out.advice and "sindacato" in out.advice
    again = contract.stored(db, app)
    assert again is not None and [i.status for i in again.items] == [i.status for i in out.items]


def test_long_document_is_flagged_and_nothing_is_said_missing(db: Session, profile: Profile,  # noqa: F811
                                                              fake: FakeProvider) -> None:
    app = _offer(db, profile)
    out = contract.review(db, app, _doc(db, profile, LETTER + "\nAltra clausola." * 4000).id)
    assert out.truncated and "manca" not in {i.status for i in out.items}
    again = contract.stored(db, app)
    assert again is not None and again.truncated
    fake.responses.append(json.dumps(ANSWER))
    assert contract.review(db, app, _doc(db, profile).id).truncated is False


def test_hidden_text_and_third_party_names_never_reach_the_ai(db: Session, profile: Profile,  # noqa: F811
                                                              fake: FakeProvider) -> None:
    contract.review(db, _offer(db, profile), _doc(db, profile, f"{LETTER}\n{HOSTILE}").id)
    assert len(fake.calls) == 1 and leaks(fake.calls) == []


def test_identity_and_health_documents_are_refused_without_any_call(db: Session, profile: Profile,  # noqa: F811
                                                                     fake: FakeProvider) -> None:
    app = _offer(db, profile)
    identity = _doc(db, profile, "Carta d'identità\nCognome ROSSI", category="identita", purpose=None)
    mrz = _doc(db, profile, "IDITAAB1234567<<<<<<<<<<<<<<<\n8704031F3001019ITA<<<<<<<<<<<6\nROSSI<<GIULIA<<<<<<<<<<<<<<<")
    health = _doc(db, profile, "CERTIFICATO MEDICO\nPrognosi 5 giorni\nDiagnosi\nMedico curante")
    for doc, word in ((identity, "identità"), (mrz, "identità"), (health, "sanitario")):
        with pytest.raises(contract.ContractRefused, match=word):
            contract.review(db, app, doc.id)
    assert fake.calls == []
    assert {d.id for d in contract.choosable(db, profile.id)}.isdisjoint({identity.id, mrz.id, health.id})


def test_letter_mentioning_id_card_and_sick_leave_is_not_refused(db: Session, profile: Profile,  # noqa: F811
                                                                 fake: FakeProvider) -> None:
    """Falso positivo: la lettera chiede di portare il documento d'identità e parla del certificato di malattia."""
    text = (f"{LETTER}\nIl primo giorno porti un documento d'identità valido e il codice fiscale. In caso di malattia "
            "invii il certificato medico entro due giorni, come prevede il CCNL. Data di inizio: 01/02/2027.")
    doc = _doc(db, profile, text, purpose=None, doc_type=None)
    assert contract.refusal(doc) is None
    assert contract.review(db, _offer(db, profile), doc.id).items


def test_offer_letter_from_archive_is_accepted_a_cv_is_not(db: Session, profile: Profile,  # noqa: F811
                                                         fake: FakeProvider) -> None:
    app = _offer(db, profile)
    letter = _doc(db, profile, purpose=None, status="analizzato",
                  doc_type="Lettera d'offerta / proposta di assunzione", category="lavoro")
    cv = _doc(db, profile, "CURRICULUM VITAE\nEsperienza professionale", purpose=None, doc_type="Curriculum vitae",
              category="lavoro")
    assert [d.id for d in contract.choosable(db, profile.id)] == [letter.id]
    with pytest.raises(contract.ContractRefused, match="lettera d'offerta"):
        contract.review(db, app, cv.id)
    assert contract.review(db, app, letter.id).document_id == letter.id


def test_doubtful_scan_needs_consent_then_loses_personal_fields(db: Session, profile: Profile,  # noqa: F811
                                                                fake: FakeProvider) -> None:
    app = _offer(db, profile)
    text = "Indirizzo: Via dei Tigli 14\nil periodo di prova e di 8 mesi"
    doc = _doc(db, profile, text, read_method="ocr", ocr_confidence=30.0, original_name="scansione.jpg")
    with pytest.raises(ConsentRequired):
        contract.review(db, app, doc.id)
    assert fake.calls == []
    contract.review(db, app, doc.id, consents=(Consent("identita", doc.id),))
    assert len(fake.calls) == 1 and "Tigli" not in fake.sent_text()


def test_not_ready_other_profile_and_empty_profile(db: Session, profile: Profile, fake: FakeProvider) -> None:  # noqa: F811
    app = _offer(db, profile)
    for status, message in (("caricato", "ancora leggendo"), ("da_confermare", "conferma"),
                            ("errore", "copia più nitida"), ("da_verificare", "copia più nitida")):
        with pytest.raises(contract.NotReady, match=message):
            contract.review(db, app, _doc(db, profile, status=status).id)
    with pytest.raises(contract.NotReady, match="Tesseract"):
        contract.review(db, app, _doc(db, profile, status="da_verificare", status_message="Installa Tesseract").id)
    with pytest.raises(contract.NotReady, match="testo"):
        contract.review(db, app, _doc(db, profile, "   ").id)
    other = Profile(owner_id=profile.owner_id, name=f"Altro {uuid.uuid4().hex[:12]}")
    db.add(other)
    db.commit()
    with pytest.raises(LookupError):
        contract.review(db, app, _doc(db, other).id)
    assert fake.calls == [] and profile.sheet in (None, {})  # profilo vuoto: nessun errore fin qui
    assert contract.review(db, app, _doc(db, profile).id).items


def test_reading_goes_away_with_document_and_application(db: Session, profile: Profile, fake: FakeProvider) -> None:  # noqa: F811
    app = _offer(db, profile)
    doc = _doc(db, profile)
    contract.review(db, app, doc.id)
    db.delete(doc)
    db.commit()
    assert db.get(ContractReading, app.id) is None and contract.stored(db, app) is None
    fake.responses.append(json.dumps(ANSWER))
    contract.review(db, app, _doc(db, profile).id)
    db.delete(db.get(Application, app.id))
    db.commit()
    assert db.get(ContractReading, app.id) is None
    fake.responses.append(json.dumps(ANSWER))
    last = _offer(db, profile)
    contract.review(db, last, _doc(db, profile).id)
    last_id = last.id
    db.delete(profile)  # con il profilo (e quindi con l'utente) vanno via documento e lettura
    db.commit()
    db.expunge_all()
    assert db.get(ContractReading, last_id) is None
