"""R8 (F30): il Registro per il Centro per l'impiego ha anche gli annunci aggiunti a mano e le candidature fatte
fuori con il loro canale. Un profilo vuoto non rompe nulla. Solo dati finti."""

import uuid
from datetime import UTC, date, datetime

import pytest
from sqlmodel import Session, select

from searchjob.applications import outside
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.obligations import journal as journal_mod
from searchjob.profiles.models import Profile

START, END = date(2026, 11, 1), date(2026, 11, 30)


@pytest.fixture
def profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name=f"Registro R8 {uuid.uuid4().hex[:12]}")  # type: ignore[union-attr]
    db.add(p)
    db.commit()
    return p


def test_empty_profile_gives_an_empty_journal(db: Session, profile: Profile) -> None:
    assert journal_mod.journal(db, profile, START, END) == []


def test_outside_application_shows_its_channel(db: Session, profile: Profile) -> None:
    outside.record(db, profile, title="Cameriere", company="Trattoria Finta", channel="passaparola",
                   day=date(2026, 11, 20))
    rows = journal_mod.journal(db, profile, START, END)
    assert [(r.kind, r.who, r.channel) for r in rows] == [("Candidatura fatta fuori", "Trattoria Finta", "passaparola")]
    assert rows[0].day == date(2026, 11, 20) and rows[0].outcome == "segnata da te"


def test_job_added_by_hand_is_a_row_and_an_imported_one_in_range_only(db: Session, profile: Profile) -> None:
    db.add(Job(profile_id=profile.id, source="manuale", data={"title": "Magazziniere", "company": "Ditta Finta"},
               created_at=datetime(2026, 11, 5, 10, tzinfo=UTC)))
    db.add(Job(profile_id=profile.id, source="manuale", data={"title": "Vecchio"},
               created_at=datetime(2026, 9, 5, 10, tzinfo=UTC)))
    db.add(Job(profile_id=profile.id, source="adzuna", data={"title": "Trovato dalla ricerca"},
               created_at=datetime(2026, 11, 6, 10, tzinfo=UTC)))
    db.commit()
    rows = journal_mod.journal(db, profile, START, END)
    assert [(r.kind, r.who) for r in rows] == [("Annuncio aggiunto a mano", "Ditta Finta")]


def test_offer_row_uses_the_day_of_the_status_change_not_the_last_edit(db: Session, profile: Profile) -> None:
    from searchjob.applications.models import Application, ApplicationEvent

    job = Job(profile_id=profile.id, source="adzuna", data={"title": "Cuoco", "company": "Ditta Finta"})
    db.add(job)
    db.commit()
    app = Application(profile_id=profile.id, job_id=job.id, status="offerta", updated_at=datetime(2026, 11, 28, 9, tzinfo=UTC))
    db.add(app)
    db.add(ApplicationEvent(application_id=app.id, kind="stato_manuale", detail="offerta",
                            created_at=datetime(2026, 11, 10, 9, tzinfo=UTC)))
    db.commit()
    rows = [r for r in journal_mod.journal(db, profile, START, END) if r.kind == "Offerta"]
    assert [r.day for r in rows] == [date(2026, 11, 10)]
    assert journal_mod.journal(db, profile, date(2026, 11, 20), END) == []
