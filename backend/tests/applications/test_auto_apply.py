"""«Da solo» (flusso 8, invio diretto, decisione del capo del 07/12/2026): il motore prepara e invia senza chiedere.

Solo provider e connettori finti (`tests/fakes`): nessun invio reale."""

import dataclasses
import threading
import uuid

import pytest
from sqlmodel import Session, select

from searchjob.applications import (
    auto_apply,
    claims,
    gate,
    preview,
    privacy_note,
    selector,
)
from searchjob.applications import quick_apply as qa
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.core.db import engine
from searchjob.cv import FidelityError
from searchjob.jobs import min_score_for_vote
from searchjob.jobs.models import Job, JobMatch
from searchjob.notifications.models import Notification
from searchjob.profiles.models import Profile
from searchjob.settings.service import update_settings
from tests.applications import test_quick_apply as _quick

env = _quick.env  # la stessa preparazione di «Candidatura veloce»
_account = _quick._account


@pytest.fixture(autouse=True)
def _restore_settings(db: Session):  # type: ignore[no-untyped-def]
    """Le impostazioni sono condivise tra i test: «Da solo» e i suoi limiti tornano ai valori di serie."""
    yield
    update_settings(db, {"auto_apply": None, "auto_apply_daily_cap": None, "auto_apply_min_vote": None}, log=False)


@pytest.fixture(autouse=True)
def _engine_on(monkeypatch):  # type: ignore[no-untyped-def]
    """Il motore come sarà dopo I11 (tutti i pezzi, spec dell'invio §6.3), in un'ora permessa. Lo stato di oggi
    (pezzi mancanti: nulla si prepara né parte) lo provano i test qui sotto, che tolgono i pezzi."""
    monkeypatch.setattr(gate, "REGISTERED_PIECES", gate.REQUIRED_PIECES)
    monkeypatch.setattr(gate, "in_hours", lambda limits, now=None: True)
    # il Selezionatore (punto 7) dice sì; i casi in cui dice no sono qui sotto e in `test_gate_pre_material.py`
    monkeypatch.setattr(selector, "judge", lambda session, profile_id, payload: selector.Judgement(8, (), False))


def _job(db: Session, profile: Profile, score: int, raw: str = "Cercasi carrellista") -> Job:
    """Un'azienda diversa per annuncio: la stessa azienda riceve una sola candidatura ogni 30 giorni (§6.1)."""
    job = Job(profile_id=profile.id, status="pronto", raw_text=raw,
              data={"title": f"Ruolo {uuid.uuid4().hex[:12]}", "company": f"Azienda {uuid.uuid4().hex[:12]}",
                    "apply_channel": "email", "apply_email": "hr@azienda.it"})
    db.add(job)
    db.flush()
    db.add(JobMatch(job_id=job.id, profile_id=profile.id, score=score))
    db.commit()
    return job


def _ready(env, **changes):  # type: ignore[no-untyped-def]
    db = env["db"]
    _account(db, env["profile"].owner_id)
    update_settings(db, {"auto_apply": True, **changes})
    return db, env["profile"], env["mail"]


def _kinds(db: Session, app: Application) -> list[str]:
    return [e.kind for e in db.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id))]


def test_spento_di_serie_non_invia_nulla(env):  # type: ignore[no-untyped-def]
    db, profile, mail = env["db"], env["profile"], env["mail"]
    _account(db, profile.owner_id)
    assert auto_apply.send_due(db, profile) == []
    assert db.exec(select(Application).where(Application.profile_id == profile.id)).all() == [] and mail.sent == []


@pytest.mark.parametrize("zeroed", ["auto_apply_min_vote", "auto_apply_daily_cap"])
def test_acceso_con_voto_o_tetto_a_zero_non_invia_nulla(env, zeroed):  # type: ignore[no-untyped-def]
    """Uno zero salvato (le Impostazioni chiedono almeno 1) non diventa il valore di serie: «Da solo» resta fermo.
    Lo spento di serie lo ferma già `gate.auto_send_enabled`, che legge lo stesso interruttore (errori-i1a, I1a-7)."""
    db, profile, mail = _ready(env)
    cfg = auto_apply._live_settings(db)
    setattr(cfg, zeroed, 0)
    db.add(cfg)
    db.commit()
    assert auto_apply.send_due(db, profile) == [] and mail.sent == []


