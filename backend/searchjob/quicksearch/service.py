"""Ricerca veloce: al massimo 8 risultati per tipo, ordinati con bm25, sempre e solo del profilo indicato.
Una query per tipo; una ricerca vuota o di un carattere non tocca il database."""

import json
import re
import uuid
from typing import Any

from sqlalchemy import or_, text
from sqlmodel import Session, col, select

from searchjob.companies.models import Company
from searchjob.contacts.models import Contact
from searchjob.jobs.models import Job
from searchjob.quicksearch import index as _index  # noqa: F401 - registra tabelle e trigger su create_all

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
                "WHERE contact_fts MATCH :q AND contact.profile_id = :p ORDER BY bm25(contact_fts) LIMIT :n",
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
    contacts = session.exec(select(Contact).where(Contact.profile_id == profile_id, or_(
        col(Contact.name).ilike(like), col(Contact.company_name).ilike(like))).limit(LIMIT)).all()
    return {"jobs": jobs_out,
            "companies": [_company((c.id, c.name, c.municipality)) for c in companies],
            "contacts": [_contact((c.id, c.name, c.email, c.phone, c.company_name, c.role)) for c in contacts]}
