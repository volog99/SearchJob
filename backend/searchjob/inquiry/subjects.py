"""Soggetti di un annuncio: azienda, agenzia, selezionatore (spec §4.2). Tappa N1.

Tutto facoltativo: senza nome un soggetto non si crea, e un annuncio vuoto dà una lista vuota (mai un errore)."""

import re
from urllib.parse import urlsplit

from sqlmodel import Session, col, select

from searchjob.inquiry.relevance import fold, name_words
from searchjob.inquiry.types import Subject
from searchjob.jobs import agency_of, is_aggregator
from searchjob.jobs.models import Job, JobContact, JobPosting

NAME_MAX = 200
MAX_PEOPLE = 2  # selezionatori per annuncio: oltre, sono quasi sempre firme di un'intera squadra


def _clean(value: object) -> str:
    return " ".join(str(value or "").split())[:NAME_MAX] if isinstance(value, str) else ""


def _host(url: str) -> str:
    return (urlsplit(url).hostname or "").lower().removeprefix("www.")


def _own_domain(urls: list[str], company: str) -> str | None:
    """Dominio dell'azienda: il primo indirizzo che non è un portale né il sito di un'agenzia e che nel nome
    dell'host contiene una parola del nome dell'azienda (così un portale fuori elenco non diventa «suo»)."""
    words = [w for w in name_words(company).split() if len(w) >= 4] or [name_words(company).replace(" ", "")]
    for url in urls:
        host = _host(url)
        compact = re.sub(r"[^a-z0-9.]", "", host)
        if (host and not is_aggregator(url) and agency_of(JobPosting(url=url)) is None
                and any(w and w in compact for w in words)):
            return host
    return None


def _find_vat(text: str) -> str | None:
    """Partita IVA con `jobs.vat.find_vat` di T7, se è già unita; altrimenti nessuna (import protetto)."""
    if not text:
        return None
    try:
        from searchjob.jobs import find_vat
    except ImportError:
        return None
    found = find_vat(text)
    return str(found) if found else None


def _people(session: Session, job: Job) -> list[str]:
    rows = session.exec(select(JobContact).where(JobContact.job_id == job.id, JobContact.kind == "person")
                        .order_by(col(JobContact.found_at), col(JobContact.id))).all()
    names: dict[str, str] = {}
    for row in rows:
        name = _clean(row.value)
        if name and fold(name) and fold(name) not in names:
            names[fold(name)] = name
    return list(names.values())[:MAX_PEOPLE]


def subjects_for(session: Session, job: Job) -> list[Subject]:
    """Azienda (`job.data["company"]`), agenzia (`jobs/data/agencies.yaml`) e persona (`JobContact(kind="person")`,
    `employer` = agenzia se c'è, altrimenti azienda). Senza nome il soggetto non si crea."""
    data = job.data if isinstance(job.data, dict) else {}
    company = _clean(data.get("company"))
    city = _clean(data.get("comune")) or _clean(data.get("location")) or None
    urls = [u for u in (_clean(data.get("apply_url")), _clean(data.get("url")), _clean(job.url)) if u]
    # testo intero, senza il taglio dei nomi: la partita IVA sta spesso in fondo all'annuncio
    text = "\n".join(t for t in (job.raw_text, data.get("description")) if isinstance(t, str) and t)

    subjects: list[Subject] = []
    agency: str | None = None
    if company and agency_of(JobPosting(company=company)):
        agency = company  # l'azienda dell'annuncio è l'agenzia stessa
        subjects.append(Subject(kind="agenzia", name=company, city=city, vat=_find_vat(text),
                                domain=next((_host(u) for u in urls if agency_of(JobPosting(url=u))), None)))
    else:
        if company:
            subjects.append(Subject(kind="azienda", name=company, city=city, domain=_own_domain(urls, company),
                                    vat=_find_vat(text)))
        agency_url = next((u for u in urls if agency_of(JobPosting(url=u))), None)
        if agency_url:
            agency = agency_of(JobPosting(url=agency_url))
            subjects.append(Subject(kind="agenzia", name=agency or "", domain=_host(agency_url)))
    employer = agency or company or None
    subjects += [Subject(kind="persona", name=name, employer=employer) for name in _people(session, job)]
    return subjects
