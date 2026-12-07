"""«Quando una fonte non risponde»: errori di fila, avviso e spegnimento (R9c, parte 2). Dati finti."""

import uuid

import pytest
from sqlmodel import Session, delete, select

from searchjob.core.config import settings
from searchjob.jobs import source_failures
from searchjob.jobs.models import OFF_FROM, Source, clear_off_state
from searchjob.models import User
from searchjob.notifications.models import Notification
from searchjob.profiles.models import Profile
from searchjob.settings.service import get_settings


@pytest.fixture()
def profile(db: Session) -> Profile:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(name=f"Errori di fila {uuid.uuid4().hex[:12]}", owner_id=owner.id)
    db.add(p)
    db.commit()
    return p


@pytest.fixture(autouse=True)
def _limits(db: Session):  # type: ignore[no-untyped-def]
    s = get_settings(db)
    before = (s.source_notify_after, s.source_off_after)
    yield
    s.source_notify_after, s.source_off_after = before
    db.add(s)
    db.commit()


def _set(db: Session, notify: int | None, off: int | None) -> None:
    s = get_settings(db)
    s.source_notify_after, s.source_off_after = notify, off
    db.add(s)
    db.commit()


def _fail(db: Session, profile: Profile, source: Source) -> None:
    source.status, source.last_error = "errore", "Il sito non ha risposto"
    source_failures.record(db, profile.id, source)


def _src(db: Session, profile: Profile) -> Source:
    src = Source(profile_id=profile.id, kind="rss", name="Feed finto", status="attiva")
    db.add(src)
    db.commit()
    return src


def _notes(db: Session, profile: Profile) -> list[Notification]:
    return list(db.exec(select(Notification).where(Notification.profile_id == profile.id,
                                                   Notification.kind == "fonte_non_risponde")).all())


def test_notifies_at_the_threshold_not_before(db: Session, profile: Profile) -> None:
    _set(db, 3, None)
    src = _src(db, profile)
    _fail(db, profile, src)
    _fail(db, profile, src)
    assert _notes(db, profile) == []
    _fail(db, profile, src)
    notes = _notes(db, profile)
    assert len(notes) == 1 and "Feed finto" in notes[0].title and "3" in (notes[0].body or "")
    assert src.status == "errore"  # senza «spegni dopo» resta accesa


def test_success_resets_the_streak(db: Session, profile: Profile) -> None:
    _set(db, 2, None)
    src = _src(db, profile)
    _fail(db, profile, src)
    src.status = "attiva"
    source_failures.record(db, profile.id, src)
    _fail(db, profile, src)
    assert _notes(db, profile) == []


def test_switches_off_after_n_and_remembers_why(db: Session, profile: Profile) -> None:
    _set(db, 3, 2)
    src = _src(db, profile)
    _fail(db, profile, src)
    assert src.status == "errore"
    _fail(db, profile, src)
    assert src.status == "disattiva"
    assert src.config[OFF_FROM]["status"] == "errore" and src.config[OFF_FROM]["last_error"]
    clear_off_state(src)  # riaccesa dall'utente: la serie ricomincia
    _fail(db, profile, src)
    assert src.status == "errore"


def test_empty_or_zero_values_do_nothing(db: Session, profile: Profile) -> None:
    for notify, off in ((None, None), (0, 0)):
        _set(db, notify, off)
        src = _src(db, profile)
        for _ in range(5):
            _fail(db, profile, src)
        assert src.status == "errore" and _notes(db, profile) == []
    db.exec(delete(Notification).where(Notification.profile_id == profile.id))  # type: ignore[call-overload]
    db.commit()


def test_when_both_limits_meet_only_the_switch_off_notice_is_sent(db: Session, profile: Profile) -> None:
    _set(db, 2, 2)
    src = _src(db, profile)
    _fail(db, profile, src)
    _fail(db, profile, src)
    notes = _notes(db, profile)
    assert [n.title for n in notes] == ["Fonte spenta: Feed finto"]
    assert src.config[OFF_FROM]["auto"] is True


def test_notices_open_annunci_on_the_sources_tab(db: Session, profile: Profile) -> None:
    _set(db, 1, 2)
    src = _src(db, profile)
    _fail(db, profile, src)
    _fail(db, profile, src)
    assert {n.link for n in _notes(db, profile)} == {"/annunci?scheda=fonti"}
