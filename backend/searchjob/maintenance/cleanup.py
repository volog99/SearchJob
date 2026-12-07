"""Pulizia proposta, mai automatica (spec otto funzioni §2.6).

Candidati: annunci scartati o scaduti da più di N mesi che l'utente non usa più (nessuna candidatura, lettera,
contatto, appunto o CV adattato collegati; mai i salvati) e file dell'archivio il cui proprietario non esiste più.
Prima si conta (`preview_cleanup`), poi si cancella solo su conferma (`apply_cleanup`) e dopo un backup verificato;
la proposta si rifà dopo il backup e il criterio resta anche nella DELETE (l'utente può usare un annuncio nel frattempo).
"""

import shutil
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from pydantic import BaseModel
from sqlalchemy import and_, delete, exists, func, or_, text
from sqlmodel import Session, col, select
from sqlmodel.sql.expression import SelectOfScalar

from searchjob.applications.models import Application
from searchjob.contacts.models import ContactLink
from searchjob.documents.models import Document
from searchjob.jobs.models import Job, JobMatch
from searchjob.maintenance.service import (
    Locations,
    MaintenanceBusy,
    _lock,
    _rotate,
    backup_database,
    new_backup_dir,
)
from searchjob.notes.models import NoteLink

DEFAULT_MONTHS = 6
MIN_AGE = timedelta(days=1)  # un file appena scritto può non avere ancora la sua riga nel database
APP_FOLDERS = ("forms", "screenshots", "cv_inviati")  # files/<cartella>/<id candidatura>/…
DATE = "[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]*"
_CHUNK = 500
SUFFIX = "_pulizia"


class CleanupReport(BaseModel):
    months: int
    jobs: int = 0
    files: int = 0
    bytes: int = 0


def _cutoff(months: int, now: datetime) -> datetime:
    return now - timedelta(days=30 * months)


def _old_jobs(months: int, now: datetime) -> SelectOfScalar[uuid.UUID]:
    cutoff = _cutoff(months, now)
    expires = func.json_extract(Job.data, "$.expires_at")
    discarded = and_(col(JobMatch.status) == "scartato",
                     or_(and_(col(JobMatch.discarded_at).is_not(None), col(JobMatch.discarded_at) < cutoff),
                         and_(col(JobMatch.discarded_at).is_(None), col(Job.created_at) < cutoff)))
    expired = and_(expires.op("GLOB")(DATE), func.substr(expires, 1, 10) < cutoff.date().isoformat())
    return (
        select(Job.id)
        .outerjoin(JobMatch, col(JobMatch.job_id) == Job.id)
        .where(or_(col(JobMatch.status).is_(None), col(JobMatch.status) != "salvato"))
        .where(or_(discarded, expired))
        .where(~exists().where(col(Application.job_id) == Job.id))
        .where(~exists().where(col(ContactLink.job_id) == Job.id))
        .where(~exists().where(col(NoteLink.target_kind) == "job", col(NoteLink.target_id) == Job.id))
        .where(~exists().where(col(Document.job_id) == Job.id))  # allegati salvati dall'annuncio
        # tabella di `applications` non esposta: si guarda per nome, senza importarne gli interni
        .where(text("NOT EXISTS (SELECT 1 FROM profile_letter WHERE profile_letter.job_id = job.id)"))
        .where(text("NOT EXISTS (SELECT 1 FROM generated_cv WHERE generated_cv.job_id = job.id)"))
    )


def old_job_ids(session: Session, months: int, now: datetime) -> list[uuid.UUID]:
    return list(session.exec(_old_jobs(months, now)))


def _is_uuid(value: str) -> bool:
    try:
        uuid.UUID(value)
    except ValueError:
        return False
    return True


