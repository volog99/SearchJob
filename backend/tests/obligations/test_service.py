"""Promemoria, convocazioni e registro (spec Obblighi §3, §7): ora italiana, niente doppioni, export."""

import uuid
from datetime import UTC, date, datetime

import pytest
from sqlmodel import Session, select

from searchjob.applications.models import Application
from searchjob.courses.models import CourseTaken
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.notifications.models import Notification
from searchjob.obligations import journal as journal_mod
from searchjob.obligations import service
from searchjob.profiles.models import Profile


@pytest.fixture
def profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name=f"Obblighi {uuid.uuid4().hex[:12]}",  # type: ignore[union-attr]
                preferences={"sostegni": [{"kind": "naspi", "domanda": "2026-11-01"}]})
    db.add(p)
    db.commit()
    return p


def _notes(db: Session, profile: Profile) -> list[Notification]:
    return list(db.exec(select(Notification).where(Notification.profile_id == profile.id,
                                                   Notification.kind == "obbligo")).all())


def test_reminders_7_1_0_days_once_in_italian_day(db: Session, profile: Profile) -> None:
    # «contatto_cpi» scade il 16/11: le 23:30 UTC del 14/11 sono già il 15/11 in Italia → «domani»
    late_evening = datetime(2026, 11, 14, 23, 30, tzinfo=UTC)
    assert any("domani (16/11)" in t for t, _ in service.todo(db, profile, late_evening))
    assert service.send_reminders(db, profile, late_evening) >= 1
    before = len(_notes(db, profile))
    service.send_reminders(db, profile, late_evening)
    assert len(_notes(db, profile)) == before  # nessun doppione
    assert not any("16/11" in t for t, _ in service.todo(db, profile, datetime(2026, 11, 12, 9, tzinfo=UTC)))


def test_done_hides_reminder_and_undo(db: Session, profile: Profile) -> None:
    service.mark_done(db, profile.id, "naspi", "contatto_cpi", date(2026, 11, 16))
    states = {d.key: d.state for d in service.calendar(db, profile, date(2026, 11, 15))}
    assert states["contatto_cpi"] == "fatto"
    assert not any("Contatta" in t for t, _ in service.todo(db, profile, datetime(2026, 11, 15, 9, tzinfo=UTC)))
    service.undo_done(db, profile.id, "naspi", "contatto_cpi", date(2026, 11, 16))
    assert {d.key: d.state for d in service.calendar(db, profile, date(2026, 11, 15))}["contatto_cpi"] == "da_fare"


def test_summons_reminder_and_journal_export(db: Session, profile: Profile) -> None:
    service.add_summons(db, profile.id, datetime(2026, 11, 20, 8, 30, tzinfo=UTC), "CPI di Bergamo", None)
    assert any("Convocazione alle 09:30 (CPI di Bergamo)" in t
               for t, _ in service.todo(db, profile, datetime(2026, 11, 19, 10, tzinfo=UTC)))
    job = Job(profile_id=profile.id, source="manuale", data={"title": "Magazziniere", "company": "Ditta Finta"})
    db.add(job)
    db.commit()
    db.add(Application(profile_id=profile.id, job_id=job.id, status="inviata",
                       sent_at=datetime(2026, 11, 3, 9, tzinfo=UTC), interview_at=datetime(2026, 11, 12, 9, tzinfo=UTC)))
    old = Job(profile_id=profile.id, source="manuale", data={"title": "Vecchia", "company": "Ditta Vecchia"})
    db.add(old)
    db.commit()
    db.add(Application(profile_id=profile.id, job_id=old.id, status="inviata", sent_at=datetime(2026, 9, 1, tzinfo=UTC)))
    db.add(CourseTaken(profile_id=profile.id, title="Corso HACCP", started_on=date(2026, 11, 6)))
    db.commit()
    service.mark_done(db, profile.id, "naspi", "did", date(2026, 11, 1), done_on=date(2026, 11, 2))
    rows = journal_mod.journal(db, profile, date(2026, 10, 25), date(2026, 11, 25))
    assert {r.kind for r in rows} == {"Candidatura", "Colloquio", "Corso", "Convocazione", "Obbligo"}
    assert all(r.day >= date(2026, 10, 25) for r in rows)  # la candidatura di settembre resta fuori
    csv_text = journal_mod.export_csv(rows, "Mario Finto", date(2026, 10, 25), date(2026, 11, 25)).decode("utf-8-sig")
    assert "Mario Finto" in csv_text and "dal 25/10/2026 al 25/11/2026" in csv_text and "Formato non ufficiale" in csv_text
    html = journal_mod.export_html(rows, "Mario Finto", date(2026, 10, 25), date(2026, 11, 25))
    assert "Ditta Finta" in html and "Registro delle attività di ricerca" in html


def test_no_support_no_reminders(db: Session) -> None:
    owner = db.exec(select(User)).first()
    empty = Profile(owner_id=owner.id, name="Senza sostegni")  # type: ignore[union-attr]
    db.add(empty)
    db.commit()
    assert service.calendar(db, empty) == [] and service.todo(db, empty) == []


def test_journal_has_replies_followups_and_saved_jobs_on_request(db: Session, profile: Profile) -> None:
    from searchjob.applications.models import ApplicationEvent
    from searchjob.jobs.models import JobMatch

    job = Job(profile_id=profile.id, source="manuale", data={"title": "Carrellista", "company": "Logistica Finta"})
    saved = Job(profile_id=profile.id, source="manuale", data={"title": "Mulettista", "company": "Ditta Salvata"})
    db.add_all([job, saved])
    db.commit()
    app = Application(profile_id=profile.id, job_id=job.id, status="risposta", channel="email",
                      sent_at=datetime(2026, 11, 3, 9, tzinfo=UTC), followup_sent_at=datetime(2026, 11, 10, 9, tzinfo=UTC))
    db.add(app)
    db.add(JobMatch(job_id=saved.id, profile_id=profile.id, status="salvato", saved_at=datetime(2026, 11, 4, tzinfo=UTC)))
    db.commit()
    db.add_all([ApplicationEvent(application_id=app.id, kind="risposta_colloquio", detail="Vi invitiamo",
                                 created_at=datetime(2026, 11, 11, 15, tzinfo=UTC)),
                ApplicationEvent(application_id=app.id, kind="risposta_altro", detail="?",
                                 created_at=datetime(2026, 12, 20, tzinfo=UTC))])  # fuori periodo
    db.commit()
    rows = journal_mod.journal(db, profile, date(2026, 11, 1), date(2026, 11, 30))
    got = {(r.kind, r.who, r.outcome) for r in rows}
    assert ("Risposta", "Logistica Finta", "invito al colloquio") in got
    assert ("Sollecito", "Logistica Finta", "inviato") in got
    assert not any(r.kind == "Annuncio salvato" for r in rows)  # solo su richiesta (spento per il CPI)
    with_saved = journal_mod.journal(db, profile, date(2026, 11, 1), date(2026, 11, 30), saved_jobs=True)
    assert ("Annuncio salvato", "Ditta Salvata", "salvato") in {(r.kind, r.who, r.outcome) for r in with_saved}