def test_valori_di_serie_prudenti(db: Session):  # type: ignore[no-untyped-def]
    from searchjob.settings.models import AppSettings

    cfg = AppSettings()
    assert (cfg.auto_apply, cfg.auto_apply_daily_cap, cfg.auto_apply_min_vote) == (False, 3, 8)
    assert (cfg.auto_apply_daily_cap, cfg.auto_apply_min_vote) == (gate.DEFAULT_LIMITS.daily_cap,
                                                                   gate.DEFAULT_LIMITS.min_vote)
    # clic manuale (§6.3, scelta 2A): 3 al giorno e voto 8 sulla scala 0–100
    assert (cfg.daily_apply_cap, cfg.min_apply_score) == (3, min_score_for_vote(8))


def test_acceso_invia_subito_e_lascia_registro_e_notifica(env):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env)
    out = auto_apply.send_due(db, profile)
    assert [a.status for a in out] == ["inviata"] and len(mail.sent) == 1  # parte subito, senza «Conferma»
    kinds = _kinds(db, out[0])
    assert auto_apply.EVENT in kinds and "inviata" in kinds  # nel registro, con l'ora dell'evento
    assert out[0].sent_at is not None and out[0].sent_by == "da_solo"  # «Andamento»: partita da sola
    assert any(n.kind == "candidatura_inviata" for n in db.exec(select(Notification)))
    assert auto_apply.send_due(db, profile) == [] and len(mail.sent) == 1  # un secondo giro non ripete


def test_un_solo_segno_per_annuncio(env):  # type: ignore[no-untyped-def]
    db, profile, _mail = _ready(env)
    app = auto_apply.send_due(db, profile)[0]
    auto_apply._mark(db, app)  # richiamato: non raddoppia il conto del tetto
    assert _kinds(db, app).count(auto_apply.EVENT) == 1


def test_voto_minimo_e_tetto_giornaliero(env):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env, auto_apply_daily_cap=1)
    _job(db, profile, 60)  # voto 6, sotto il minimo 8
    _job(db, profile, 90)
    out = auto_apply.send_due(db, profile)
    assert len(out) == 1 and len(mail.sent) == 1  # il tetto è 1: la migliore (90)
    assert out[0].job_id != env["job"].id


def test_il_tetto_vale_anche_con_passate_concorrenti(env):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env, auto_apply_daily_cap=2)
    _job(db, profile, 90)
    _job(db, profile, 85)  # con quello di `env`: 3 annunci sopra il voto, tetto 2
    pid = profile.id
    results: list[int] = []

    def run() -> None:
        with Session(engine) as s:
            results.append(len(auto_apply.send_due(s, s.get(Profile, pid))))

    threads = [threading.Thread(target=run) for _ in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sum(results) == 2 and len(mail.sent) == 2  # mai più del tetto, anche con lavori in parallelo


def _switch_during_pass(monkeypatch, change: dict[str, object]) -> None:  # type: ignore[no-untyped-def]
    """Dopo il primo invio l'utente cambia le impostazioni da un'altra richiesta, durante la passata."""
    real = auto_apply.send_preview

    def send_then_change(*args, **kwargs):  # type: ignore[no-untyped-def]
        out = real(*args, **kwargs)
        with Session(engine) as other:
            update_settings(other, change, log=False)
        return out

    monkeypatch.setattr(auto_apply, "send_preview", send_then_change)


def test_spegnere_a_meta_passata_ferma_gli_invii_seguenti(env, monkeypatch):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env, auto_apply_daily_cap=5)
    _job(db, profile, 90)
    _job(db, profile, 85)
    _switch_during_pass(monkeypatch, {"auto_apply": False})
    handled = auto_apply.send_due(db, profile)
    assert len(mail.sent) == 1  # il primo era già partito; gli altri due no
    # e nemmeno si preparano: senza il controllo nel ciclo finirebbero «a mano» dal canale (I3), spendendo il giro
    apps = db.exec(select(Application).where(Application.profile_id == profile.id)).all()
    assert len(handled) == 1 and len(apps) == 1


