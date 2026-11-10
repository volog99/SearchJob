"""Bozza di risposta per trattare (spec Confronto offerte §2, §4): Copywriter con la skill «trattativa».

Mai la retribuzione attuale; le offerte concorrenti vanno al modello solo come cifre, senza nomi, e solo se
l'utente ha spuntato «posso citarla». Il testo passa la verifica di fedeltà."""

import uuid
from typing import Any

from sqlmodel import Session, select

from searchjob.agent_errors import service as agent_errors
from searchjob.ai.runner import run_role
from searchjob.applications.models import Application
from searchjob.cv.fidelity import FidelityError, check_fidelity
from searchjob.jobs.ccnl import minimum_status
from searchjob.jobs.legal import current_salary_request
from searchjob.offers.service import _offer_app, _posting, prefill
from searchjob.profiles.preferences import Preferences
from searchjob.profiles.sheet import Sheet


def _strengths(sheet: Sheet) -> list[str]:
    jobs = [f"{w.position or ''} {w.name or ''}".strip() for w in sheet.work[:3]]
    return [j for j in jobs if j] + [s.name for s in sheet.skills[:5] if s.name]


def build_payload(session: Session, profile: Any, app: Application, *, cite_others: bool) -> dict[str, Any]:
    offer, p = prefill(session, app), _posting(session, app)
    if not offer.ral:
        raise ValueError("Inserisci la RAL proposta prima di preparare la risposta")
    prefs = Preferences.model_validate(profile.preferences or {})
    sheet = Sheet.model_validate(profile.sheet or {})
    ccnl, status, _ = minimum_status(f"{p.title or ''} {p.description or ''} {offer.orario or ''}", offer.ral)
    payload: dict[str, Any] = {
        "compito": "trattativa",
        "offerta": {"azienda": p.company, "ruolo": p.title, "ral_proposta": offer.ral, "contratto": offer.contratto},
        "ral_desiderata": wanted if (wanted := prefs.salary_min if prefs.salary_unit == "ral" else None)
        and wanted > offer.ral else None,  # una RAL minima sotto l'offerta non si propone mai
        "minimi_ccnl": {"contratto": ccnl, "confronto": status},
        "punti_di_forza": _strengths(sheet),
        "profilo": {"basics": sheet.basics.model_dump(exclude_none=True)},
    }
    if legal := current_salary_request(p.description or "", profile):
        payload["risposta_retribuzione_attuale"] = legal["risposta"]
    if cite_others:
        others = session.exec(select(Application).where(Application.profile_id == profile.id,
                                                        Application.status == "offerta", Application.id != app.id)).all()
        payload["altre_offerte"] = [{"ral": o.ral, "contratto": o.contratto} for o in
                                    (prefill(session, a) for a in others) if o.ral]
    return payload


def draft(session: Session, profile: Any, app_id: uuid.UUID, *, cite_others: bool = False) -> str:
    app = _offer_app(session, profile, app_id)
    payload = build_payload(session, profile, app, cite_others=cite_others)
    result = run_role("copywriter", payload, profile_id=profile.id, session=session, skills=["trattativa"])
    body = "\n\n".join(x.strip() for x in result.get("paragraphs", []) if x.strip())
    sheet = Sheet.model_validate(profile.sheet or {})
    if not body or (violations := check_fidelity(sheet, body)):
        if body:
            agent_errors.record(session, "copywriter", "bozza_non_fedele", "Trattativa: " + agent_errors.describe(violations),
                                profile_id=profile.id)
        raise FidelityError(violations if body else [])
    return f"Buongiorno,\n\n{body}"  # il saluto lo aggiunge SearchJob (skill «trattativa»)
