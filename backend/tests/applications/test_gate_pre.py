"""Cancello prima dell'invio da solo (spec dell'invio §6.1 punti 1–5, §6.3, §6.6): controlli, claim e limiti.

Solo dati finti; nessuna rete (il controllo del link è finto)."""

import threading
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlmodel import Session, select

from searchjob.applications import claims, gate, selector
from searchjob.applications import quick_apply as qa
from searchjob.applications.claims import SendClaim
from searchjob.applications.models import Application
from searchjob.applications.preview import Preview
from searchjob.core.config import settings
from searchjob.core.db import engine
from searchjob.jobs.models import Job, JobMatch
from searchjob.models import User
from searchjob.profiles.delete import delete_profile
from searchjob.profiles.models import Profile


@pytest.fixture(autouse=True)
def _link_alive(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(qa, "link_checker", lambda url: True)


@pytest.fixture()
def all_pieces(monkeypatch: pytest.MonkeyPatch) -> None:
    """Come dopo I11: tutti i pezzi registrati, così si arriva al claim. Il Selezionatore (punto 7) dice sì: i suoi
    casi sono in `test_gate_pre_material.py`."""
    monkeypatch.setattr(gate, "REGISTERED_PIECES", gate.REQUIRED_PIECES)
    monkeypatch.setattr(selector, "judge", lambda session, profile_id, payload: selector.Judgement(8, (), False))


def _profile(db: Session, **fields: object) -> Profile:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    fields.setdefault("sheet", {"basics": {"name": "Lucia Finta"}})  # vuoto: fermato prima (test_auto_send_switch)
    p = Profile(owner_id=owner.id, name=f"Cancello {uuid.uuid4().hex[:12]}", **fields)
    db.add(p)
    db.commit()
    return p


def _app(db: Session, p: Profile, company: str = "Ditta Finta", *, status: str = "anteprima", raw: str = "",
         url: str | None = None, scam: list[str] | None = None, fingerprint: int | None = None,
         sent_at: datetime | None = None) -> Application:
    job = Job(profile_id=p.id, status="pronto", raw_text=raw, url=url, fingerprint=fingerprint,
              data={"title": f"Magazziniere {uuid.uuid4().hex[:12]}", "company": company})
    db.add(job)
    db.flush()
    db.add(JobMatch(job_id=job.id, profile_id=p.id, score=90, scam_flags=scam or []))
    app = Application(profile_id=p.id, job_id=job.id, channel="email", status=status, sent_at=sent_at)
    db.add(app)
    db.commit()
    return app


def _shown(channel: str = "email", recipient: str = "hr@ditta-finta.example", **extra: object) -> Preview:
    return Preview(id=uuid.uuid4(), channel=channel, recipient=recipient, subject="Candidatura",
                   body="Gentili responsabili, …", attachments=["CV.pdf"], **extra)  # type: ignore[arg-type]


def _claims(db: Session, p: Profile) -> list[SendClaim]:
    db.expire_all()
    return list(db.exec(select(SendClaim).where(SendClaim.profile_id == p.id)).all())


# --- punti 1–5 (solo letture) ---

def test_dead_link_blocks(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    p = _profile(db)
    monkeypatch.setattr(qa, "link_checker", lambda url: False)
    v = gate.pre(db, p, _app(db, p, url="https://lavoro.example/annuncio/1"), _shown())
    assert (v.ok, v.code, v.reasons) == (False, "annuncio_sparito", (gate.DEAD_STOP,))


def test_scam_blocks_always(db: Session) -> None:
    p = _profile(db)
    v = gate.pre(db, p, _app(db, p, scam=["Chiede soldi"]), _shown())
    assert (v.ok, v.code) == (False, "truffa")


def test_excluded_company_blocks(db: Session) -> None:
    p = _profile(db, preferences={"companies_excluded": ["Ditta Antipatica"]})
    v = gate.pre(db, p, _app(db, p, "Ditta Antipatica S.r.l."), _shown())
    assert not v.ok and "Esclusa" in v.reasons[0] and v.code == "azienda_esclusa"


def test_an_earlier_application_does_not_exclude_for_ever(db: Session, all_pieces: None) -> None:
    """Falso positivo di `excluded`: una candidatura di 40 giorni fa alla stessa azienda non la esclude per sempre."""
    p = _profile(db)
    _app(db, p, status="inviata", sent_at=datetime.now(UTC) - timedelta(days=40))
    assert gate.pre(db, p, _app(db, p), _shown()).ok


@pytest.mark.parametrize("path", ["email", "modulo", "riprova"])
def test_identity_document_blocks_on_every_path(db: Session, path: str) -> None:
    p = _profile(db)
    if path == "email":  # documento allegato all'email
        app, shown = _app(db, p), _shown(identity_document_ids=[uuid.uuid4()], kinds=["cv", "identita"])
    elif path == "modulo":  # il modulo lo chiede nel testo dell'annuncio
        app = _app(db, p, raw="Allegare scansione del documento d'identità al modulo")
        shown = _shown("form", "https://ats.example/candidati", kinds=["cv", "lettera"])
    else:  # «Riprova»: l'anteprima rifatta porta i documenti scelti la volta prima
        app, shown = _app(db, p, status="serve_intervento"), _shown(kinds=["cv", "identita"])
    v = gate.pre(db, p, app, shown)
    assert (v.ok, v.code, v.reasons) == (False, "documento_identita", (gate.ID_STOP,))
    assert _claims(db, p) == []  # un blocco non tiene occupata l'azienda


def test_identity_false_positive(db: Session, all_pieces: None) -> None:
    """Un annuncio che parla di documenti, ma non d'identità, non blocca."""
    p = _profile(db)
    assert gate.pre(db, p, _app(db, p, raw="Richiesta patente B; documenti di trasporto da compilare"), _shown()).ok


def test_without_company_name_blocks(db: Session) -> None:
    p = _profile(db)
    v = gate.pre(db, p, _app(db, p, ""), _shown())
    assert (v.ok, v.code, v.reasons) == (False, "altro", (gate.NO_COMPANY,))


def test_preferred_company_waits_for_the_boss(db: Session, monkeypatch: pytest.MonkeyPatch, all_pieces: None) -> None:
    p = _profile(db)
    monkeypatch.setattr(gate.companies, "preferred", lambda session, profile, company: True)
    v = gate.pre(db, p, _app(db, p), _shown())
    assert (v.ok, v.needs_confirmation, v.code) == (True, True, "azienda_preferita")
    assert not gate.may_send(v) and _claims(db, p) == []


def test_missing_piece_never_gives_the_go_ahead(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gate, "REGISTERED_PIECES", gate.REQUIRED_PIECES - {"accensione"})  # un pezzo manca
    p = _profile(db)  # profilo vuoto: nessun errore, solo un blocco con il motivo
    v = gate.pre(db, p, _app(db, p), _shown())
    assert not gate.may_send(v) and v.code == "altro" and _claims(db, p) == []


# --- claim (punto 4) ---

def test_same_company_twice_in_one_round_sends_once(db: Session, all_pieces: None) -> None:
    p = _profile(db)
    first = _app(db, p, "Ditta Finta S.r.l.")
    assert gate.pre(db, p, first, _shown()).ok
    first.status, first.sent_at = "inviata", datetime.now(UTC)  # partita; nello stesso giro arriva la seconda
    db.add(first)
    db.commit()
    second = _app(db, p, "Ditta Finta")
    v = gate.pre(db, p, second, _shown())
    # il motivo della finestra di attesa, non quello dell'indice unico («già in corso»): la prima è partita, e
    # l'indice da solo non vedrebbe nomi simili né candidature senza claim (errori-i1a, I1a-6)
    wait = gate.limits_for(db).company_wait_days
    assert (v.ok, v.code, v.reasons) == (False, "limite", (claims.busy_reason("Ditta Finta", wait),))
    assert [c.application_id for c in _claims(db, p)] == [first.id]


def test_same_application_twice_is_not_retaken(db: Session, all_pieces: None) -> None:
    p = _profile(db)
    app = _app(db, p)
    assert gate.pre(db, p, app, _shown()).ok
    assert not gate.pre(db, p, app, _shown()).ok  # un task che riparte non lo riprende
    assert len(_claims(db, p)) == 1


def test_another_company_is_free(db: Session, all_pieces: None) -> None:
    p = _profile(db)
    assert gate.pre(db, p, _app(db, p, "Ditta Finta"), _shown()).ok
    assert gate.pre(db, p, _app(db, p, "Officine Inventate"), _shown()).ok


@pytest.mark.parametrize(("status", "days", "busy"), [
    ("anteprima", 2, True), ("preparazione", 2, True), ("in_compilazione", 2, True), ("pronta", 2, True),
    ("anteprima", 40, False), ("serve_intervento", 2, False),
])
def test_applications_in_progress_hold_the_company(db: Session, all_pieces: None, status: str, days: int,
                                                   busy: bool) -> None:
    p = _profile(db)
    other = _app(db, p, status=status)
    other.updated_at = datetime.now(UTC) - timedelta(days=days)
    db.add(other)
    db.commit()
    assert gate.pre(db, p, _app(db, p), _shown()).ok is not busy


def test_sent_in_the_window_holds_the_company(db: Session, all_pieces: None) -> None:
    p = _profile(db)
    _app(db, p, status="inviata", sent_at=datetime.now(UTC) - timedelta(days=10))
    assert not gate.pre(db, p, _app(db, p), _shown()).ok


def test_same_posting_on_another_portal_with_another_name(db: Session, all_pieces: None) -> None:
    p = _profile(db)
    _app(db, p, "Ditta Finta", status="anteprima", fingerprint=123456789)
    assert not gate.pre(db, p, _app(db, p, "Agenzia Esempio per conto terzi", fingerprint=123456789 ^ 0b11),
                        _shown()).ok
    assert gate.pre(db, p, _app(db, p, "Officine Inventate", fingerprint=987654321), _shown()).ok


def test_expired_claim_is_switched_off(db: Session, all_pieces: None) -> None:
    p = _profile(db)
    old = _app(db, p, status="inviata", sent_at=datetime.now(UTC) - timedelta(days=31))
    db.add(SendClaim(profile_id=p.id, application_id=old.id, company_norm="ditta finta",
                     created_at=datetime.now(UTC) - timedelta(days=31)))
    db.commit()
    app = _app(db, p)
    assert gate.pre(db, p, app, _shown()).ok
    assert {(c.application_id, c.active) for c in _claims(db, p)} == {(old.id, False), (app.id, True)}


@pytest.mark.parametrize("names", [("Ditta Finta Uno", "Ditta Finta Uno"),  # stesso nome: c'è anche l'indice unico
                                   ("Ditta Finta Uno", "Ditta Fintta Uno")])  # simili, con un refuso: solo BEGIN IMMEDIATE
def test_two_processes_take_the_company_once(db: Session, monkeypatch: pytest.MonkeyPatch,
                                             names: tuple[str, str]) -> None:
    """Due processi leggono «azienda libera» nello stesso istante: senza la scrittura presa prima di leggere,
    con due nomi diversi ma simili passerebbero tutti e due (l'indice unico vede solo il nome uguale)."""
    from searchjob.companies import normalize_name

    p = _profile(db)
    apps = [_app(db, p, name, status="serve_intervento") for name in names]
    ids, pid = [a.id for a in apps], p.id  # letti qui: i thread non toccano gli oggetti di `db`
    out: list[str | None] = []
    both_read = threading.Barrier(2, timeout=2)
    real = claims._occupied

    def occupied_then_wait(*args, **kwargs):  # type: ignore[no-untyped-def]
        busy = real(*args, **kwargs)
        try:
            both_read.wait()  # con BEGIN IMMEDIATE l'altro processo è fermo prima di leggere: l'attesa scade
        except threading.BrokenBarrierError:
            pass
        return busy

    monkeypatch.setattr(claims, "_occupied", occupied_then_wait)

    def take(app_id: uuid.UUID, name: str) -> None:
        with Session(engine) as s:
            out.append(claims.take(s, profile_id=pid, app_id=app_id, company=name, company_norm=normalize_name(name),
                                   fingerprint=None, host="ditta.example", wait_days=30))

    threads = [threading.Thread(target=take, args=pair) for pair in zip(ids, names, strict=True)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    assert sum(r is None for r in out) == 1 and len(out) == 2
    assert len(_claims(db, p)) == 1


def test_release_frees_the_company(db: Session, all_pieces: None) -> None:
    p = _profile(db)
    first = _app(db, p)
    assert gate.pre(db, p, first, _shown()).ok
    first.status = "serve_intervento"  # l'invio non è partito
    db.add(first)
    db.commit()
    claims.release(db, first.id)
    assert gate.pre(db, p, _app(db, p), _shown()).ok


def test_claims_go_away_with_the_profile(db: Session, all_pieces: None) -> None:
    p = _profile(db)
    _profile(db)  # un altro profilo dello stesso utente: l'ultimo non si cancella
    assert gate.pre(db, p, _app(db, p), _shown()).ok
    pid = p.id
    delete_profile(db, p, p.name)
    db.expire_all()
    assert db.exec(select(SendClaim).where(SendClaim.profile_id == pid)).all() == []


# --- ritmo per sito e ore permesse (§6.3, §4.1) ---

def test_pace_per_site(db: Session, all_pieces: None) -> None:
    p = _profile(db)
    first = _app(db, p, "Ditta Finta")
    assert gate.pre(db, p, first, _shown("form", "https://www.ats.example/lavora")).ok
    now = datetime.now(UTC)
    wait = claims.pace_wait(db, p.id, "ats.example", 20, now=now + timedelta(minutes=5))
    assert wait is not None and timedelta(minutes=14) < wait <= timedelta(minutes=15)
    assert claims.pace_wait(db, p.id, "ats.example", 20, now=now + timedelta(minutes=21)) is None
    assert claims.pace_wait(db, p.id, "altro.example", 20, now=now) is None
    assert claims.pace_wait(db, p.id, "ats.example", 20, app_id=first.id, now=now) is None  # il proprio non conta


@pytest.mark.parametrize(("when", "allowed"), [
    ((7, 9, 0), True),  # lunedì
    ((7, 7, 59), False),
    ((7, 19, 0), False),
    ((11, 18, 59), True),  # venerdì
    ((12, 10, 0), False),  # sabato
    ((13, 10, 0), False),  # domenica
])
def test_allowed_hours(when: tuple[int, int, int], allowed: bool) -> None:
    from searchjob.core.clock import ROME

    day, hour, minute = when
    assert gate.in_hours(gate.DEFAULT_LIMITS, datetime(2026, 12, day, hour, minute, tzinfo=ROME)) is allowed
    utc = datetime(2026, 12, 7, 7, 30, tzinfo=UTC)  # 8:30 a Roma: conta l'ora di Roma, non quella UTC
    assert gate.in_hours(gate.DEFAULT_LIMITS, utc)


def test_limits_come_from_one_place(db: Session) -> None:
    from searchjob.settings.service import update_settings

    update_settings(db, {"auto_apply_min_vote": 9, "auto_apply_daily_cap": 1}, log=False)
    try:
        assert gate.limits_for(db) == gate.SendLimits(min_vote=9, daily_cap=1, per_site_gap_min=20,
                                                      company_wait_days=30, hours=(8, 19))
    finally:
        update_settings(db, {"auto_apply_min_vote": None, "auto_apply_daily_cap": None}, log=False)
