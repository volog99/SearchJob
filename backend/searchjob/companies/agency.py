"""Agenzie per il lavoro (F45): iscrizione, referente, richiamo ogni N giorni. Dati locali dell'utente."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from pydantic import BaseModel

from searchjob.companies.models import AgencyEnrollment

ROME = ZoneInfo("Europe/Rome")


def today(now: datetime) -> date:
    return now.astimezone(ROME).date()


def next_recall(row: AgencyEnrollment) -> date | None:
    """Prossima chiamata: dall'ultima, o dall'iscrizione se non hai ancora chiamato. Senza date non c'è richiamo."""
    base = row.last_call_on or row.enrolled_on
    return base + timedelta(days=row.recall_every_days) if base else None


class AgencyOut(BaseModel):
    id: str
    company_id: str
    enrolled_on: date | None
    enrolled_how: str | None
    referent_contact_id: str | None
    last_call_on: date | None
    recall_every_days: int
    next_recall_on: date | None
    overdue: bool  # il richiamo è scaduto (oggi o prima)
    missions: str | None
    notes: str | None


def to_out(row: AgencyEnrollment, now: datetime) -> AgencyOut:
    nxt = next_recall(row)
    return AgencyOut(id=str(row.id), company_id=str(row.company_id), enrolled_on=row.enrolled_on,
                     enrolled_how=row.enrolled_how,
                     referent_contact_id=str(row.referent_contact_id) if row.referent_contact_id else None,
                     last_call_on=row.last_call_on, recall_every_days=row.recall_every_days, next_recall_on=nxt,
                     overdue=bool(nxt and nxt <= today(now)), missions=row.missions, notes=row.notes)
