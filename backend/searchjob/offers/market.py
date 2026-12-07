"""«Rispetto al mercato» (F32): gli stipendi degli annunci già raccolti per la stessa mansione, vicino e recenti.

Non è una statistica ufficiale: con meno di MIN_ADS annunci confrontabili dice che non basta e non inventa nulla."""

import re
import statistics
import unicodedata
from datetime import UTC, datetime, timedelta

from pydantic import BaseModel
from sqlmodel import Session, select

from searchjob.applications.models import Application
from searchjob.jobs import distance_km, isco_of_title, net_monthly
from searchjob.jobs.models import Job, JobPosting, is_listing
from searchjob.offers.reference_pay import ReferencePay, reference

DAYS = 60
RADIUS_KM = 30
MIN_ADS = 5
_STOP = {"di", "da", "per", "con", "the", "and", "addetto", "addetta", "operaio", "operaia", "mf", "fm"}


class Market(BaseModel):
    count: int  # annunci confrontabili trovati
    days: int = DAYS
    radius_km: int = RADIUS_KM
    low: float | None = None  # € netti al mese
    high: float | None = None
    median: float | None = None
    offer_net: float | None = None  # lo stipendio dell'offerta, se si conosce
    position: str | None = None  # sotto | in linea | sopra
    enough: bool = False
    reference: ReferencePay | None = None  # media ufficiale Eurostat, anche senza annunci
    note: str = "Stima su annunci raccolti da SearchJob, non è una statistica ufficiale."


def _words(text: str | None) -> set[str]:
    s = unicodedata.normalize("NFD", (text or "").lower())
    plain = "".join(c for c in s if not unicodedata.combining(c))
    return {w for w in re.findall(r"[a-z]{3,}", plain) if w not in _STOP}


def _monthly(p: JobPosting) -> float | None:
    """Netto al mese di un annuncio, solo se l'unità è confrontabile (mai €/ora o importi senza unità chiara)."""
    value = p.salary_max or p.salary_min
    if not value:
        return None
    if p.salary_unit == "ral" and value >= 5000:
        net = net_monthly(value, comune=p.comune or p.location)
        return net.value if net else None
    if p.salary_unit == "netto_mese" and 300 <= value <= 10000:
        return float(value)
    return None  # unità mancante o che non torna con l'importo: non è un dato


def market(session: Session, app: Application, offer_net: float | None, *, now: datetime | None = None) -> Market:
    now = now or datetime.now(UTC)
    job = session.get(Job, app.job_id)
    me = JobPosting.model_validate((job.data if job else None) or {})
    mine = _words(me.title)
    place = me.comune or me.location
    values: list[float] = []
    for other in session.exec(select(Job).where(Job.profile_id == app.profile_id, is_listing(),
                                                Job.id != app.job_id)):
        stamp = other.created_at if other.created_at.tzinfo else other.created_at.replace(tzinfo=UTC)
        if stamp < now - timedelta(days=DAYS):
            continue
        p = JobPosting.model_validate(other.data or {})
        theirs = _words(p.title)
        if not mine or not theirs or len(mine & theirs) / len(mine | theirs) < 0.5:
            continue
        km = distance_km(place, p.comune or p.location)
        if km is None or km > RADIUS_KM:  # un luogo che non si riconosce non si conta
            continue
        if (v := _monthly(p)) is not None:
            values.append(v)
    out = Market(count=len(values), offer_net=offer_net)
    if len(values) < MIN_ADS:
        return out
    med = statistics.median(values)
    out.enough, out.low, out.high, out.median = True, round(min(values)), round(max(values)), round(med)
    if offer_net:
        out.position = "sotto" if offer_net < med * 0.95 else "sopra" if offer_net > med * 1.05 else "in linea"
    return out


def for_offer(session: Session, app: Application) -> Market:
    """Il netto dell'offerta è quello della tabella di confronto (RAL e mensilità dell'offerta)."""
    from searchjob.offers import service

    offer = service.preview(session, app)
    job = session.get(Job, app.job_id)
    p = JobPosting.model_validate((job.data if job else None) or {})
    net = net_monthly(offer.ral, comune=p.comune or p.location, months=offer.mensilita or 13) if offer.ral else None
    out = market(session, app, round(net.value, 2) if net else None)
    out.reference = reference(isco_of_title(p.title), comune=p.comune or p.location)
    return out
