"""Ricerca veloce: al massimo 8 risultati per tipo, ordinati con bm25, sempre e solo del profilo indicato.
Una query per tipo; una ricerca vuota o di un carattere non tocca il database."""

import json
import re
import uuid
from datetime import UTC, date, datetime, time, timedelta
from itertools import islice
from typing import Any

from sqlalchemy import or_, text
from sqlmodel import Session, col, select

from searchjob.applications.models import Application
from searchjob.companies.models import Company
from searchjob.contacts.models import Contact
from searchjob.core import clock
from searchjob.jobs.models import Job
from searchjob.quicksearch import dates, sections
from searchjob.quicksearch import index as _index  # noqa: F401 - registra tabelle e trigger su create_all
from searchjob.quicksearch.text import fold

LIMIT = 8
EMPTY: dict[str, list[dict[str, str]]] = {"jobs": [], "companies": [], "contacts": []}

_SQL = {
    "jobs": "SELECT job.id, job.data FROM job_fts JOIN job ON job.rowid = job_fts.rowid "
            "WHERE job_fts MATCH :q AND job.profile_id = :p ORDER BY bm25(job_fts) LIMIT :n",
    "companies": "SELECT company.id, company.name, company.municipality FROM company_fts "
                 "JOIN company ON company.rowid = company_fts.rowid "
                 "WHERE company_fts MATCH :q AND company.profile_id = :p ORDER BY bm25(company_fts) LIMIT :n",
    "contacts": "SELECT contact.id, contact.name, contact.email, contact.phone, contact.company_name, contact.role "
                "FROM contact_fts JOIN contact ON contact.rowid = contact_fts.rowid "
                "WHERE contact_fts MATCH :q AND contact.profile_id = :p AND contact.origin != 'linkedin' "
                "ORDER BY bm25(contact_fts) LIMIT :n",  # la rete LinkedIn importata resta nascosta (scelta 2b)
}


def words(q: str) -> list[str]:
    """Parole da cercare: solo lettere e cifre (niente sintassi FTS dell'utente), al massimo 8."""
    found = re.findall(r"\w+", q or "")
    return found[:8] if len("".join(found)) >= 2 else []


def _match(found: list[str]) -> str:
    return " ".join(f'"{w}"*' for w in found)  # ogni parola come prefisso, tutte richieste


def _uid(value: Any) -> str:
    return str(uuid.UUID(hex=value) if isinstance(value, str) and "-" not in value else value)


def _job(row: Any) -> dict[str, str]:
    data = json.loads(row[1]) if isinstance(row[1], str) else (row[1] or {})
    place = data.get("comune") or data.get("location")
    return {"id": _uid(row[0]), "title": data.get("title") or "Annuncio",
            "subtitle": " · ".join(str(x) for x in (data.get("company"), place) if x)}


def _company(row: Any) -> dict[str, str]:
    return {"id": _uid(row[0]), "title": row[1] or "Azienda", "subtitle": row[2] or ""}


def _contact(row: Any) -> dict[str, str]:
    return {"id": _uid(row[0]), "title": row[1] or row[2] or row[3] or "Contatto",
            "subtitle": " · ".join(x for x in (row[5], row[4]) if x)}


_ROW = {"jobs": _job, "companies": _company, "contacts": _contact}


def search(session: Session, profile_id: uuid.UUID, q: str) -> dict[str, list[dict[str, str]]]:
    found = words(q)
    if not found:
        return {k: [] for k in EMPTY}
    if session.get_bind().dialect.name != "sqlite":
        return _search_like(session, profile_id, found)
    params = {"q": _match(found), "p": profile_id.hex, "n": LIMIT}
    return {kind: [_ROW[kind](r) for r in session.execute(text(sql), params).all()] for kind, sql in _SQL.items()}