def test_abbassare_il_tetto_a_meta_passata_ferma_gli_invii_seguenti(env, monkeypatch):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env, auto_apply_daily_cap=5)
    _job(db, profile, 90)
    _job(db, profile, 85)
    _switch_during_pass(monkeypatch, {"auto_apply_daily_cap": 1})
    auto_apply.send_due(db, profile)
    assert len(mail.sent) == 1


def test_tetto_della_spesa_ai_ferma_tutto(env, monkeypatch):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env)
    monkeypatch.setattr(auto_apply, "auto_cap_reached", lambda session: True)
    assert auto_apply.send_due(db, profile) == [] and mail.sent == []


def test_voto_o_tetto_mancanti_non_inviano(env):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env)
    for key in ("auto_apply_daily_cap", "auto_apply_min_vote"):
        update_settings(db, {key: 0}, log=False)  # valore vuoto: il motore non parte
        assert auto_apply.send_due(db, profile) == [] and mail.sent == []
        update_settings(db, {key: None}, log=False)


def test_profilo_vuoto_non_rompe(env):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env)
    profile.sheet, profile.contacts = {}, {}
    db.add(profile)
    db.commit()
    out = auto_apply.send_due(db, profile)  # nessun errore
    assert out == [] and mail.sent == []  # fermato prima di preparare (§13): niente token né candidature


def test_switched_off_while_the_selector_reads_no_email_leaves(env, monkeypatch):  # type: ignore[no-untyped-def]
    """Revisione I11: il capo spegne «Da solo» da un'altra richiesta mentre il Selezionatore legge la lettera:
    l'email non parte, la candidatura resta in «Conferma» con il motivo e l'azienda torna libera."""
    db, profile, mail = _ready(env)

    def judge_then_switch_off(session, profile_id, payload):  # type: ignore[no-untyped-def]
        with Session(engine) as other:
            update_settings(other, {"auto_apply": False}, log=False)
        return selector.Judgement(8, (), False)

    monkeypatch.setattr(selector, "judge", judge_then_switch_off)
    out = auto_apply.send_due(db, profile)
    assert mail.sent == []
    assert [(a.status, a.reason) for a in out] == [(preview.KIND, gate.SWITCHED_OFF)]
    db.expire_all()
    assert [c.active for c in db.exec(select(claims.SendClaim).where(
        claims.SendClaim.application_id == out[0].id))] == [False]


def _held_for_the_boss(db: Session, job_id: uuid.UUID, word: str) -> Application:
    """Spec dell'invio §3: «no» → «Serve intervento» con il motivo e la notifica; nessuna preparazione AI e nessun
    segno nel tetto del giorno."""
    app = db.exec(select(Application).where(Application.job_id == job_id)).one()
    assert app.status == "serve_intervento" and word in (app.reason or "") and app.sent_at is None
    assert auto_apply.EVENT not in _kinds(db, app)
    assert any(n.kind == "serve_intervento" and n.link == f"/candidature?app={app.id}"
               for n in db.exec(select(Notification)))
    return app


def test_documento_d_identita_chiesto_non_invia_e_resta_in_conferma(env, monkeypatch):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env, auto_apply_daily_cap=1)
    job = _job(db, profile, 95, "Inviare copia del documento d'identità a hr@azienda.it")
    asked: list[uuid.UUID] = []
    real = auto_apply.quick_apply
    monkeypatch.setattr(auto_apply, "quick_apply", lambda s, p, job_id, **kw: asked.append(job_id) or real(s, p, job_id, **kw))
    out = {a.job_id: a for a in auto_apply.send_due(db, profile)}
    _held_for_the_boss(db, job.id, "identità")
    assert job.id not in asked  # nessun token per prepararla
    assert out[env["job"].id].status == "inviata" and len(mail.sent) == 1  # il tetto (1) resta all'altro annuncio


