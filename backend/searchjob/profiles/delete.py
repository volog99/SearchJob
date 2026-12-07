"""Gestione dei profili: nomi unici, riepilogo di ciò che si perde, controlli ed eliminazione (spec 2026-11-10 §2)."""

import logging
import uuid
from collections.abc import Callable
from typing import Any

from fastapi import HTTPException
from sqlmodel import Session, SQLModel, col, func, select

from searchjob.applications.models import Application
from searchjob.contacts.models import Contact
from searchjob.core import files
from searchjob.core.tasks import Task
from searchjob.documents.models import Document
from searchjob.jobs import delete_raw_data
from searchjob.jobs.models import Job, Source
from searchjob.profiles.models import Profile

log = logging.getLogger(__name__)

NO_NAME = "Profilo senza nome"
DUPLICATE = "Hai già un profilo con questo nome"
WRONG_NAME = "Il nome non coincide"
ONLY_PROFILE = "È il tuo unico profilo: creane un altro prima di eliminarlo"
BUSY = "C'è un lavoro in corso su questo profilo: riprova tra qualche minuto"


class ProfileDeleteSummary(SQLModel):
    jobs: int
    applications: int
    documents: int
    contacts: int


def display_name(profile: Profile) -> str:
    return (profile.name or "").strip() or NO_NAME


def _key(name: str | None) -> str:
    return (name or "").strip().casefold()


def check_unique_name(session: Session, owner_id: uuid.UUID, name: str, *, exclude: uuid.UUID | None = None) -> None:
    """409 se lo stesso utente ha già un profilo con questo nome (maiuscole e spazi ai lati ignorati)."""
    rows = session.exec(select(Profile.id, Profile.name).where(Profile.owner_id == owner_id)).all()
    if _key(name) in {_key(n) for pid, n in rows if pid != exclude}:
        raise HTTPException(status_code=409, detail=DUPLICATE)


def _count(session: Session, model: Any, profile_id: uuid.UUID) -> int:
    return session.exec(select(func.count()).select_from(model).where(model.profile_id == profile_id)).one()


def summary(session: Session, profile_id: uuid.UUID) -> ProfileDeleteSummary:
    return ProfileDeleteSummary(jobs=_count(session, Job, profile_id),
                                applications=_count(session, Application, profile_id),
                                documents=_count(session, Document, profile_id),
                                contacts=_count(session, Contact, profile_id))


def _related_tasks(session: Session, profile_id: uuid.UUID, app_ids: list[uuid.UUID]) -> list[Task]:
    """Task in coda o in corso del profilo, dei suoi documenti o delle sue candidature."""
    docs = session.exec(select(Document.id).where(Document.profile_id == profile_id)).all()
    keys = {("profile_id", str(profile_id))} | {("document_id", str(d)) for d in docs} | \
        {("application_id", str(a)) for a in app_ids}
    pending = session.exec(select(Task).where(col(Task.status).in_(("queued", "running")))).all()
    return [t for t in pending if any((k, str(v)) in keys for k, v in (t.payload or {}).items())]


def delete_profile(session: Session, profile: Profile, confirm: str | None) -> None:
    """Controlli, poi cancellazione (le righe collegate vanno via in CASCADE) e pulizia dei file su disco."""
    if not confirm or _key(confirm) != _key(display_name(profile)):
        raise HTTPException(status_code=422, detail=WRONG_NAME)
    owned = session.exec(select(func.count()).select_from(Profile).where(Profile.owner_id == profile.owner_id)).one()
    if owned <= 1:
        raise HTTPException(status_code=409, detail=ONLY_PROFILE)
    app_ids = list(session.exec(select(Application.id).where(Application.profile_id == profile.id)).all())
    related = _related_tasks(session, profile.id, app_ids)
    if any(t.status == "running" for t in related):
        raise HTTPException(status_code=409, detail=BUSY)
    for task in related:
        session.delete(task)
    profile_id = profile.id
    sources = _source_ids(session, [profile_id])  # letti prima: dopo il commit le fonti non ci sono più
    session.delete(profile)
    session.commit()
    _remove_files(profile_id, app_ids)
    delete_raw_data(sources)


def _source_ids(session: Session, profile_ids: list[uuid.UUID]) -> list[uuid.UUID]:
    return list(session.exec(select(Source.id).where(col(Source.profile_id).in_(profile_ids))).all())


def _remove_files(profile_id: uuid.UUID, app_ids: list[uuid.UUID]) -> None:
    """Pulizia «best effort» dopo il commit: un file mancante o bloccato non annulla l'eliminazione."""
    dirs = [str(profile_id)] + [f"{kind}/{a}" for a in app_ids for kind in ("forms", "screenshots", "cv_inviati")]
    for rel in dirs:
        try:
            files.delete_dir(rel)
        except (OSError, ValueError):
            log.warning("Cartella del profilo eliminato non cancellata: %s", rel)


def owner_cleanup(session: Session, owner_id: uuid.UUID) -> Callable[[], None]:
    """Da chiamare PRIMA di eliminare un utente: restituisce la pulizia di file e segreti da eseguire dopo il commit.

    Le righe vanno via in CASCADE, ma i file dei profili (documenti d'identità compresi) e i segreti nella cassaforte no.
    """
    from searchjob.ai.models import ProviderConnection
    from searchjob.applications.models import MailAccount
    from searchjob.connectors.models import Connector
    from searchjob.core.vault import vault
    from searchjob.profiles.protected import set_category

    profiles = session.exec(select(Profile.id).where(Profile.owner_id == owner_id)).all()
    apps = {p: list(session.exec(select(Application.id).where(Application.profile_id == p)).all()) for p in profiles}
    sources = _source_ids(session, list(profiles))  # dati grezzi delle pagine rese (spec js-formati §6)
    secrets = [f"connector:{c}" for c in session.exec(select(Connector.id).where(Connector.owner_id == owner_id)).all()]
    secrets += [f"smtp:{a}" for a in
                session.exec(select(MailAccount.address).where(MailAccount.owner_id == owner_id)).all()]
    secrets += [n for n in session.exec(select(ProviderConnection.secret_name)
                                        .where(ProviderConnection.owner_id == owner_id)).all() if n]

    def run() -> None:
        for profile_id, app_ids in apps.items():
            _remove_files(profile_id, app_ids)
            set_category(profile_id, None)
        delete_raw_data(sources)
        for name in secrets:
            vault.delete_secret(name)

    return run