def orphan_files(session: Session, loc: Locations, now: datetime) -> list[Path]:
    """File di documenti cancellati o di candidature che non esistono più; tutto il resto resta."""
    root = loc.files_dir
    if not root.is_dir():
        return []
    documents = set(session.exec(select(Document.storage_path)))
    applications = {str(i) for i in session.exec(select(Application.id))}
    newest = (now - MIN_AGE).timestamp()
    out: list[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.stat().st_mtime > newest:
            continue
        parts = path.relative_to(root).parts
        if len(parts) >= 3 and parts[0] in APP_FOLDERS and _is_uuid(parts[1]):
            orphan = parts[1] not in applications
        elif len(parts) == 2 and _is_uuid(parts[0]) and _is_uuid(Path(parts[1]).stem):
            orphan = "/".join(parts) not in documents
        else:
            orphan = False  # cartelle o nomi che la pulizia non conosce: non si toccano
        if orphan:
            out.append(path)
    return out


def _job_bytes(session: Session, ids: list[uuid.UUID]) -> int:
    total = 0
    for i in range(0, len(ids), _CHUNK):
        size = func.coalesce(func.length(Job.raw_text), 0) + func.coalesce(func.length(Job.data), 0)
        total += session.exec(select(func.coalesce(func.sum(size), 0))
                              .where(col(Job.id).in_(ids[i:i + _CHUNK]))).one()
    return int(total)


def preview_cleanup(session: Session, loc: Locations, months: int, now: datetime) -> CleanupReport:
    ids, files = old_job_ids(session, months, now), orphan_files(session, loc, now)
    size = _job_bytes(session, ids) + sum(p.stat().st_size for p in files)
    return CleanupReport(months=months, jobs=len(ids), files=len(files), bytes=size)


def apply_cleanup(session: Session, loc: Locations, months: int, now: datetime) -> CleanupReport:
    """Da chiamare solo dopo la conferma dell'utente: backup del database e dei file, poi la cancellazione."""
    if not old_job_ids(session, months, now) and not orphan_files(session, loc, now):
        return CleanupReport(months=months)
    db = loc.db_path
    if db is None or not db.is_file():
        raise RuntimeError("Database non trovato: senza backup non si cancella nulla")
    if not _lock.acquire(blocking=False):
        raise MaintenanceBusy("Manutenzione già in corso")
    try:
        session.rollback()  # nessuna transazione aperta durante il backup
        folder = new_backup_dir(loc, now, SUFFIX)
        backup_database(db, folder)
        # dopo il backup: ciò che l'utente ha usato nel frattempo non è più nella proposta
        ids, files = old_job_ids(session, months, now), orphan_files(session, loc, now)
        report = CleanupReport(months=months, jobs=len(ids), files=len(files),
                               bytes=_job_bytes(session, ids) + sum(p.stat().st_size for p in files))
        _copy_files(loc, files, folder)
        session.rollback()
        jobs = 0
        for i in range(0, len(ids), _CHUNK):  # abbinamento, contatti dell'annuncio e affinità: ON DELETE CASCADE
            chunk = ids[i:i + _CHUNK]  # il criterio resta nella DELETE: nessuna finestra tra calcolo e cancellazione
            done = session.exec(delete(Job).where(col(Job.id).in_(chunk), col(Job.id).in_(_old_jobs(months, now))))
            jobs += max(done.rowcount, 0)
        session.commit()
        for path in files:
            path.unlink(missing_ok=True)
            _remove_empty_parents(path.parent, loc.files_dir)
        _rotate(loc, SUFFIX)
    finally:
        _lock.release()
    return report.model_copy(update={"jobs": jobs})


def _copy_files(loc: Locations, files: list[Path], folder: Path) -> None:
    """I file da cancellare finiscono nel backup; se la copia non riesce non si cancella nulla."""
    try:
        for path in files:
            target = folder / "files" / path.relative_to(loc.files_dir)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
    except OSError:
        shutil.rmtree(folder, ignore_errors=True)
        raise


def _remove_empty_parents(folder: Path, root: Path) -> None:
    while folder != root and root in folder.parents:
        try:
            folder.rmdir()
        except OSError:
            return
        folder = folder.parent
