"""Caratterizzazione di journal(): fissa tutte le righe di uno scenario ricco prima della riscrittura (dati finti)."""

import uuid
from datetime import UTC, date, datetime

import pytest
from sqlmodel import Session, select

from searchjob.applications.models import Application, ApplicationEvent
from searchjob.courses.models import CourseTaken
from searchjob.jobs.models import Job, JobMatch
from searchjob.models import User
from searchjob.obligations import journal as journal_mod
from searchjob.obligations.models import ObligationDone, Summons
from searchjob.profiles.models import Profile

START, END = date(2026, 11, 1), date(2026, 11, 30)


def _at(day: int, hour: int = 9) -> datetime:
    return datetime(2026, 11, day, hour, tzinfo=UTC)


@pytest.fixture
def profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name=f"Registro car {uuid.uuid4().hex[:12]}")  # type: ignore[union-attr]
    db.add(p)
    db.commit()
    return p


def _rich(db: Session, profile: Profile) -> None:
    pid = profile.id
    j1 = Job(profile_id=pid, source="adzuna", url="https://esempio.it/1",
             data={"title": "Cuoco", "company": "Ditta Uno", "url": "https://esempio.it/uno"})
    j2 = Job(profile_id=pid, source="adzuna", data={"title": "Solo titolo"})
    j3 = Job(profile_id=pid, source="adzuna", data={})
    manual = Job(profile_id=pid, source="manuale", url="https://esempio.it/m", data={"title": "A mano"},
                 created_at=_at(7))
    saved = Job(profile_id=pid, source="indeed", url="https://esempio.it/s", data={"company": "Ditta Salvata"})
    db.add_all([j1, j2, j3, manual, saved])
    db.commit()
    a1 = Application(profile_id=pid, job_id=j1.id, status="colloquio", channel="form", sent_at=_at(2),
                     followup_sent_at=_at(9), interview_at=_at(12), interview_outcome="bene",
                     interview_location="Sede Uno")
    a2 = Application(profile_id=pid, job_id=j2.id, status="offerta", channel="email", kind="spontaneous",
                     sent_at=_at(3), interview_at=_at(13), updated_at=_at(20))
    a3 = Application(profile_id=pid, job_id=j3.id, status="rifiutata", channel="pec", sent_at=_at(4))
    db.add_all([a1, a2, a3])
    db.add(JobMatch(job_id=saved.id, profile_id=pid, status="salvato", saved_at=_at(8)))
    db.add(CourseTaken(profile_id=pid, title="Corso HACCP", started_on=date(2026, 11, 6), certificate="attestato",
                       url="https://esempio.it/c"))
    db.add(CourseTaken(profile_id=pid, title="Corso senza data", created_at=_at(14)))
    db.add(Summons(profile_id=pid, at=_at(15), place="CPI Finto", done=True))
    db.add(Summons(profile_id=pid, at=_at(16)))
    # stesso giorno (17): a parità di giorno restano nell'ordine di generazione (corsi, poi convocazioni)
    db.add(Summons(profile_id=pid, at=_at(17), place="CPI Stesso Giorno"))
    db.add(CourseTaken(profile_id=pid, title="Corso stesso giorno", started_on=date(2026, 11, 17)))
    db.add(ObligationDone(profile_id=pid, kind="naspi", key="chiave_sconosciuta", due_on=date(2026, 11, 1),
                          done_on=date(2026, 11, 18)))
    db.commit()
    db.add_all([ApplicationEvent(application_id=a1.id, kind="risposta_documenti", detail="x", created_at=_at(10)),
                ApplicationEvent(application_id=a3.id, kind="risposta_rifiuto", detail="x", created_at=_at(11)),
                ApplicationEvent(application_id=a1.id, kind="altro_tipo", detail="x", created_at=_at(11))])
    db.commit()


def test_rich_scenario_rows(db: Session, profile: Profile) -> None:
    _rich(db, profile)
    got = [(r.day.day, r.kind, r.who, r.channel, r.outcome, r.link)
           for r in journal_mod.journal(db, profile, START, END, saved_jobs=True)]
    assert got == EXPECTED
    assert not any(r.kind == "Annuncio salvato" for r in journal_mod.journal(db, profile, START, END))


def test_range_excludes_everything_outside(db: Session, profile: Profile) -> None:
    _rich(db, profile)
    assert journal_mod.journal(db, profile, date(2027, 1, 1), date(2027, 1, 31), saved_jobs=True) == []


U1, ANON = "https://esempio.it/uno", "Azienda non indicata"
EXPECTED: list[tuple[int, str, str, str, str, str | None]] = [
    (20, "Offerta", "Solo titolo", "—", "ricevuta, da valutare", None),
    (18, "Obbligo", "chiave_sconosciuta", "NASPI", "fatto", None),
    (17, "Corso", "Corso stesso giorno", "formazione", "seguito", None),
    (17, "Convocazione", "CPI Stesso Giorno", "in sede", "programmata", None),
    (16, "Convocazione", "Centro per l'impiego", "in sede", "programmata", None),
    (15, "Convocazione", "CPI Finto", "in sede", "presente", None),
    (14, "Corso", "Corso senza data", "formazione", "seguito", None),
    (13, "Colloquio", "Solo titolo", "—", "fissato", None),
    (12, "Colloquio", "Ditta Uno", "Sede Uno", "andato bene", None),
    (11, "Risposta", ANON, "email", "non selezionato", None),
    (10, "Risposta", "Ditta Uno", "email", "richiesta di informazioni o documenti", U1),
    (9, "Sollecito", "Ditta Uno", "email", "inviato", U1),
    (8, "Annuncio salvato", "Ditta Salvata", "indeed", "salvato", "https://esempio.it/s"),
    (7, "Annuncio aggiunto a mano", "A mano", "inserimento a mano", "aggiunto", "https://esempio.it/m"),
    (6, "Corso", "Corso HACCP", "formazione", "seguito (attestato)", "https://esempio.it/c"),
    (4, "Candidatura", ANON, "pec", "non selezionato", None),
    (3, "Candidatura spontanea", "Solo titolo", "email", "offerta", None),
    (2, "Candidatura", "Ditta Uno", "modulo online", "colloquio", U1),
]
