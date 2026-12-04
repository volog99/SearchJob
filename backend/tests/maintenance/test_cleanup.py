"""Pulizia proposta (spec otto funzioni §2.6): annunci scartati o scaduti da più di N mesi senza candidatura e file
orfani. Si conta prima, si cancella solo con la conferma e dopo un backup; mai ciò che l'utente usa ancora."""

import os
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlmodel import Session

from searchjob.applications.models import Application
from searchjob.contacts.models import Contact, ContactLink
from searchjob.cv.models import GeneratedCV
from searchjob.documents.models import Document
from searchjob.jobs.models import Job, JobMatch
from searchjob.maintenance import (
    Locations,
    apply_cleanup,
    old_job_ids,
    orphan_files,
    preview_cleanup,
)
from searchjob.maintenance.service import backup_database
from searchjob.notes.models import Note, NoteLink
from tests.maintenance.helpers import data_with_db, make_profile

NOW = datetime(2026, 12, 3, 10, 0, tzinfo=UTC)
OLD = NOW - timedelta(days=250)  # più di 6 mesi
RECENT = NOW - timedelta(days=20)


def _job(s: Session, profile_id: uuid.UUID, title: str, *, status: str | None = None,
         discarded_at: datetime | None = None, expires: str | None = None) -> uuid.UUID:
    data = {"title": title, **({"expires_at": expires} if expires else {})}
    job = Job(profile_id=profile_id, data=data, raw_text="testo " * 50, created_at=OLD)
    s.add(job)
    s.commit()
    if status:
        s.add(JobMatch(job_id=job.id, profile_id=profile_id, status=status, discarded_at=discarded_at))
        s.commit()
    return job.id


def _scenario(s: Session) -> tuple[set[uuid.UUID], set[uuid.UUID]]:
    """(da pulire, da tenere)."""
    p = make_profile(s)
    gone = {
        _job(s, p.id, "Scartato vecchio", status="scartato", discarded_at=OLD),
        _job(s, p.id, "Scaduto vecchio", expires=(OLD.date()).isoformat()),
        _job(s, p.id, "Scaduto vecchio con ora", status="nuovo", expires=f"{OLD.date()}T23:59:00Z"),
    }
    kept = {
        _job(s, p.id, "Scartato di recente", status="scartato", discarded_at=RECENT),
        _job(s, p.id, "Scaduto di recente", expires=RECENT.date().isoformat()),
        _job(s, p.id, "Salvato e scaduto", status="salvato", expires=OLD.date().isoformat()),
        _job(s, p.id, "Scadenza illeggibile", expires="entro fine mese"),
        _job(s, p.id, "Senza scadenza"),
    }
    with_app = _job(s, p.id, "Scartato con candidatura", status="scartato", discarded_at=OLD)
    s.add(Application(profile_id=p.id, job_id=with_app))
    with_contact = _job(s, p.id, "Scartato con contatto", status="scartato", discarded_at=OLD)
    contact = Contact(profile_id=p.id, name="Referente Finto", email="hr@ditta-finta.it")
    s.add(contact)
    s.commit()
    s.add(ContactLink(contact_id=contact.id, job_id=with_contact, origin="manuale"))
    with_note = _job(s, p.id, "Scartato con appunto", status="scartato", discarded_at=OLD)
    note = Note(profile_id=p.id, content="appunto")
    s.add(note)
    s.commit()
    s.add(NoteLink(note_id=note.id, target_kind="job", target_id=with_note, snippet="appunto"))
    with_cv = _job(s, p.id, "Scartato con CV adattato", status="scartato", discarded_at=OLD)
    s.add(GeneratedCV(profile_id=p.id, style="classico", version=1, job_id=with_cv, purpose="annuncio"))
    with_file = _job(s, p.id, "Scartato con allegato salvato", status="scartato", discarded_at=OLD)
    s.add(Document(profile_id=p.id, sha256="allegato", original_name="bando.pdf", storage_path="x",
                   category="annuncio", job_id=with_file))
    s.commit()
    return gone, kept | {with_app, with_contact, with_note, with_cv, with_file}


def test_old_jobs_are_only_the_unused_ones(tmp_path: Path) -> None:
    with data_with_db(tmp_path) as (_loc, engine), Session(engine) as s:
        gone, kept = _scenario(s)
        found = set(old_job_ids(s, 6, NOW))
    assert found == gone and not found & kept


def test_empty_database_has_nothing_to_clean(tmp_path: Path) -> None:
    with data_with_db(tmp_path) as (loc, engine), Session(engine) as s:
        p = preview_cleanup(s, loc, 6, NOW)
        assert (p.jobs, p.files, p.bytes) == (0, 0, 0)
        done = apply_cleanup(s, loc, 6, NOW)
    assert (done.jobs, done.files) == (0, 0)
    assert not (loc.data_dir / "backup").exists()  # niente da pulire: nessun backup inutile


