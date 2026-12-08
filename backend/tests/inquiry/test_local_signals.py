"""Segnali locali dell'annuncio (spec §4.2, §12): etichette e `scam_flags` salvati diventano prove `annuncio`
senza ricalcolo; annuncio senza etichette = nessuna prova; mai i segnali di un altro profilo."""

import uuid

import pytest
from sqlmodel import Session

import searchjob.jobs.scam
import searchjob.jobs.staleness
from searchjob.inquiry.collectors.local import local_evidence, signals
from searchjob.jobs.models import Job, JobMatch
from searchjob.models import User
from searchjob.profiles.models import Profile

LABELS = [
    {"kind": "ripubblicato", "text": "Ripubblicato spesso", "malus": 5},
    {"kind": "testo_vago", "text": "Testo vago", "malus": 3, "help": "Poche informazioni sul lavoro"},
    {"kind": "altro_non_suo", "text": "Etichetta di un'altra funzione", "malus": 0},
    {"kind": "fantasma"},
]
FLAGS = ["Richiesta di denaro", "Richiesta di denaro", "Annuncio anonimo: azienda non indicata"]


def _job(db: Session, match: bool = True, **fields: object) -> Job:
    user = User(email=f"segnali-{uuid.uuid4().hex[:12]}@example.com", hashed_password="x")
    db.add(user)
    db.flush()
    profile = Profile(owner_id=user.id, name="Segnali")
    db.add(profile)
    db.flush()
    job = Job(profile_id=profile.id, url="https://portale.example.it/annuncio/1", data={})
    db.add(job)
    db.flush()
    if match:
        db.add(JobMatch(job_id=job.id, profile_id=profile.id, **fields))  # type: ignore[arg-type]
    db.commit()
    return job


def test_labels_and_flags_become_certain_evidence(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    def never(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("i segnali non si ricalcolano")

    monkeypatch.setattr(searchjob.jobs.staleness, "refresh_labels", never)
    monkeypatch.setattr(searchjob.jobs.scam, "scam_signals", never)
    job = _job(db, labels=LABELS, scam_flags=FLAGS)
    found = local_evidence(db, job)
    assert [(e.title, e.excerpt) for e in found] == [
        ("Segnale dell'annuncio", "Ripubblicato spesso"),
        ("Segnale dell'annuncio", "Testo vago: Poche informazioni sul lavoro"),
        ("Segnale di possibile truffa", "Richiesta di denaro"),
        ("Segnale di possibile truffa", "Annuncio anonimo: azienda non indicata"),
    ]
    assert {(e.category, e.site, e.match, e.url) for e in found} == {
        ("annuncio", "annuncio", "certa", "https://portale.example.it/annuncio/1")}


def test_no_labels_no_match_no_evidence(db: Session) -> None:
    assert local_evidence(db, _job(db)) == []
    assert local_evidence(db, _job(db, match=False)) == []
    assert signals(Job(profile_id=uuid.uuid4(), data={}), None) == []


def test_another_profile_match_is_ignored(db: Session) -> None:
    other = _job(db, match=False)
    job = _job(db, match=False)
    db.add(JobMatch(job_id=job.id, profile_id=other.profile_id, scam_flags=FLAGS))
    db.commit()
    assert local_evidence(db, job) == []