def test_mai_documenti_d_identita_in_allegato(env, monkeypatch):  # type: ignore[no-untyped-def]
    """Anche se un'anteprima li contenesse, «Da solo» non invia: resta in «Conferma» con il motivo."""
    db, profile, mail = _ready(env)
    real = preview.latest
    monkeypatch.setattr(auto_apply.preview_mod, "latest",
                        lambda s, a: dataclasses.replace(real(s, a), identity_document_ids=[uuid.uuid4()]))  # type: ignore[type-var]
    out = auto_apply.send_due(db, profile)
    assert [a.status for a in out] == [preview.KIND] and mail.sent == []
    assert out[0].reason == auto_apply.ID_STOP
    assert any(n.kind == "serve_intervento" for n in db.exec(select(Notification)))


def test_sospetto_di_truffa_non_invia_e_resta_in_conferma(env, monkeypatch):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env)
    match = db.get(JobMatch, env["job"].id)
    match.scam_flags = ["chiede soldi"]
    db.add(match)
    db.commit()
    monkeypatch.setattr(auto_apply, "quick_apply", _no_ai)
    out = auto_apply.send_due(db, profile)
    assert out == [] and mail.sent == []  # non trattata dal motore: il tetto resta intero
    _held_for_the_boss(db, env["job"].id, "truffa")


def _no_ai(*args, **kwargs):  # type: ignore[no-untyped-def]
    raise AssertionError("un annuncio fermato prima di preparare non spende token")


def test_skipped_before_preparing_without_mark_or_tokens(env, monkeypatch):  # type: ignore[no-untyped-def]
    """Azienda già occupata, esclusa, sospetto di truffa, identità chiesta: nessun `quick_apply` e nessun segno nel
    tetto; il posto resta all'annuncio dopo (revisione I1a)."""
    db, profile, mail = _ready(env, auto_apply_daily_cap=1)
    busy = _job(db, profile, 99)
    db.add(Application(profile_id=profile.id, job_id=_job(db, profile, 10).id, status=preview.KIND))  # stessa azienda
    db.commit()
    other = db.exec(select(Application).where(Application.profile_id == profile.id)).first()
    job_of_other = db.get(Job, other.job_id)  # type: ignore[union-attr]
    job_of_other.data = {**job_of_other.data, "company": busy.data["company"]}  # type: ignore[union-attr]
    excluded = _job(db, profile, 98)
    profile.preferences = {"companies_excluded": [excluded.data["company"]]}
    db.add_all([job_of_other, profile])  # type: ignore[list-item]
    db.commit()
    asked: list[uuid.UUID] = []
    real = auto_apply.quick_apply
    monkeypatch.setattr(auto_apply, "quick_apply", lambda s, p, job_id, **kw: asked.append(job_id) or real(s, p, job_id, **kw))
    out = auto_apply.send_due(db, profile)
    assert asked == [env["job"].id] and [a.job_id for a in out] == [env["job"].id] and len(mail.sent) == 1
    for skipped in (busy, excluded):
        assert db.exec(select(Application).where(Application.job_id == skipped.id)).first() is None


def test_fedelta_fallita_non_invia_quel_solo_annuncio(env, monkeypatch):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env)
    bad = _job(db, profile, 99)
    real = qa.prepare_material

    def maybe_fail(session, prof, job, variant=None):  # type: ignore[no-untyped-def]
        if job.id == bad.id:
            raise FidelityError([])
        return real(session, prof, job, variant)

    monkeypatch.setattr(qa, "prepare_material", maybe_fail)
    out = {a.job_id: a for a in auto_apply.send_due(db, profile)}
    assert out[bad.id].status == "serve_intervento" and "fedeltà" in (out[bad.id].reason or "")
    assert out[env["job"].id].status == "inviata"  # l'errore resta su quell'annuncio
    assert len(mail.sent) == 1


