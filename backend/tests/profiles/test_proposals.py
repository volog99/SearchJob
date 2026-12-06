import json
from datetime import UTC, datetime, timedelta

import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.core import files, tasks
from searchjob.core.vault import vault
from searchjob.documents.ingest import ingest_upload
from searchjob.models import User
from searchjob.profiles import auto_accept
from searchjob.profiles.models import Profile
from searchjob.profiles.proposals import Proposal, accept_proposal, reject_proposal
from searchjob.profiles.sheet import Sheet
from tests.fakes.fake_provider import FakeProvider
from tests.utils.docs import make_pdf

CV_ANSWER = json.dumps({"doc_type": "CV", "category": "lavoro", "expiry": None, "patches": [
    {"op": "add", "path": "work", "value": {"name": "Logistica Nord S.r.l.", "position": "Carrellista", "startDate": "2022-03"}},
    {"op": "update", "path": "basics", "value": {"label": "Carrellista"}}]})


@pytest.fixture()
def setup(db: Session, tmp_path, monkeypatch):  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    db.exec(delete(tasks.Task))  # type: ignore[call-overload]  (isola dai task lasciati da altri test)
    for table in (AiCall, RoleSetting, ProviderConnection, Proposal):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name="Marco", sheet={})  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    db.refresh(profile)
    fake = FakeProvider([CV_ANSWER] * 5)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    monkeypatch.setattr(auto_accept, "enabled", lambda session: False)  # qui si prova la conferma a mano
    return profile, fake


def _proposals(db: Session, profile: Profile) -> list[Proposal]:
    return list(db.exec(select(Proposal).where(Proposal.profile_id == profile.id)).all())


def test_cv_analysis_creates_pending_proposals(db: Session, setup) -> None:  # type: ignore[no-untyped-def]
    profile, _ = setup
    doc = ingest_upload(db, profile, "cv.pdf", make_pdf(["Marco Bianchi", "Carrellista Logistica Nord"]))
    tasks.run_pending(ignore_schedule=True)
    tasks.run_pending(ignore_schedule=True)
    db.refresh(doc)
    assert doc.status == "analizzato" and doc.category == "lavoro" and doc.doc_type == "CV"
    props = _proposals(db, profile)
    assert len(props) == 2 and all(p.status == "in_attesa" for p in props)


def test_identity_document_never_sent_to_runner(db: Session, setup) -> None:  # type: ignore[no-untyped-def]
    profile, fake = setup
    doc = ingest_upload(db, profile, "ci.pdf", make_pdf(["REPUBBLICA ITALIANA", "CARTA D'IDENTITA'", "Cognome BIANCHI"]))
    tasks.run_pending(ignore_schedule=True)
    tasks.run_pending(ignore_schedule=True)
    db.refresh(doc)
    assert fake.calls == [] and doc.category == "identita" and doc.doc_type == "Carta d'identità"


def test_accept_applies_patch_reject_does_not(db: Session, setup) -> None:  # type: ignore[no-untyped-def]
    profile, _ = setup
    ingest_upload(db, profile, "cv.pdf", make_pdf(["CV di prova"]))
    tasks.run_pending(ignore_schedule=True)
    tasks.run_pending(ignore_schedule=True)
    work, basics = sorted(_proposals(db, profile), key=lambda p: p.patch["path"], reverse=True)
    accept_proposal(db, work)
    reject_proposal(db, basics)
    db.refresh(profile)
    sheet = Sheet.model_validate(profile.sheet)
    assert sheet.work[0].name == "Logistica Nord S.r.l." and sheet.basics.label is None
    assert work.status == "accettata" and basics.status == "rifiutata"


def test_conflicting_patch_stored_with_conflict(db: Session, setup) -> None:  # type: ignore[no-untyped-def]
    profile, _ = setup
    profile.sheet = {"work": [{"name": "Logistica Nord srl", "position": "Carrellista", "startDate": "2021-01"}]}
    db.add(profile)
    db.commit()
    ingest_upload(db, profile, "cv.pdf", make_pdf(["CV con date diverse"]))
    tasks.run_pending(ignore_schedule=True)
    tasks.run_pending(ignore_schedule=True)
    work = next(p for p in _proposals(db, profile) if p.patch["path"] == "work")
    assert work.conflict and work.conflict[0]["path"] == "work/0"


def test_ai_unavailable_marks_document_da_verificare(db: Session, setup) -> None:  # type: ignore[no-untyped-def]
    profile, _ = setup
    db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
    db.commit()
    doc = ingest_upload(db, profile, "cv2.pdf", make_pdf(["Senza AI"]))
    tasks.run_pending(ignore_schedule=True)
    tasks.run_pending(ignore_schedule=True)
    db.refresh(doc)
    assert doc.status == "da_verificare" and "nessuna ai collegata" in (doc.status_message or "").lower()


def test_twenty_accepts_queue_one_postponed_check(db: Session, setup) -> None:  # type: ignore[no-untyped-def]
    profile, _ = setup
    props = [Proposal(profile_id=profile.id, patch={"op": "add", "path": "work",
                                                    "value": {"name": f"Azienda {i}", "position": "Magazziniere"}})
             for i in range(20)]
    db.add_all(props)
    db.commit()
    for proposal in props:
        accept_proposal(db, proposal)
    checks = [t for t in db.exec(select(tasks.Task).where(tasks.Task.kind == "profile.checks")).all()
              if t.payload.get("profile_id") == str(profile.id)]
    assert len(checks) == 1 and checks[0].status == "queued"
    run_after = checks[0].run_after if checks[0].run_after.tzinfo else checks[0].run_after.replace(tzinfo=UTC)
    assert run_after > datetime.now(UTC) + timedelta(seconds=2)  # parte qualche secondo dopo l'ultima
    assert tasks.run_pending(lane="background") == 0  # non ancora: si aspetta la fine delle accettazioni


