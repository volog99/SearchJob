"""«Da solo» (flusso 8, invio diretto, decisione del capo del 07/12/2026): il motore prepara e invia senza chiedere.

Solo provider e connettori finti (`tests/fakes`): nessun invio reale."""

import dataclasses
import threading
import uuid

import pytest
from sqlmodel import Session, select

from searchjob.applications import auto_apply, preview
from searchjob.applications import quick_apply as qa
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.core.db import engine
from searchjob.cv import FidelityError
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


def _job(db: Session, profile: Profile, score: int, raw: str = "Cercasi carrellista") -> Job:
    job = Job(profile_id=profile.id, status="pronto", raw_text=raw,
              data={"title": f"Ruolo {uuid.uuid4().hex[:12]}", "company": "Azienda", "apply_channel": "email",
                    "apply_email": "hr@azienda.it"})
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


def test_valori_di_serie_prudenti(db: Session):  # type: ignore[no-untyped-def]
    from searchjob.settings.models import AppSettings

    cfg = AppSettings()
    assert (cfg.auto_apply, cfg.auto_apply_daily_cap, cfg.auto_apply_min_vote) == (False, 2, 8)


def test_acceso_invia_subito_e_lascia_registro_e_notifica(env):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env)
    out = auto_apply.send_due(db, profile)
    assert [a.status for a in out] == ["inviata"] and len(mail.sent) == 1  # parte subito, senza «Conferma»
    kinds = _kinds(db, out[0])
    assert auto_apply.EVENT in kinds and "inviata" in kinds  # nel registro, con l'ora dell'evento
    assert out[0].sent_at is not None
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
    auto_apply.send_due(db, profile)
    assert len(mail.sent) == 1  # il primo era già partito; gli altri due no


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
    out = auto_apply.send_due(db, profile)
    assert all(a.status in ("inviata", "serve_intervento", "anteprima") for a in out)
    assert len(mail.sent) <= 1


def test_documento_d_identita_chiesto_non_invia_e_resta_in_conferma(env):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env)
    job = _job(db, profile, 95, "Inviare copia del documento d'identità a hr@azienda.it")
    out = {a.job_id: a for a in auto_apply.send_due(db, profile)}
    assert out[job.id].status == "serve_intervento" and out[job.id].reason
    assert out[job.id].sent_at is None and len(mail.sent) <= 1  # al più l'altro annuncio, mai questo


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


def test_sospetto_di_truffa_non_invia_e_resta_in_conferma(env):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env)
    match = db.get(JobMatch, env["job"].id)
    match.scam_flags = ["chiede soldi"]
    db.add(match)
    db.commit()
    out = auto_apply.send_due(db, profile)
    assert [a.status for a in out] == ["serve_intervento"] and mail.sent == []
    assert "truffa" in (out[0].reason or "")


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