def test_invio_che_non_parte_torna_in_conferma_con_il_motivo(env, monkeypatch):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env)
    monkeypatch.setattr(auto_apply, "send_preview", lambda s, p, a, pid, **kw: _quick_back(s, a))
    out = auto_apply.send_due(db, profile)
    assert [a.status for a in out] == [preview.KIND] and out[0].reason == "Sblocca la cassaforte" and mail.sent == []
    assert any(n.kind == "serve_intervento" for n in db.exec(select(Notification)))


def _quick_back(session: Session, app: Application) -> Application:
    app.reason = "Sblocca la cassaforte"
    return app


def test_errore_imprevisto_su_un_annuncio_non_ferma_gli_altri(env, monkeypatch):  # type: ignore[no-untyped-def]
    db, profile, _mail = _ready(env)
    bad = _job(db, profile, 99)
    real = auto_apply.quick_apply

    def boom(session, prof, job_id, **kw):  # type: ignore[no-untyped-def]
        if job_id == bad.id:
            raise RuntimeError("guasto")
        return real(session, prof, job_id, **kw)

    monkeypatch.setattr(auto_apply, "quick_apply", boom)
    out = auto_apply.send_due(db, profile)
    assert [a.job_id for a in out] == [env["job"].id]


@pytest.mark.parametrize("where", ["before_prepare", "_hand_over"])
def test_a_malformed_posting_before_preparing_does_not_stop_the_round(env, monkeypatch, where):  # type: ignore[no-untyped-def]
    """Un annuncio rotto nei controlli prima di preparare resta su quell'annuncio: gli altri partono lo stesso."""
    db, profile, mail = _ready(env)
    bad = _job(db, profile, 99, "Inviare copia del documento d'identità")  # per arrivare anche a `_hand_over`
    real_check, real_hand = gate.before_prepare, auto_apply._hand_over

    def check(session, prof, job):  # type: ignore[no-untyped-def]
        if where == "before_prepare" and job.id == bad.id:
            raise ValueError("annuncio rotto")
        return real_check(session, prof, job)

    def hand(session, prof, job, verdict):  # type: ignore[no-untyped-def]
        if job.id == bad.id:
            raise ValueError("annuncio rotto")
        return real_hand(session, prof, job, verdict)

    monkeypatch.setattr(gate, "before_prepare", check)
    monkeypatch.setattr(auto_apply, "_hand_over", hand)
    out = auto_apply.send_due(db, profile)
    assert [a.job_id for a in out] == [env["job"].id] and len(mail.sent) == 1


def test_dopo_la_ricerca_si_accoda_solo_se_acceso(env, monkeypatch):  # type: ignore[no-untyped-def]
    from searchjob.core import tasks
    from searchjob.jobs import search

    db, profile = env["db"], env["profile"]
    sent: list[str] = []
    monkeypatch.setattr(tasks, "submit", lambda kind, payload, **kw: sent.append(kind))
    monkeypatch.setattr(search, "run_search", lambda s, p, *a: type("R", (), {
        "id": uuid.uuid4(), "status": "completata", "collected": 1, "errors": []})())
    monkeypatch.setattr(search, "_save_labels", lambda *a: None)
    monkeypatch.setattr(search, "_precompute_commute", lambda *a: None)
    search.run_search_task({"profile_id": str(profile.id)})
    assert "autoapply.prepare" not in sent  # spento di serie
    update_settings(db, {"auto_apply": True})
    search.run_search_task({"profile_id": str(profile.id)})
    assert "autoapply.prepare" in sent


# --- interruttore dell'invio automatico, cancello e limiti (spec dell'invio §4.1, §6.1, §6.3; tappa I1a) ---

def _spy(monkeypatch, calls: list[str]) -> None:  # type: ignore[no-untyped-def]
    """Registra ogni chiamata a ciò che prepara o invia (un'eccezione la inghiottirebbe il giro di `send_due`)."""
    for owner, name in ((auto_apply, "quick_apply"), (auto_apply, "send_preview"), (qa, "deliver_email"),
                        (gate, "pre")):
        monkeypatch.setattr(owner, name, lambda *a, _n=name, **kw: calls.append(_n))