def _search_like(session: Session, profile_id: uuid.UUID, found: list[str]) -> dict[str, list[dict[str, str]]]:
    """Ripiego senza FTS5 (database non SQLite): LIKE sui campi principali."""
    like = f"%{' '.join(found)}%"
    jobs = session.exec(select(Job).where(Job.profile_id == profile_id).limit(500)).all()
    jobs_out = [_job((j.id, j.data)) for j in jobs
                if " ".join(found).lower() in json.dumps(j.data, ensure_ascii=False).lower()][:LIMIT]
    companies = session.exec(select(Company).where(Company.profile_id == profile_id,
                                                   col(Company.name).ilike(like)).limit(LIMIT)).all()
    contacts = session.exec(select(Contact).where(Contact.profile_id == profile_id, Contact.origin != "linkedin", or_(
        col(Contact.name).ilike(like), col(Contact.company_name).ilike(like))).limit(LIMIT)).all()
    return {"jobs": jobs_out,
            "companies": [_company((c.id, c.name, c.municipality)) for c in companies],
            "contacts": [_contact((c.id, c.name, c.email, c.phone, c.company_name, c.role)) for c in contacts]}


def _day_range(day_start: date, day_end: date) -> tuple[datetime, datetime]:
    """Dal primo istante del primo giorno all'ultimo del secondo, ora di Roma, in UTC (come le date salvate)."""
    start = datetime.combine(day_start, time.min, tzinfo=clock.ROME).astimezone(UTC)
    end = datetime.combine(day_end + timedelta(days=1), time.min, tzinfo=clock.ROME).astimezone(UTC)
    return start, end


def _by_date(session: Session, profile_id: uuid.UUID,
             query: dates.DateQuery) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Annunci arrivati e candidature inviate nel periodo; le altre parole della frase restringono per titolo."""
    start, end = _day_range(query.start, query.end)
    wanted = fold(query.rest)
    jobs = session.exec(select(Job).where(Job.profile_id == profile_id, Job.created_at >= start, Job.created_at < end)
                        .order_by(col(Job.created_at).desc()))
    sent = session.exec(select(Application, Job).join(Job, col(Job.id) == col(Application.job_id))
                        .where(Application.profile_id == profile_id, col(Application.sent_at) >= start,
                               col(Application.sent_at) < end).order_by(col(Application.sent_at).desc()))

    def keep(job: Job) -> bool:
        return not wanted or all(w in fold(json.dumps(job.data or {}, ensure_ascii=False)) for w in wanted.split())

    # Nessun limite prima del filtro (un taglio a 200 nascondeva l'annuncio giusto): il periodo è già ristretto dalla
    # data, e si smette a LIMIT risultati. Il testo si confronta senza accenti, che nel JSON salvato sono escape:
    # per questo il filtro per parole non si può scrivere in SQL.
    jobs_out = [_job((j.id, j.data)) for j in islice((j for j in jobs if keep(j)), LIMIT)]
    apps_out = [{**_job((job.id, job.data)), "id": str(application.id)}
                for application, job in islice(((a, j) for a, j in sent if keep(j)), LIMIT)]
    return jobs_out, apps_out


def search_all(session: Session, profile_id: uuid.UUID, q: str, *, today: date | None = None) -> dict[str, Any]:
    """Ricerca di Ctrl K: annunci, aziende e contatti (FTS), sezioni con sinonimi e date in parole.
    Con una data («ieri», «3 dicembre») gli annunci sono quelli del periodo e compaiono le candidature inviate;
    aziende e contatti si cercano comunque, così un cognome come «Maggio» non si perde."""
    parsed = dates.parse(q, today or clock.today_rome())
    base = search(session, profile_id, parsed.rest if parsed and fold(parsed.rest) else q)
    out: dict[str, Any] = {**base, "applications": [], "sections": sections.find(q), "when": None}
    if parsed:
        out["jobs"], out["applications"] = _by_date(session, profile_id, parsed)
        out["when"] = parsed.label
    return out