def _file(root: Path, rel: str, *, age: timedelta = timedelta(days=3)) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * 1000)
    stamp = (NOW - age).timestamp()
    os.utime(path, (stamp, stamp))
    return path


def test_orphan_files_only_when_the_owner_is_surely_gone(tmp_path: Path) -> None:
    with data_with_db(tmp_path) as (loc, engine), Session(engine) as s:
        p = make_profile(s)
        job = Job(profile_id=p.id, data={"title": "x"})
        s.add(job)
        s.commit()
        app = Application(profile_id=p.id, job_id=job.id)
        doc_id = uuid.uuid4()
        s.add_all([app, Document(id=doc_id, profile_id=p.id, sha256="a" * 64, original_name="cv.pdf",
                                 storage_path=f"{p.id}/{doc_id}.pdf")])
        s.commit()
        root = loc.files_dir
        kept = {_file(root, f"{p.id}/{doc_id}.pdf"), _file(root, f"forms/{app.id}/cv-a.pdf"),
                _file(root, f"screenshots/{app.id}/1-01.png"), _file(root, "altro/leggimi.txt"),
                _file(root, f"{p.id}/{uuid.uuid4()}.pdf", age=timedelta(hours=2))}  # appena scritto
        orphans = {_file(root, f"{p.id}/{uuid.uuid4()}.pdf"), _file(root, f"forms/{uuid.uuid4()}/cv-b.pdf"),
                   _file(root, f"screenshots/{uuid.uuid4()}/1-01.png")}
        found = set(orphan_files(s, loc, NOW))
    assert found == orphans and not found & kept


def test_missing_files_folder(tmp_path: Path) -> None:
    with data_with_db(tmp_path) as (loc, engine), Session(engine) as s:
        assert orphan_files(s, loc, NOW) == []


def test_apply_makes_a_backup_first_then_removes_only_the_proposal(tmp_path: Path) -> None:
    with data_with_db(tmp_path) as (loc, engine), Session(engine) as s:
        gone, kept = _scenario(s)
        orphan = _file(loc.files_dir, f"forms/{uuid.uuid4()}/cv.pdf")
        before = preview_cleanup(s, loc, 6, NOW)
        assert (before.jobs, before.files) == (3, 1) and before.bytes > 1000
        done = apply_cleanup(s, loc, 6, NOW)
        assert (done.jobs, done.files) == (3, 1)
        s.expire_all()
        assert all(s.get(Job, i) is None for i in gone)
        assert all(s.get(Job, i) is not None for i in kept)
        assert not orphan.exists()
    backups = list((loc.data_dir / "backup").iterdir())
    assert len(backups) == 1 and (backups[0] / "searchjob.db").is_file()
    saved = backups[0] / "files" / orphan.relative_to(loc.files_dir)
    assert saved.read_bytes() == b"x" * 1000  # il file cancellato è nel backup


def test_apply_refuses_without_a_database_to_back_up(tmp_path: Path) -> None:
    with data_with_db(tmp_path) as (loc, engine), Session(engine) as s:
        _scenario(s)
        nowhere = Locations(data_dir=loc.data_dir, db_path=None)
        with pytest.raises(RuntimeError):
            apply_cleanup(s, nowhere, 6, NOW)
        assert len(old_job_ids(s, 6, NOW)) == 3  # nulla cancellato


def test_a_job_used_while_the_backup_runs_is_kept(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """La proposta si rifà dopo il backup: una candidatura nata nel frattempo salva il suo annuncio."""
    with data_with_db(tmp_path) as (loc, engine), Session(engine) as s:
        gone, _kept = _scenario(s)
        used = sorted(gone)[0]
        real = backup_database

        def backup_while_the_user_applies(src: Path, folder: Path) -> None:
            real(src, folder)
            with Session(engine) as other:
                job = other.get(Job, used)
                assert job is not None
                other.add(Application(profile_id=job.profile_id, job_id=used))
                other.commit()

        monkeypatch.setattr("searchjob.maintenance.cleanup.backup_database", backup_while_the_user_applies)
        done = apply_cleanup(s, loc, 6, NOW)
        s.expire_all()
        assert s.get(Job, used) is not None and done.jobs == 2


def test_cleanup_backups_keep_the_last_three(tmp_path: Path) -> None:
    with data_with_db(tmp_path) as (loc, engine), Session(engine) as s:
        for i in range(4):
            _file(loc.files_dir, f"forms/{uuid.uuid4()}/cv.pdf")
            assert apply_cleanup(s, loc, 6, NOW + timedelta(minutes=i)).files == 1
    left = list(loc.backup_dir.iterdir())
    assert len(left) == 3 and all(p.name.endswith("_pulizia") and (p / ".ok").is_file() for p in left)