@pytest.mark.parametrize("pieces", [frozenset(), gate.REQUIRED_PIECES - {"accensione"},
                                    gate.REQUIRED_PIECES - {"gate_final"}])
def test_with_a_missing_piece_nothing_is_prepared_or_sent(env, monkeypatch, pieces):  # type: ignore[no-untyped-def]
    """Oggi (prima di I11): «Da solo» acceso dal capo, ma un pezzo manca → la coda resta com'è."""
    db, profile, mail = _ready(env)
    monkeypatch.setattr(gate, "REGISTERED_PIECES", pieces)
    calls: list[str] = []
    _spy(monkeypatch, calls)
    assert gate.auto_send_enabled(db) is False
    assert auto_apply.send_due(db, profile) == [] and mail.sent == [] and calls == []
    assert db.exec(select(Application).where(Application.profile_id == profile.id)).all() == []  # coda invariata


def test_outside_allowed_hours_nothing_starts(env, monkeypatch):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env)
    monkeypatch.setattr(gate, "in_hours", lambda limits, now=None: False)
    calls: list[str] = []
    _spy(monkeypatch, calls)
    assert auto_apply.send_due(db, profile) == [] and mail.sent == [] and calls == []


def test_same_company_twice_in_one_round_sends_once(env):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env, auto_apply_daily_cap=5)
    twin = _job(db, profile, 95)
    twin.data = {**twin.data, "company": "Azienda S.r.l."}  # la stessa di `env`, scritta in un altro modo
    db.add(twin)
    db.commit()
    out = {a.job_id: a for a in auto_apply.send_due(db, profile)}
    assert len(mail.sent) == 1 and out[twin.id].status == "inviata"  # la migliore delle due
    assert env["job"].id not in out  # l'azienda è occupata: saltato prima di preparare
    assert db.exec(select(Application).where(Application.job_id == env["job"].id)).first() is None


def test_a_send_that_did_not_start_frees_the_company(env, monkeypatch):  # type: ignore[no-untyped-def]
    db, profile, _mail = _ready(env)
    monkeypatch.setattr(auto_apply, "send_preview", lambda s, p, a, pid, **kw: _quick_back(s, a))
    out = auto_apply.send_due(db, profile)
    db.expire_all()
    assert [c.active for c in db.exec(select(claims.SendClaim).where(
        claims.SendClaim.application_id == out[0].id))] == [False]


@pytest.mark.parametrize("status", ["in_compilazione", "preparazione"])
def test_a_form_still_being_filled_keeps_the_company(env, monkeypatch, status):  # type: ignore[no-untyped-def]
    """Il modulo torna «in_compilazione» prima di `invio_in_corso`: il claim resta, o un secondo annuncio della
    stessa azienda partirebbe mentre il primo è ancora nel browser."""
    db, profile, mail = _ready(env, auto_apply_daily_cap=5)

    def filling(s, p, a, pid, **kw):  # type: ignore[no-untyped-def]
        a.status = status
        s.add(a)
        s.commit()
        return a

    monkeypatch.setattr(auto_apply, "send_preview", filling)
    twin = _job(db, profile, 70)  # sotto il voto di «Da solo»: arriva solo se l'azienda si libera
    twin.data = {**twin.data, "company": "Azienda S.r.l."}
    db.add(twin)
    db.commit()
    first = auto_apply.send_due(db, profile)[0]
    db.expire_all()
    assert [c.active for c in db.exec(select(claims.SendClaim).where(
        claims.SendClaim.application_id == first.id))] == [True]
    assert gate.before_prepare(db, profile, twin) is not None  # la stessa azienda resta occupata


