"""L'interruttore «Da solo» dopo l'accensione (tappa I11, spec dell'invio §6.3, §13): vale fino al clic e solo per
i profili dell'amministratore, che è l'unico a cambiarlo. Solo dati finti, nessun invio."""

import uuid
from typing import Any

import pytest
from sqlmodel import Session, select

from searchjob.applications import auto_apply, followup, gate, selector
from searchjob.applications import quick_apply as qa
from searchjob.applications.models import Application
from searchjob.applications.preview import Preview
from searchjob.core import tasks
from searchjob.core.config import settings
from searchjob.core.db import engine
from searchjob.jobs.models import Job, JobMatch
from searchjob.models import User
from searchjob.notifications.models import Notification
from searchjob.profiles.models import Profile
from searchjob.settings.service import get_settings, update_settings

SHEET = {"basics": {"name": "Lucia Finta"}, "work": [{"name": "Logistica Nord", "position": "Carrellista"}]}


@pytest.fixture(autouse=True)
def _switch(db: Session, monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.setattr(qa, "link_checker", lambda url: True)
    monkeypatch.setattr(gate, "in_hours", lambda limits, now=None: True)
    update_settings(db, {"auto_apply": True}, log=False)
    yield
    update_settings(db, {"auto_apply": None}, log=False)


def _owner(db: Session, admin: bool) -> User:
    if admin:
        return db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    user = User(email=f"utente-{uuid.uuid4().hex[:12]}@example.com", hashed_password="x", is_superuser=False)
    db.add(user)
    db.commit()
    return user


def _profile(db: Session, *, admin: bool = True, sheet: dict | None = None) -> Profile:
    p = Profile(owner_id=_owner(db, admin).id, name=f"Interruttore {uuid.uuid4().hex[:12]}",
                sheet=SHEET if sheet is None else sheet)
    db.add(p)
    db.commit()
    return p


def _app(db: Session, p: Profile, **data: str) -> Application:
    job = Job(profile_id=p.id, status="pronto", raw_text="Cercasi carrellista",
              data={"title": "Carrellista", "company": f"Ditta {uuid.uuid4().hex[:12]}", **data})
    db.add(job)
    db.flush()
    db.add(JobMatch(job_id=job.id, profile_id=p.id, score=90))
    app = Application(profile_id=p.id, job_id=job.id, channel="email", status="anteprima")
    db.add(app)
    db.commit()
    return app


def _name(p: Profile) -> gate.Filled:
    return gate.Filled(canonical="nome", text="Lucia Finta", source="profilo", ref="profilo.nome", file=False)


# --- G1: spento dopo l'accodamento ---

def test_final_stops_the_click_when_the_boss_switches_off_after_queueing(db: Session) -> None:
    p = _profile(db)
    app = _app(db, p)
    assert gate.final(db, app, [_name(p)], auto=True) is None  # acceso: si clicca
    update_settings(db, {"auto_apply": False}, log=False)  # il capo spegne mentre il task è in coda
    block = gate.final(db, app, [_name(p)], auto=True)
    assert block is not None and block.reason == gate.SWITCHED_OFF
    assert gate.final(db, app, [_name(p)], auto=False) is None  # il clic del capo non passa dall'interruttore


def test_switch_off_from_another_request_is_read_fresh(db: Session) -> None:
    """Revisione I11: il capo spegne da un'altra richiesta (un'altra sessione) mentre questa ha già letto le
    impostazioni: l'interruttore si rilegge dal database, non dalla copia in memoria."""
    p = _profile(db)
    held = get_settings(db)  # come `cfg` in `auto_apply._send_due`: la copia resta viva nella sessione
    assert held.auto_apply and gate.auto_send_enabled(db) is True and gate.auto_send_for(db, p) is True
    with Session(engine) as other:
        update_settings(other, {"auto_apply": False}, log=False)
    assert gate.auto_send_enabled(db) is False and gate.auto_send_for(db, p) is False


# --- G2: l'interruttore è dell'amministratore ---

def test_final_never_clicks_by_itself_for_a_profile_of_another_user(db: Session) -> None:
    p = _profile(db, admin=False)
    block = gate.final(db, _app(db, p), [_name(p)], auto=True)
    assert block is not None and block.reason == gate.NOT_OWNER


def test_send_due_skips_the_profiles_of_other_users(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    called: list[Any] = []
    monkeypatch.setattr(auto_apply, "quick_apply", lambda *a, **k: called.append(a))
    p = _profile(db, admin=False)
    _app(db, p)
    assert auto_apply.send_due(db, p) == [] and called == []
    assert gate.auto_send_for(db, p) is False and gate.auto_send_for(db, _profile(db)) is True


def test_the_hourly_round_queues_only_the_admin_profiles(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    queued: list[str] = []
    monkeypatch.setattr(auto_apply, "_last_poll", float("-inf"))
    monkeypatch.setattr(auto_apply, "_tune_daily", lambda session: None)
    monkeypatch.setattr(auto_apply, "schedule", lambda profile_id: queued.append(str(profile_id)))
    mine, other = _profile(db), _profile(db, admin=False)
    auto_apply.poll_send_due()
    assert str(mine.id) in queued and str(other.id) not in queued


def test_automatic_followups_skip_the_profiles_of_other_users(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    tried: list[Any] = []
    monkeypatch.setattr(followup.mail, "read_replies", lambda session, profile: tried.append(profile.id))
    # nessun invio contato: il tetto del giro non si esaurisce sulle candidature di altri file prima di questa
    monkeypatch.setattr(followup, "_send_one", lambda session, profile, app: tried.append(app.id) or False)
    p = _profile(db, admin=False)
    app = _app(db, p)
    from datetime import UTC, datetime, timedelta

    now = datetime.now(UTC)
    app.status, app.sent_at = "inviata", now - timedelta(days=12)
    db.add(app)
    db.commit()
    followup.send_due_followups(db, now)
    # nemmeno la posta si legge; altre candidature inviate dei file di prima (stesso database) non contano qui
    assert p.id not in tried and app.id not in tried


# --- M1: profilo vuoto anche sul canale email ---

def test_pre_stops_an_empty_profile_before_the_selector(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    judged: list[Any] = []
    monkeypatch.setattr(selector, "judge", lambda *a: judged.append(a) or selector.Judgement(9, (), False))
    p = _profile(db, sheet={})
    shown = Preview(id=uuid.uuid4(), channel="email", recipient="hr@ditta-finta.example", subject="Candidatura",
                    body="Gentili responsabili, …", attachments=["CV.pdf"])
    verdict = gate.pre(db, p, _app(db, p), shown)
    assert not gate.may_send(verdict) and verdict.reasons == (gate.EMPTY_PROFILE,) and judged == []


@pytest.mark.parametrize("sheet", [{}, {"basics": {"name": "  "}, "work": []}])
def test_an_empty_profile_is_stopped_before_preparing(db: Session, monkeypatch: pytest.MonkeyPatch,
                                                      sheet: dict) -> None:
    """Revisione I11 (§13): con il profilo vuoto «Da solo» non prepara nulla: niente `quick_apply` (token), niente
    candidature nel tetto; una sola notifica con il motivo, non una per annuncio o per giro."""
    called: list[Any] = []
    monkeypatch.setattr(auto_apply, "quick_apply", lambda *a, **k: called.append(a))
    p = _profile(db, sheet=sheet)
    job = Job(profile_id=p.id, status="pronto", raw_text="Cercasi carrellista",
              data={"title": "Carrellista", "company": f"Ditta {uuid.uuid4().hex[:12]}"})
    db.add(job)
    db.flush()
    db.add(JobMatch(job_id=job.id, profile_id=p.id, score=90))
    db.commit()
    verdict = gate.before_prepare(db, p, job)
    assert verdict is not None and verdict.reasons == (gate.EMPTY_PROFILE,) and verdict.code == "altro"
    assert auto_apply.send_due(db, p) == [] and called == []
    assert auto_apply.send_due(db, p) == [] and called == []  # un secondo giro: nessuna notifica in più
    assert db.exec(select(Application).where(Application.profile_id == p.id)).all() == []
    # §13: un esito visibile, una sola notifica con il motivo (al massimo una al giorno), non una per annuncio
    notes = db.exec(select(Notification).where(Notification.profile_id == p.id)).all()
    assert [(n.kind, n.body) for n in notes] == [("serve_intervento", gate.EMPTY_PROFILE)]
    assert gate.before_prepare(db, _profile(db), job) is None  # il falso positivo: un profilo con dati si prepara


def test_no_empty_profile_notice_outside_allowed_hours(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    """Di notte o nel fine settimana il giro non parte: nemmeno l'avviso del profilo vuoto (arriva al mattino)."""
    monkeypatch.setattr(gate, "in_hours", lambda limits, now=None: False)
    p = _profile(db, sheet={})
    assert auto_apply.send_due(db, p) == []
    assert db.exec(select(Notification).where(Notification.profile_id == p.id)).all() == []


def test_a_profile_with_data_gets_no_empty_profile_notice(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    """Il falso positivo dell'avviso: con il profilo compilato il giro non dice «profilo vuoto»."""
    monkeypatch.setattr(auto_apply, "quick_apply", lambda *a, **k: None)
    p = _profile(db)
    assert auto_apply.send_due(db, p) == []
    assert db.exec(select(Notification).where(Notification.profile_id == p.id)).all() == []


def test_queued_form_task_switched_off_never_opens_the_browser(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.applications.forms import run as form_run

    opened: list[Any] = []
    monkeypatch.setattr(form_run, "launch_chromium", lambda p: opened.append(p))
    monkeypatch.setattr(form_run, "prepare_files", lambda *a: opened.append(a) or {})
    monkeypatch.setattr(tasks, "submit", lambda *a, **k: opened.append(a))
    p = _profile(db)
    app = _app(db, p, apply_url="https://lavora.ditta-finta.example/candidati")
    update_settings(db, {"auto_apply": False}, log=False)
    out = form_run.run_form(db, app, submit=True, auto=True)
    assert out.status == "serve_intervento" and out.reason == gate.SWITCHED_OFF and opened == []
