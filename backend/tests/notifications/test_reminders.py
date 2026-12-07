"""Promemoria di colloqui e scadenze e canale «sistema» di `notify` (spec funzioni prima del collaudo §2.5, T5).

Orologio finto (`now=`), esecutore finto per gli avvisi del sistema: nessun processo vero."""

import uuid
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlmodel import Session, select

from searchjob.applications.models import Application
from searchjob.core.config import settings
from searchjob.jobs.models import Job, JobMatch
from searchjob.models import User
from searchjob.notifications import reminders, system
from searchjob.notifications.models import Notification
from searchjob.notifications.service import SYSTEM_BODY, notify
from searchjob.profiles.models import Profile
from searchjob.settings.service import update_settings

NOW = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)  # 10:00 a Roma


@pytest.fixture()
def profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Promemoria {uuid.uuid4().hex[:8]}")
    db.add(p)
    db.commit()
    return p


@pytest.fixture()
def shown(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, str]]:
    """Esecutore finto: registra l'ambiente di ogni avviso di sistema (Windows), senza lanciare nulla."""
    calls: list[dict[str, str]] = []
    monkeypatch.setattr(settings, "SYSTEM_NOTICES", True)
    monkeypatch.setattr(system.shutil, "which", lambda name: f"C:/finto/{name}")
    monkeypatch.setattr(system, "PLATFORM", "win32")
    monkeypatch.setattr(system, "_launch", lambda argv, env: calls.append(env))
    system._recent.clear()
    return calls


@pytest.fixture()
def events(db: Session) -> Generator[None]:
    yield
    update_settings(db, {"notify_events": {k: {"app": True, "sistema": True} for k in ("colloquio", "scadenza")},
                         "deadline_days": 3}, log=False)


def _notes(db: Session, p: Profile, kind: str) -> list[Notification]:
    return list(db.exec(select(Notification).where(Notification.profile_id == p.id, Notification.kind == kind)
                        .order_by(Notification.created_at)))


def _job(db: Session, p: Profile, expires: str | None = None, status: str | None = "salvato",
         title: str = "Magazziniere") -> Job:
    job = Job(id=uuid.uuid4(), profile_id=p.id, source="prova",
              data={"title": title, "company": "Ditta Finta", "expires_at": expires})
    db.add(job)
    if status:
        db.add(JobMatch(job_id=job.id, profile_id=p.id, status=status))
    db.commit()
    return job


def _interview(db: Session, p: Profile, at: datetime, status: str = "colloquio", title: str = "Magazziniere"
               ) -> Application:
    job = _job(db, p, status=None, title=title)
    app = Application(profile_id=p.id, job_id=job.id, status=status, interview_at=at)
    db.add(app)
    db.commit()
    return app


def test_interview_tomorrow_notified_once(db: Session, profile: Profile, events: None) -> None:
    app = _interview(db, profile, NOW + timedelta(hours=23))
    assert reminders.send_reminders(db, profile, NOW) == 1
    assert reminders.send_reminders(db, profile, NOW + timedelta(hours=2)) == 0  # una volta sola, anche dopo
    [note] = _notes(db, profile, "colloquio")
    assert note.title == "Colloquio domani alle 09:00: Magazziniere – Ditta Finta"  # ora di Roma
    assert note.link is not None and note.link.startswith(f"/candidature?app={app.id}")


def test_moved_interview_is_reminded_again(db: Session, profile: Profile, events: None) -> None:
    app = _interview(db, profile, NOW + timedelta(hours=3))
    reminders.send_reminders(db, profile, NOW)
    app.interview_at = NOW + timedelta(hours=5)
    db.add(app)
    db.commit()
    assert reminders.send_reminders(db, profile, NOW) == 1
    assert [n.title for n in _notes(db, profile, "colloquio")] == [
        "Colloquio oggi alle 13:00: Magazziniere – Ditta Finta", "Colloquio oggi alle 15:00: Magazziniere – Ditta Finta"]


def test_far_past_and_closed_interviews_are_silent(db: Session, profile: Profile, events: None) -> None:
    _interview(db, profile, NOW + timedelta(hours=25))
    _interview(db, profile, NOW - timedelta(minutes=5))
    _interview(db, profile, NOW + timedelta(hours=2), status="rifiutata")
    soon = _interview(db, profile, NOW + timedelta(hours=1))
    assert reminders.send_reminders(db, profile, NOW) == 1
    assert _notes(db, profile, "colloquio")[0].link.startswith(f"/candidature?app={soon.id}")  # type: ignore[union-attr]