def test_preferred_company_waits_in_confirm(env, monkeypatch):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env)
    monkeypatch.setattr(gate.companies, "preferred", lambda session, prof, company: True)
    out = auto_apply.send_due(db, profile)
    assert [a.status for a in out] == [preview.KIND] and mail.sent == [] and out[0].reason == gate.PREFERRED
    db.refresh(out[0])  # resta in «anteprima» (non «pronta»), ma il codice si salva per «Andamento»
    assert (out[0].status, out[0].stop_code, out[0].sent_by) == (preview.KIND, "azienda_preferita", None)


def test_by_itself_a_form_always_takes_the_preview(env, monkeypatch):  # type: ignore[no-untyped-def]
    """In «approvazione» il clic compila il modulo; «Da solo» prende sempre l'anteprima (§4.1)."""
    from searchjob.applications.forms import run as form_run

    db, profile = env["db"], env["profile"]
    update_settings(db, {"auto_apply": True})  # con l'interruttore spento il canale è «a mano» (I3)
    profile.apply_mode = "approvazione"
    job = env["job"]
    job.data = {**job.data, "apply_channel": "form", "apply_url": "https://ats.example/candidati"}
    db.add_all([profile, job])
    db.commit()
    calls: list[str] = []
    monkeypatch.setattr(form_run, "start_form_application", lambda *a, **kw: calls.append("compila") or a[1])
    monkeypatch.setattr(form_run, "form_preview", lambda *a, **kw: calls.append("anteprima") or a[2])
    qa.quick_apply(db, profile, job.id, auto=True)
    assert calls == ["anteprima"]
    other = _job(db, profile, 90)
    other.data = {**other.data, "apply_channel": "form", "apply_url": "https://ats.example/altro"}
    db.add(other)
    db.commit()
    qa.quick_apply(db, profile, other.id)  # il clic del capo in «approvazione» resta com'era
    assert calls == ["anteprima", "compila"]


def test_periodic_wakes_up_only_when_on_and_in_hours(env, monkeypatch):  # type: ignore[no-untyped-def]
    db, _profile, _mail = _ready(env)
    queued: list[object] = []
    monkeypatch.setattr(auto_apply, "schedule", queued.append)
    for pieces, hours, expected in ((gate.REQUIRED_PIECES, True, True), (frozenset(), True, False),
                                    (gate.REQUIRED_PIECES, False, False)):
        queued.clear()
        monkeypatch.setattr(gate, "REGISTERED_PIECES", pieces)
        monkeypatch.setattr(gate, "in_hours", lambda limits, now=None, on=hours: on)
        # -inf, non 0.0: 0.0 vuol dire «girato all'avvio del PC» e su un runner acceso da meno di un'ora
        # monotonic() < 3600 salta il giro (dipende dall'uptime della macchina, non dall'ora del giorno)
        monkeypatch.setattr(auto_apply, "_last_poll", float("-inf"))
        auto_apply.poll_send_due()
        assert bool(queued) is expected
    queued.clear()
    monkeypatch.setattr(gate, "REGISTERED_PIECES", gate.REQUIRED_PIECES)
    monkeypatch.setattr(gate, "in_hours", lambda limits, now=None: True)
    auto_apply.poll_send_due()  # meno di un'ora dopo: non si ripete
    assert queued == []


def test_first_poll_runs_even_right_after_boot(env, monkeypatch):  # type: ignore[no-untyped-def]
    """`time.monotonic()` può partire vicino a 0 dopo l'avvio del PC: il primo giro non aspetta un'ora."""
    _ready(env)
    queued: list[object] = []
    monkeypatch.setattr(auto_apply, "schedule", queued.append)
    monkeypatch.setattr(auto_apply.time, "monotonic", lambda: 10.0)
    assert auto_apply._last_poll == float("-inf")
    auto_apply.poll_send_due()
    assert queued


# --- Selezionatore in «Da solo» (spec dell'invio §4.7): al primo no la lettera si rifà una volta ---

def _rewrite(monkeypatch, calls, result=("Gentili responsabili,", "lettera rifatta e mirata.")):  # type: ignore[no-untyped-def]
    from searchjob.applications import letter as letter_mod

    def write_letter(session, prof, posting, variante=None, *, fixes=None):  # type: ignore[no-untyped-def]
        calls.append(fixes)
        if isinstance(result, Exception):
            raise result
        return list(result)

    monkeypatch.setattr(letter_mod, "write_letter", write_letter)


