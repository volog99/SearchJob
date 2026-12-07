"""Tabella del confronto offerte (spec Confronto offerte §2, §5): nessun voto complessivo, decide l'utente."""

import uuid
from datetime import UTC, date, datetime
from typing import Any

from pydantic import BaseModel
from sqlmodel import Session

from searchjob.applications.models import Application
from searchjob.commute.service import CommuteOut, commute_for
from searchjob.core import clock
from searchjob.jobs.ccnl import minimum_status
from searchjob.jobs.models import Job, JobPosting
from searchjob.jobs.salary import net_monthly
from searchjob.offers.models import OfferDetails
from searchjob.offers.reference_pay import ReferenceOut, ReferencePay
from searchjob.offers.reference_pay import (
    for_offer as reference_for,  # stipendio di riferimento, per «Andamento»
)

__all__ = ["ReferenceOut", "ReferencePay", "reference_for"]

EDITABLE = ("ral", "mensilita", "contratto", "durata_mesi", "prova_giorni", "orario", "benefit", "scadenza_risposta",
            "bozza")
NOT_OFFER_DATA = ("bozza",)  # testo dell'utente, non un dato dell'offerta: niente «origine»
MAX_COLUMNS = 4


class OfferColumn(BaseModel):
    application_id: uuid.UUID
    company: str | None
    title: str | None
    details: dict[str, Any]
    net_month: float | None = None
    net_year: float | None = None
    ccnl: str = "CCNL non indicato"
    ccnl_status: str | None = None  # sopra | al minimo | sotto | None (non confrontabile)
    welfare: float = 0.0  # € al mese di benefit con valore
    commute: CommuteOut | None = None
    real_net: float | None = None
    expired: bool = False


class Comparison(BaseModel):
    columns: list[OfferColumn]
    best: dict[str, uuid.UUID]  # riga → candidatura con il valore migliore


def _posting(session: Session, app: Application) -> JobPosting:
    job = session.get(Job, app.job_id)
    return JobPosting.model_validate((job.data if job else None) or {})


def _offer_app(session: Session, profile: Any, app_id: uuid.UUID) -> Application:
    app = session.get(Application, app_id)
    if app is None or app.profile_id != profile.id or app.status != "offerta":
        raise LookupError("Offerta non trovata")
    return app


def preview(session: Session, app: Application) -> OfferDetails:
    """Dati dall'annuncio per i campi ancora vuoti; quelli corretti a mano restano. Su una copia: non salva."""
    stored = session.get(OfferDetails, app.id)
    offer = OfferDetails(**stored.model_dump()) if stored else OfferDetails(application_id=app.id)
    p = _posting(session, app)
    origin = dict(offer.origine or {})
    ral = p.salary_max or p.salary_min
    found = {"ral": ral if ral and (p.salary_unit == "ral" or ral >= 10_000) else None, "contratto": p.contract,
             "orario": p.schedule}
    text = f"{p.title or ''} {p.description or ''}"
    found["mensilita"] = minimum_status(text, None)[2]
    for key, value in found.items():
        if value is not None and getattr(offer, key) is None and origin.get(key) != "manuale":
            setattr(offer, key, value)
            origin[key] = "annuncio"
    offer.origine = origin
    return offer


def prefill(session: Session, app: Application) -> OfferDetails:
    """Come `preview`, salvando: solo per chi modifica (mai da una GET)."""
    offer = session.merge(preview(session, app))
    session.commit()
    session.refresh(offer)
    return offer


def update_offer(session: Session, app: Application, changes: dict[str, Any]) -> OfferDetails:
    offer = prefill(session, app)
    origin = dict(offer.origine or {})
    for key, value in changes.items():
        if key not in EDITABLE:
            continue
        if key == "bozza":
            value = value.strip() if isinstance(value, str) and value.strip() else None
        if key == "scadenza_risposta" and isinstance(value, str):
            value = date.fromisoformat(value) if value else None
        if getattr(offer, key) == value:
            continue  # stesso valore: l'origine resta quella di prima
        setattr(offer, key, value)
        if key in NOT_OFFER_DATA:
            offer.bozza_at = datetime.now(UTC)
        else:
            origin[key] = "manuale"
    offer.origine = origin
    session.add(offer)
    session.commit()
    session.refresh(offer)
    return offer


def _column(session: Session, profile: Any, app: Application, today: date, compute: bool) -> OfferColumn:
    offer, p = preview(session, app), _posting(session, app)
    text = f"{p.title or ''} {p.description or ''} {offer.orario or ''}"
    ccnl, status, ccnl_months = minimum_status(text, offer.ral)
    months = offer.mensilita or ccnl_months or 13
    net = net_monthly(offer.ral, comune=p.comune or p.location, months=months) if offer.ral else None
    net_month = round(net.value, 2) if net else None
    commute = commute_for(session, profile, p, read_only=not compute)
    cost = commute.monthly_cost
    return OfferColumn(
        application_id=app.id, company=p.company, title=p.title, details=offer.model_dump(mode="json"),
        net_month=net_month, net_year=round(net_month * months, 2) if net_month is not None else None,
        ccnl=ccnl, ccnl_status=status, commute=commute,
        welfare=sum(_euro(b.get("valore_mese")) for b in offer.benefit or [] if isinstance(b, dict)),
        real_net=round(net_month - cost, 2) if net_month is not None and cost is not None else None,
        expired=bool(offer.scadenza_risposta and offer.scadenza_risposta < today))


def _euro(value: Any) -> float:
    """Valore mensile di un benefit; uno non numerico (dati vecchi) vale 0 invece di rompere il confronto."""
    try:
        return max(0.0, float(value or 0))
    except (TypeError, ValueError):
        return 0.0


def _best(columns: list[OfferColumn]) -> dict[str, uuid.UUID]:
    rows = {"net_month": (lambda c: c.net_month, max), "real_net": (lambda c: c.real_net, max),
            "welfare": (lambda c: c.welfare, max),
            "minutes": (lambda c: 0 if c.commute and c.commute.remote else c.commute.minutes if c.commute else None,
                        min),
            "prova_giorni": (lambda c: c.details.get("prova_giorni"), min)}
    best = {}
    for row, (get, pick) in rows.items():
        values = [(get(c), c.application_id) for c in columns if get(c) is not None]
        if len(values) > 1 and len({v for v, _ in values}) > 1:  # evidenza solo se c'è davvero un migliore
            best[row] = pick(values, key=lambda x: x[0])[1]
    return best


def compare(session: Session, profile: Any, app_ids: list[uuid.UUID], *, today: date | None = None,
            compute: bool = False) -> Comparison:
    """Da 1 a 4 candidature in stato «offerta» del profilo; altrimenti LookupError (→ 404). Non salva nulla:
    solo con `compute` (POST) calcola e salva i percorsi che mancano."""
    today = today or clock.today_rome()
    apps = [_offer_app(session, profile, i) for i in dict.fromkeys(app_ids)][:MAX_COLUMNS]
    if not apps:
        raise LookupError("Nessuna offerta da confrontare")
    columns = [_column(session, profile, a, today, compute) for a in apps]
    return Comparison(columns=columns, best=_best(columns))
