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
from searchjob.dashboard.avvisi import avvisi
from searchjob.jobs.models import Job, JobMatch
from searchjob.models import User
from searchjob.notifications import reminders, system
from searchjob.notifications.models import Notification
from searchjob.notifications.service import SYSTEM_BODY, notify, outside_title
from searchjob.profiles.models import Profile
from searchjob.settings.service import get_settings, update_settings

NOW = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)  # 10:00 a Roma


@pytest.fixture()
def profile(db: Session) -> Profile:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()  # il proprietario del PC
    p = Profile(owner_id=owner.id, name=f"Promemoria {uuid.uuid4().hex[:12]}")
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
    monkeypatch.setattr(reminders, "deadline_reminders", lambda session, p, now: seen.append(p.id) or 0)
    monkeypatch.setattr(reminders, "_last_poll", 0.0)
    reminders.poll_reminders()
    reminders.poll_reminders()
    assert seen.count(profile.id) == 1


def test_poll_survives_a_broken_profile(db: Session, profile: Profile, events: None,
                                        monkeypatch: pytest.MonkeyPatch) -> None:
    """Colloqui rotti per un profilo: le sue scadenze e gli altri profili arrivano comunque."""
    other = Profile(owner_id=profile.owner_id, name=f"Altro {uuid.uuid4().hex[:12]}")
    db.add(other)
    db.commit()
    interviews: list[Any] = []
    deadlines: list[Any] = []

    def broken(session: Session, p: Profile, now: datetime) -> int:
        if p.id == profile.id:
            raise ValueError("dati strani")
        interviews.append(p.id)
        return 0

    monkeypatch.setattr(reminders, "interview_reminders", broken)
    monkeypatch.setattr(reminders, "deadline_reminders", lambda session, p, now: deadlines.append(p.id) or 0)
    monkeypatch.setattr(reminders, "_last_poll", 0.0)
    reminders.poll_reminders()  # nessuna eccezione fuori dal giro
    assert other.id in interviews and {profile.id, other.id} <= set(deadlines)


def test_new_notice_reaches_the_system_with_title_only(db: Session, profile: Profile, events: None,
                                                       shown: list[dict[str, str]]) -> None:
    notify(db, profile.id, "colloquio", "Risposta da Ditta Finta: colloquio", "Estratto dell'email con dati",
           link="/candidature")
    notify(db, profile.id, "colloquio", "Risposta da Ditta Finta: colloquio", link="/candidature")  # doppione
    assert len(shown) == 1
    assert shown[0][system.TITLE_VAR] == "Risposta da Ditta Finta: colloquio"
    assert shown[0][system.BODY_VAR] == SYSTEM_BODY  # mai il testo della notifica (estratti, riepilogo)


def test_outside_title_only_for_safe_kinds(db: Session, profile: Profile, events: None,
                                           shown: list[dict[str, str]]) -> None:
    """Nomi di file, oggetti di email e sostegni restano nell'app: fuori va un titolo generico."""
    doc = notify(db, profile.id, "documento", "Documento analizzato: cv_mario_rossi.pdf", link="/profilo")
    mail = notify(db, profile.id, "risposta", "Risposta da abbinare: Esito visita medica", link="/aziende")
    job = notify(db, profile.id, "sopra_soglia", "Annuncio sopra soglia: Magazziniere – Ditta Finta", link="/annunci")
    titles = [e[system.TITLE_VAR] for e in shown]
    assert titles[2] == "Annuncio sopra soglia: Magazziniere – Ditta Finta"
    assert not any(x in " ".join(titles[:2]) for x in ("mario", "visita"))
    assert titles[0] == outside_title("documento", doc.title)  # type: ignore[union-attr]
    assert outside_title("risposta", mail.title) != mail.title and outside_title("x", "y")  # type: ignore[union-attr]
    assert system.was_shown(job.id)  # type: ignore[union-attr]


