"""Confronto di 2-3 annunci (spec otto funzioni §2.4): la tabella nasce dai dati salvati, il Consigliere sceglie e ogni
motivo deve puntare a un campo pieno della tabella (verifica di fedeltà); i motivi che non lo fanno si scartano."""

import uuid
from typing import Any

from pydantic import BaseModel
from sqlmodel import Session

from searchjob.ai.runner import run_role
from searchjob.jobs.models import Job, JobMatch, JobPosting
from searchjob.jobs.saved_filters import annual_salary


class CompareReason(BaseModel):
    job_id: uuid.UUID
    campo: str
    testo: str


class CompareOut(BaseModel):
    scelta: uuid.UUID
    motivi: list[CompareReason]


class CompareError(ValueError):
    pass


def _row(job: Job, match: JobMatch | None, minutes: int | None) -> dict[str, Any]:
    data = job.data or {}
    pay = annual_salary(data)
    row = {
        "ruolo": data.get("title"), "azienda": data.get("company"), "luogo": data.get("comune") or data.get("location"),
        "tragitto_minuti": minutes, "stipendio": f"circa {round(pay):,} € l'anno".replace(",", ".") if pay else None,
        "contratto": data.get("contract"), "scadenza": (data.get("expires_at") or "")[:10] or None,
        "punteggio": match.score if match else None, "affinita": match.ai_fit if match else None,
        "punti_forti": (match.pros if match else None) or None, "lacune": (match.gaps if match else None) or None,
        "stato": match.status if match else None,
    }
    return {k: v for k, v in row.items() if v not in (None, "", [])}


def compare_jobs(session: Session, profile: Any, job_ids: list[uuid.UUID]) -> CompareOut:
    if not 2 <= len(set(job_ids)) <= 3:
        raise CompareError("Scegli da 2 a 3 annunci da confrontare")
    jobs = [session.get(Job, i) for i in dict.fromkeys(job_ids)]
    if any(j is None or j.profile_id != profile.id for j in jobs):
        raise CompareError("Annuncio non trovato")
    from searchjob.commute.service import (
        minutes_for,  # import ritardato: il tragitto importa molto
    )

    real = [j for j in jobs if j is not None]
    minutes = minutes_for(session, profile, {j.id: JobPosting.model_validate(j.data or {}) for j in real})
    table = {str(n + 1): _row(j, session.get(JobMatch, j.id), minutes.get(j.id)) for n, j in enumerate(real)}
    ids = {str(n + 1): j.id for n, j in enumerate(real)}
    result = run_role("consigliere", {"annunci": [{"id": k, **v} for k, v in table.items()]},
                      profile_id=profile.id, session=session)
    choice = str(result.get("scelta", ""))
    if choice not in ids:
        raise CompareError("Il Consigliere ha scelto un annuncio che non è nel confronto: riprova")
    reasons = [CompareReason(job_id=ids[str(m.get("annuncio"))], campo=str(m["campo"]), testo=str(m["testo"]))
               for m in result.get("motivi") or []
               if str(m.get("annuncio")) in ids and m.get("campo") in table[str(m.get("annuncio"))]
               and str(m.get("testo") or "").strip()]  # fedeltà: solo motivi legati a un campo pieno
    return CompareOut(scelta=ids[choice], motivi=reasons)