def test_selezionatore_dice_no_una_volta_la_lettera_si_rifa_e_parte(env, monkeypatch):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env)
    verdicts = iter([selector.Judgement(5, ("Lettera generica",), False), selector.Judgement(8, (), False)])
    monkeypatch.setattr(selector, "judge", lambda session, profile_id, payload: next(verdicts))
    calls: list = []
    _rewrite(monkeypatch, calls)
    out = auto_apply.send_due(db, profile)
    assert [a.status for a in out] == ["inviata"] and len(mail.sent) == 1
    assert calls == [["Lettera generica"]]  # le debolezze come istruzione, una volta sola
    body = mail.sent[0]["body"]
    # parte la lettera nuova, con la firma e, al primo contatto, la riga dell'informativa (I3)
    assert "lettera rifatta e mirata." in body and body.endswith(f"marco@mail.it\n\n{privacy_note.LINE}")


def test_fatti_senza_voce_la_lettera_si_rifa_una_volta_e_parte(env, monkeypatch):  # type: ignore[no-untyped-def]
    """Spec dell'invio §6.5: una frase con un fatto senza la voce della scheda si fa riscrivere una volta."""
    from searchjob.applications import quick_apply as qa

    db, profile, mail = _ready(env)
    monkeypatch.setattr(qa, "write_letter", lambda *a, **k: ["Gentili responsabili,", "ho lavorato in Fincantieri."])
    calls: list = []
    _rewrite(monkeypatch, calls)
    out = auto_apply.send_due(db, profile)
    assert [a.status for a in out] == ["inviata"] and len(calls) == 1 and "«Fincantieri»" in calls[0][0]
    assert "Fincantieri" not in mail.sent[0]["body"] and "lettera rifatta e mirata." in mail.sent[0]["body"]


def test_fatti_senza_voce_dopo_il_rifacimento_resta_in_conferma(env, monkeypatch):  # type: ignore[no-untyped-def]
    from searchjob.applications import quick_apply as qa

    db, profile, mail = _ready(env)
    invented = ("Gentili responsabili,", "ho lavorato in Fincantieri.")
    monkeypatch.setattr(qa, "write_letter", lambda *a, **k: list(invented))
    calls: list = []
    _rewrite(monkeypatch, calls, result=invented)
    out = auto_apply.send_due(db, profile)
    assert [a.status for a in out] == [preview.KIND] and mail.sent == [] and len(calls) == 1
    assert "profilo non sostiene" in (out[0].reason or "") and "Error" not in (out[0].reason or "")


def test_selezionatore_dice_no_due_volte_resta_in_conferma(env, monkeypatch):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env)
    monkeypatch.setattr(selector, "judge",
                        lambda session, profile_id, payload: selector.Judgement(5, ("Lettera generica",), False))
    calls: list = []
    _rewrite(monkeypatch, calls)
    out = auto_apply.send_due(db, profile)
    assert [a.status for a in out] == [preview.KIND] and mail.sent == [] and len(calls) == 1
    assert "Selezionatore" in (out[0].reason or "") and "Lettera generica" in (out[0].reason or "")
    taken = db.exec(select(claims.SendClaim).where(claims.SendClaim.application_id == out[0].id)).all()
    assert taken == []  # nessun claim: il Selezionatore viene prima


def test_lettera_che_non_si_puo_rifare_resta_in_conferma(env, monkeypatch):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env)
    monkeypatch.setattr(selector, "judge",
                        lambda session, profile_id, payload: selector.Judgement(5, ("Lettera generica",), False))
    calls: list = []
    _rewrite(monkeypatch, calls, result=FidelityError([]))
    out = auto_apply.send_due(db, profile)
    assert [a.status for a in out] == [preview.KIND] and mail.sent == [] and len(calls) == 1
    assert "Lettera generica" in (out[0].reason or "")