def test_deadline_twice_at_most(db: Session, profile: Profile, events: None) -> None:
    update_settings(db, {"deadline_days": 3}, log=False)
    _job(db, profile, (NOW + timedelta(days=3)).date().isoformat())
    days = [reminders.send_reminders(db, profile, NOW + timedelta(days=d)) for d in range(4)]
    assert days == [1, 0, 1, 0]  # entra nei 3 giorni, poi il giorno prima; mai ogni giorno
    assert [n.title for n in _notes(db, profile, "scadenza")] == [
        "Scade tra 3 giorni: Magazziniere – Ditta Finta", "Scade domani: Magazziniere – Ditta Finta"]


def test_deadline_switched_off_or_zero_days(db: Session, profile: Profile, events: None) -> None:
    _job(db, profile, (NOW + timedelta(days=1)).date().isoformat())
    update_settings(db, {"deadline_days": 0}, log=False)
    assert reminders.send_reminders(db, profile, NOW) == 0
    update_settings(db, {"deadline_days": 3, "notify_events": {"scadenza": {"app": False}}}, log=False)
    assert reminders.send_reminders(db, profile, NOW) == 0 and _notes(db, profile, "scadenza") == []


def test_empty_profile_has_no_reminders(db: Session, profile: Profile, events: None) -> None:
    assert reminders.send_reminders(db, profile, NOW) == 0


def test_poll_runs_once_an_hour(db: Session, profile: Profile, events: None, monkeypatch: pytest.MonkeyPatch
                                ) -> None:
    seen: list[Any] = []
    monkeypatch.setattr(reminders, "send_reminders", lambda session, p, now=None: seen.append(p.id) or 0)
    monkeypatch.setattr(reminders, "_last_poll", 0.0)
    reminders.poll_reminders()
    reminders.poll_reminders()
    assert seen.count(profile.id) == 1


def test_poll_survives_a_broken_profile(db: Session, profile: Profile, events: None,
                                        monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(session: Session, p: Profile, now: datetime | None = None) -> int:
        raise ValueError("dati strani")

    monkeypatch.setattr(reminders, "send_reminders", broken)
    monkeypatch.setattr(reminders, "_last_poll", 0.0)
    reminders.poll_reminders()  # nessuna eccezione fuori dal giro


def test_new_notice_reaches_the_system_with_title_only(db: Session, profile: Profile, events: None,
                                                       shown: list[dict[str, str]]) -> None:
    notify(db, profile.id, "colloquio", "Risposta da Ditta Finta: colloquio", "Estratto dell'email con dati",
           link="/candidature")
    notify(db, profile.id, "colloquio", "Risposta da Ditta Finta: colloquio", link="/candidature")  # doppione
    assert len(shown) == 1
    assert shown[0][system.TITLE_VAR] == "Risposta da Ditta Finta: colloquio"
    assert shown[0][system.BODY_VAR] == SYSTEM_BODY  # mai il testo della notifica (estratti, riepilogo)


def test_system_channel_off_per_event(db: Session, profile: Profile, events: None, shown: list[dict[str, str]]
                                      ) -> None:
    update_settings(db, {"notify_events": {"scadenza": {"sistema": False}}}, log=False)
    assert notify(db, profile.id, "scadenza", "Scade domani: Prova", link="/annunci") is not None  # in app resta
    assert shown == []
    update_settings(db, {"notify_events": {"scadenza": {"app": False, "sistema": True}}}, log=False)
    assert notify(db, profile.id, "scadenza", "Scade oggi: Prova", link="/annunci") is None
    assert shown == []  # in app spento: tacciono anche gli altri canali
    notify(db, profile.id, "colloquio", "Colloquio oggi alle 10:00: Prova", link="/candidature")
    assert len(shown) == 1  # gli altri eventi restano accesi


def test_malicious_job_title_reaches_the_system_only_as_text(db: Session, profile: Profile, events: None,
                                                             shown: list[dict[str, str]],
                                                             monkeypatch: pytest.MonkeyPatch) -> None:
    argvs: list[list[str]] = []
    monkeypatch.setattr(system, "_launch", lambda argv, env: (argvs.append(argv), shown.append(env)))
    _interview(db, profile, NOW + timedelta(hours=2), title='"); Remove-Item x; "\n')
    _interview(db, profile, NOW + timedelta(hours=3), title="Magazziniere")
    reminders.send_reminders(db, profile, NOW)
    assert len(argvs) == 2 and argvs[0] == argvs[1]
    assert 'Colloquio oggi alle 12:00: "); Remove-Item x; " – Ditta Finta' in {e[system.TITLE_VAR] for e in shown}
