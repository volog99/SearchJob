"""«Da solo» (flusso 8): il motore prepara le anteprime, non invia mai. Zero invii senza il tuo ok."""

import uuid

import pytest
from sqlmodel import Session, select

from searchjob.applications import auto_apply, preview
from searchjob.applications import quick_apply as qa
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.applications.send import send_preview
from searchjob.cv import FidelityError
from searchjob.jobs.models import Job, JobMatch
from searchjob.profiles.models import Profile
from searchjob.settings.service import update_settings
from tests.applications import test_quick_apply as _quick

env =_quick.env  # la stessa preparazione di «Candidatura veloce»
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


def test_spento_di_serie_non_prepara_nulla(env):  # type: ignore[no-untyped-def]
    db, profile, mail = env["db"], env["profile"], env["mail"]
    _account(db, profile.owner_id)
    assert auto_apply.prepare_due(db, profile) == []
    assert db.exec(select(Application).where(Application.profile_id == profile.id)).all() == [] and mail.sent == []


def test_acceso_prepara_anteprime_e_non_invia(env):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env)
    out = auto_apply.prepare_due(db, profile)
    assert [a.status for a in out] == [preview.KIND]
    assert mail.sent == []  # zero invii senza il tuo ok
    assert auto_apply.prepare_due(db, profile) == [] and mail.sent == []  # un secondo giro non invia né ripete
    kinds = [e.kind for e in db.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == out[0].id))]
    assert auto_apply.EVENT in kinds and "inviata" not in kinds


def test_parte_solo_con_la_conferma_di_quell_invio(env):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env)
    app = auto_apply.prepare_due(db, profile)[0]
    shown = preview.latest(db, app)
    assert shown is not None and mail.sent == []
    send_preview(db, profile, app, shown.id, user_email="Amministratore")  # il tuo ok
    assert len(mail.sent) == 1


def test_voto_minimo_e_tetto_giornaliero(env):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env, auto_apply_daily_cap=1)
    _job(db, profile, 60)  # voto 6, sotto il minimo 8
    _job(db, profile, 90)
    out = auto_apply.prepare_due(db, profile)
    assert len(out) == 1  # il tetto è 1: la migliore (90), non quella da 60 né la seconda da 80
    assert out[0].job_id != env["job"].id
    assert mail.sent == []


def test_profilo_vuoto_non_rompe(env):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env)
    profile.sheet, profile.contacts = {}, {}
    db.add(profile)
    db.commit()
    out = auto_apply.prepare_due(db, profile)
    assert all(a.sent_at is None for a in out) and mail.sent == []


def test_documento_d_identita_chiesto_ferma_senza_inviare(env):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env)
    job = _job(db, profile, 95, "Inviare copia del documento d'identità a hr@azienda.it")
    out = {a.job_id: a for a in auto_apply.prepare_due(db, profile)}
    assert out[job.id].status == "serve_intervento" and mail.sent == []
    assert all(not preview.latest(db, a) or not preview.latest(db, a).identity_document_ids for a in out.values())


def test_fedelta_fallita_ferma_quel_solo_annuncio(env, monkeypatch):  # type: ignore[no-untyped-def]
    db, profile, mail = _ready(env)
    bad = _job(db, profile, 99)
    real = qa.prepare_material

    def maybe_fail(session, prof, job, variant=None):  # type: ignore[no-untyped-def]
        if job.id == bad.id:
            raise FidelityError([])
        return real(session, prof, job, variant)

    monkeypatch.setattr(qa, "prepare_material", maybe_fail)
    out = {a.job_id: a for a in auto_apply.prepare_due(db, profile)}
    assert out[bad.id].status == "serve_intervento"
    assert out[env["job"].id].status == preview.KIND  # l'errore resta su quell'annuncio
    assert mail.sent == []


def test_errore_imprevisto_su_un_annuncio_non_ferma_gli_altri(env, monkeypatch):  # type: ignore[no-untyped-def]
    db, profile, _mail = _ready(env)
    bad = _job(db, profile, 99)
    real = auto_apply.quick_apply

    def boom(session, prof, job_id, **kw):  # type: ignore[no-untyped-def]
        if job_id == bad.id:
            raise RuntimeError("guasto")
        return real(session, prof, job_id, **kw)

    monkeypatch.setattr(auto_apply, "quick_apply", boom)
    out = auto_apply.prepare_due(db, profile)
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
