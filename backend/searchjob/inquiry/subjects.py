"""Soggetti di un annuncio: azienda, agenzia, selezionatore (spec §4.2). Tappa N1."""

from sqlmodel import Session

from searchjob.inquiry.types import Subject
from searchjob.jobs.models import Job


def subjects_for(session: Session, job: Job) -> list[Subject]:
    """Azienda (`job.data["company"]`), agenzia e persona (`JobContact(kind="person")`, `employer` = azienda o
    agenzia). Senza nome il soggetto non si crea: annuncio vuoto = lista vuota, mai un errore."""
    raise NotImplementedError
