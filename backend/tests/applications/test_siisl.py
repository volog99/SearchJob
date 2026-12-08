import uuid
from datetime import date, timedelta

import pytest
from sqlmodel import Session, select

from searchjob.applications.sfl import REMIND_AT, SIISL_URL, sfl_reminders
from searchjob.jobs.score import _context
from searchjob.jobs.sources.email_alert import parse_alert
from searchjob.mail.imap import AlertMessage
from searchjob.models import User
from searchjob.notifications.models import Notification
from searchjob.profiles.models import Profile
from searchjob.profiles.preferences import Preferences

TODAY = date(2026, 11, 9)


@pytest.fixture
def owner(db: Session) -> User:
    user = db.exec(select(User)).first()
    assert user is not None
    return user


def _profile(db: Session, owner: User, **prefs: object) -> Profile:
    p = Profile(owner_id=owner.id, name=f"SFL {uuid.uuid4().hex[:12]}", preferences=dict(prefs))
    db.add(p)
    db.commit()
    return p


def _notes(db: Session, profile: Profile) -> list[Notification]:
    return list(db.exec(select(Notification).where(Notification.profile_id == profile.id)).all())


def test_reminder_at_day_83(db: Session, owner: User) -> None:
    due = _profile(db, owner, sfl_attivo=True, sfl_ultima_conferma=str(TODAY - timedelta(days=REMIND_AT)))
    early = _profile(db, owner, sfl_attivo=True, sfl_ultima_conferma=str(TODAY - timedelta(days=REMIND_AT - 1)))
    sfl_reminders(db, TODAY)
    [note] = _notes(db, due)
    assert "SIISL" in note.title and "16/11/2026" in note.title  # scadenza: conferma + 90 giorni
    assert note.link == SIISL_URL
    assert _notes(db, early) == []
    sfl_reminders(db, TODAY)  # stesso giorno: nessun doppione
    assert len(_notes(db, due)) == 1


@pytest.mark.parametrize("prefs", [{}, {"sfl_attivo": True}, {"sfl_attivo": False, "sfl_ultima_conferma": "2026-01-01"},
                                   {"sfl_ultima_conferma": "2026-01-01"}])
def test_empty_or_off_no_reminder(db: Session, owner: User, prefs: dict) -> None:
    profile = _profile(db, owner, **prefs)
    sfl_reminders(db, TODAY)
    assert _notes(db, profile) == []


def test_private_preferences_never_sent_to_ai(owner: User) -> None:
    profile = Profile(owner_id=owner.id, name="x", preferences={
        "roles_wanted": ["Magazziniere"], "sfl_attivo": True, "sfl_ultima_conferma": "2026-10-01",
        "protected_categories": True})
    sent = _context(profile)["preferenze"]
    assert sent == {"roles_wanted": ["Magazziniere"]}
    assert set(Preferences.PRIVATE) == {"sfl_attivo", "sfl_ultima_conferma", "sostegni",  # L. 68/99 nella cassaforte
                                       "courses_free_only", "courses_budget_eur", "courses_weekly"}


def test_siisl_alert_uses_generic_parser() -> None:
    msg = AlertMessage(sender="SIISL <noreply@siisl.lavoro.gov.it>", subject="Nuove offerte per te",
                       html='<a href="https://siisl.lavoro.gov.it/offerte/dettaglio?id=1234567">Magazziniere</a>',
                       text="", date=None)
    [job] = parse_alert(msg)
    assert job.raw["board"] == "siisl" and "1234567" in (job.url or "")