def test_attestato_campi_nuovi_solo_se_scritti_nel_documento(db: Session, setup, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """F37 e regola «l'AI non inventa»: durata, esito e numero che non stanno nel testo si scartano."""
    profile, _ = setup
    answer = json.dumps({"doc_type": "Attestato", "category": "formazione", "expiry": None, "patches": [
        {"op": "add", "path": "attestati", "value": {
            "nome": "Addetto antincendio", "durata": "4 ore", "esito": "positivo", "numero": "FSB-9999",
            "ente": "Formazione Sicura"}}]})
    monkeypatch.setattr(runner, "provider_factory", lambda conn: FakeProvider([answer] * 3))
    doc = ingest_upload(db, profile, "att.pdf", make_pdf([
        "Attestato di frequenza", "Corso Addetto antincendio della durata di 4 ore", "Esito: Positivo",
        "Formazione Sicura"]))
    tasks.run_pending(ignore_schedule=True)
    tasks.run_pending(ignore_schedule=True)
    db.refresh(doc)
    value = _proposals(db, profile)[0].patch["value"]
    assert value["durata"] == "4 ore" and value["esito"] == "positivo"
    assert "numero" not in value  # «FSB-9999» non c'è nel documento: inventato
    assert value["nome"] == "Addetto antincendio"


def test_grounded_confronto() -> None:
    from searchjob.profiles.proposals import grounded

    text = "Corso di  4 ORE\nattestato n. fsb-2022-0418"
    assert grounded("4 ore", text) and grounded("FSB-2022-0418", text)
    assert not grounded("8 ore", text) and not grounded("FSB-9999", text)
    assert not grounded("", text)


def test_grounded_parole_intere_non_sottostringa() -> None:
    """R7b (critico): «4 ore» non è «14 ore» né «24 ore»; «0418» non è dentro «20418»."""
    from searchjob.profiles.proposals import grounded

    assert not grounded("4 ore", "Corso della durata di 14 ore")
    assert not grounded("4 ore", "durata 24 ore")
    assert not grounded("0418", "numero 20418")
    assert grounded("4 ore", "durata di 4 ore.") and grounded("4 ore", "durata: (4 ore)")
    assert grounded("FSB-2022-0418", "n. fsb-2022-0418, rilasciato")


def test_attestato_update_con_indice_ha_la_stessa_guardia() -> None:
    from searchjob.profiles.proposals import _only_written

    out = _only_written("attestati/2", {"durata": "9 ore", "nome": "Corso"}, "Corso di 4 ore")
    assert out == {"nome": "Corso"}
    assert _only_written("attestati", {"durata": "9 ore"}, "") == {}  # testo vuoto: niente passa


def test_attestato_campi_scartati_lasciano_la_nota(db: Session, setup, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """R7b: durata, esito e numero non trovati nel testo letto non entrano, e l'utente lo legge."""
    profile, _ = setup
    answer = json.dumps({"doc_type": "Attestato", "category": "formazione", "expiry": None, "patches": [
        {"op": "add", "path": "attestati", "value": {"nome": "Antincendio", "durata": "4 ore", "numero": "X-1"}}]})
    monkeypatch.setattr(runner, "provider_factory", lambda conn: FakeProvider([answer] * 3))
    doc = ingest_upload(db, profile, "att.pdf", make_pdf([
        "Attestato di frequenza", "Corso Addetto antincendio della durata di 14 ore", "Esito: Positivo",
        "Formazione Sicura"]))
    tasks.run_pending(ignore_schedule=True)
    tasks.run_pending(ignore_schedule=True)
    db.refresh(doc)
    assert doc.status == "analizzato"
    assert doc.status_message == "Durata e Numero: non trovato nel testo letto, non l'ho aggiunto"
    assert "durata" not in _proposals(db, profile)[0].patch["value"]


def test_testo_vuoto_scarta_tutto_e_lo_dice() -> None:
    from searchjob.profiles.proposals import _only_written, unwritten_note

    dropped: list[str] = []
    assert _only_written("attestati", {"durata": "4 ore", "nome": "X"}, "", dropped) == {"nome": "X"}
    assert dropped == ["durata"]
    assert unwritten_note(["durata"]) == "Durata: non trovato nel testo letto, non l'ho aggiunto"


def test_nessuna_ai_collegata_messaggio_chiaro_senza_due_punti_doppi(db: Session, setup, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """R7b (critico, #14): il testo che l'utente vede non è un errore tecnico con «due punti» doppi."""
    from searchjob.ai.runner import AllModelsFailed

    profile, _ = setup

    def fail(*_a, **_k):  # type: ignore[no-untyped-def]
        raise AllModelsFailed(["Nessun provider AI collegato: aggiungine uno in Impostazioni"])

    monkeypatch.setattr("searchjob.profiles.proposals.run_role", fail)
    doc = ingest_upload(db, profile, "x.pdf", make_pdf(["Curriculum", "Marco Bianchi", "Magazziniere", "Bergamo"]))
    tasks.run_pending(ignore_schedule=True)
    tasks.run_pending(ignore_schedule=True)
    db.refresh(doc)
    assert doc.status == "da_verificare"
    assert doc.status_message == ("Nessuna AI collegata: collegane una in Impostazioni › Intelligenza artificiale "
                                  "per leggere i dati di questo documento.")