def test_other_users_never_reach_the_pc(db: Session, profile: Profile, events: None,
                                        shown: list[dict[str, str]]) -> None:
    """Con «Più utenti» acceso il toast sul PC è solo per i profili del proprietario (FIRST_SUPERUSER)."""
    guest = User(email=f"ospite-{uuid.uuid4().hex[:12]}@example.com", hashed_password="finto")
    db.add(guest)
    db.commit()
    theirs = Profile(owner_id=guest.id, name="Ospite")
    db.add(theirs)
    db.commit()
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    mine = Profile(owner_id=owner.id, name=f"Mio {uuid.uuid4().hex[:12]}")
    db.add(mine)
    db.commit()
    multi = get_settings(db).multi_user
    try:
        update_settings(db, {"multi_user": True}, log=False)
        assert notify(db, theirs.id, "colloquio", "Colloquio oggi alle 10:00: Altrui", link="/x") is not None
        assert shown == []
        notify(db, mine.id, "colloquio", "Colloquio oggi alle 11:00: Mio", link="/x")
        assert len(shown) == 1
        update_settings(db, {"multi_user": False}, log=False)
        notify(db, theirs.id, "colloquio", "Colloquio oggi alle 12:00: Altrui", link="/x")
        assert len(shown) == 2  # utente unico: chi usa il PC è il proprietario
    finally:
        update_settings(db, {"multi_user": multi}, log=False)


def test_reminders_pass_the_cap(db: Session, profile: Profile, events: None, shown: list[dict[str, str]]) -> None:
    for i in range(system.BURST):
        notify(db, profile.id, "sopra_soglia", f"Annuncio sopra soglia: Prova {i}", link=f"/annunci?{i}")
    _interview(db, profile, NOW + timedelta(hours=2))
    reminders.send_reminders(db, profile, NOW)
    assert len(shown) == system.BURST + 1


def test_many_deadlines_make_two_toasts_and_a_summary(db: Session, profile: Profile, events: None,
                                                      shown: list[dict[str, str]]) -> None:
    """15 annunci in scadenza: 2 avvisi del sistema e uno solo «Altri 13», mai 15 PowerShell insieme."""
    update_settings(db, {"deadline_days": 3}, log=False)
    for i in range(15):
        _job(db, profile, (NOW + timedelta(days=2)).date().isoformat(), title=f"Annuncio {i:02d}")
    assert reminders.send_reminders(db, profile, NOW) == 15  # in app ci sono tutte
    assert len(_notes(db, profile, "scadenza")) == 15
    titles = [e[system.TITLE_VAR] for e in shown]
    assert len(titles) == 3 and titles[2] == "Altri 13 annunci in scadenza"
    assert not system.was_shown(_notes(db, profile, "scadenza")[-1].id)


def test_deadlines_do_not_pass_the_cap(db: Session, profile: Profile, events: None,
                                       shown: list[dict[str, str]]) -> None:
    for i in range(system.BURST):
        notify(db, profile.id, "sopra_soglia", f"Annuncio sopra soglia: Prova {i}", link=f"/annunci?{i}")
    _job(db, profile, (NOW + timedelta(days=1)).date().isoformat())
    reminders.send_reminders(db, profile, NOW)
    assert len(shown) == system.BURST  # la precedenza è solo dei colloqui


def test_news_tell_the_browser_what_the_system_showed(db: Session, profile: Profile, events: None,
                                                      shown: list[dict[str, str]]) -> None:
    """Mai due avvisi per la stessa notizia: il browser mostra solo ciò che il sistema non ha mostrato."""
    update_settings(db, {"notify_events": {"scadenza": {"sistema": False}}}, log=False)
    notify(db, profile.id, "colloquio", "Colloquio oggi alle 10:00: Prova", link="/x")
    notify(db, profile.id, "scadenza", "Scade oggi: Prova", link="/y")
    notify(db, profile.id, "documento", "Documento analizzato: cv_mario.pdf", link="/z")
    news = {n.kind: n for n in avvisi(db, profile, admin=True).notizie}
    assert news["colloquio"].system is True and news["scadenza"].system is False
    assert news["documento"].outside_title == outside_title("documento", "x") != news["documento"].title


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
