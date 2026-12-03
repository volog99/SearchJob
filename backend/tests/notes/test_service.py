"""Appunti (spec Appunti §3–4): salvataggio con versione, cronologia giornaliera italiana, ripristino."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlmodel import Session, select

from searchjob.models import User
from searchjob.notes.models import NoteVersion
from searchjob.notes.service import (
    VersionConflict,
    get_note,
    prune,
    restore,
    save,
    versions,
)
from searchjob.profiles.models import Profile

DAY1 = datetime(2026, 11, 9, 10, tzinfo=UTC)


@pytest.fixture
def profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Appunti {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    return p


def test_save_increments_version(db: Session, profile: Profile) -> None:
    note = get_note(db, profile.id)
    assert note.content == "" and note.version == 0
    note = save(db, profile.id, "**Ciao**\n- [ ] chiamare", 0, DAY1)
    assert note.version == 1 and note.content.startswith("**Ciao**")


def test_old_version_is_rejected_and_kept(db: Session, profile: Profile) -> None:
    save(db, profile.id, "dalla prima scheda", 0, DAY1)
    with pytest.raises(VersionConflict) as exc:
        save(db, profile.id, "dalla seconda scheda", 0, DAY1)
    assert exc.value.current.content == "dalla prima scheda" and exc.value.current.version == 1
    assert get_note(db, profile.id).content == "dalla prima scheda"


def test_one_version_per_day_and_none_for_empty(db: Session, profile: Profile) -> None:
    n = save(db, profile.id, "", 0, DAY1)
    n = save(db, profile.id, "primo giorno", n.version, DAY1 + timedelta(days=1))
    assert versions(db, n, DAY1 + timedelta(days=1)) == []  # il giorno prima il foglio era vuoto
    n = save(db, profile.id, "primo giorno, più tardi", n.version, DAY1 + timedelta(days=1, hours=2))
    n = save(db, profile.id, "secondo giorno", n.version, DAY1 + timedelta(days=2))
    [v] = versions(db, n, DAY1 + timedelta(days=2))
    assert v.day == (DAY1 + timedelta(days=1)).date() and v.content == "primo giorno, più tardi"


def test_day_change_in_italian_time(db: Session, profile: Profile) -> None:
    evening = datetime(2026, 11, 9, 22, 30, tzinfo=UTC)  # 23:30 in Italia
    n = save(db, profile.id, "sera", 0, evening)
    n = save(db, profile.id, "dopo mezzanotte", n.version, evening + timedelta(hours=1))  # 00:30 del 10
    [v] = versions(db, n, evening + timedelta(hours=1))
    assert v.day.isoformat() == "2026-11-09" and v.content == "sera"


def test_prune_after_30_days(db: Session, profile: Profile) -> None:
    n = save(db, profile.id, "vecchio", 0, DAY1)
    n = save(db, profile.id, "nuovo", n.version, DAY1 + timedelta(days=1))
    assert len(versions(db, n, DAY1 + timedelta(days=1))) == 1
    prune(db, DAY1 + timedelta(days=32))
    assert db.exec(select(NoteVersion).where(NoteVersion.note_id == n.id)).all() == []


def test_restore_saves_current_first(db: Session, profile: Profile) -> None:
    n = save(db, profile.id, "versione di ieri", 0, DAY1)
    n = save(db, profile.id, "testo di oggi", n.version, DAY1 + timedelta(days=1))
    [old] = versions(db, n, DAY1 + timedelta(days=1))
    n = restore(db, n, old.id, DAY1 + timedelta(days=1, hours=1))
    assert n.content == "versione di ieri" and n.version == 3
    today = [v for v in versions(db, n, DAY1 + timedelta(days=1, hours=1)) if v.day == (DAY1 + timedelta(days=1)).date()]
    assert today and today[0].content == "testo di oggi"


def test_read_survives_concurrent_creation(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    """Due letture insieme su un profilo nuovo (il pannello ne manda due): la seconda trovava il foglio appena creato
    dalla prima, l'inserimento violava l'unicità e l'utente vedeva «Non riesco a leggere gli appunti» (errore 308)."""
    from searchjob.core.db import engine
    from searchjob.notes.models import Note

    real_exec = db.exec
    calls = {"n": 0}

    def other_request_first(statement, *args, **kwargs):  # type: ignore[no-untyped-def]
        calls["n"] += 1
        if calls["n"] == 1:  # tra la nostra lettura (vuota) e l'inserimento arriva l'altra richiesta
            with Session(engine) as other:
                other.add(Note(profile_id=profile.id))
                other.commit()
            return real_exec(select(Note).where(Note.id == uuid.uuid4()))
        return real_exec(statement, *args, **kwargs)

    monkeypatch.setattr(db, "exec", other_request_first)
    note = get_note(db, profile.id)
    assert note.profile_id == profile.id
    monkeypatch.undo()
    assert len(db.exec(select(Note).where(Note.profile_id == profile.id)).all()) == 1
