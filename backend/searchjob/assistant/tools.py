# ruff: noqa: ARG001  (firma comune degli strumenti: session, profile, args)
"""Strumenti di sola lettura dell'assistente: vedono solo i dati del profilo attivo."""

import re
import unicodedata
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from sqlmodel import Session, col, select

from searchjob.ai.roles import ROLES_DIR
from searchjob.applications.models import Application
from searchjob.jobs.models import Job, JobMatch
from searchjob.privacy.sanitize import sanitize_external
from searchjob.profiles.models import Profile
from searchjob.settings.service import get_settings

NOT_FOUND = {"errore": "non trovato"}


@dataclass
class Tool:
    name: str
    description: str
    label: str  # mostrato all'utente mentre lo strumento lavora
    run: Callable[[Session, Profile, dict], Any]
    args: dict[str, str] = field(default_factory=dict)


def _fold(text: str | None) -> str:
    s = unicodedata.normalize("NFD", (text or "").lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def _uuid(value: Any) -> uuid.UUID | None:
    try:
        return uuid.UUID(str(value))
    except ValueError:
        return None


def _profile(session: Session, profile: Profile, args: dict) -> dict:
    sheet = dict(profile.sheet or {})
    basics = {k: v for k, v in (sheet.get("basics") or {}).items() if k not in ("email", "phone", "url")}
    location = dict(basics.get("location") or {})
    location.pop("address", None)
    return {**sheet, "basics": {**basics, "location": location}}


def _preferences(session: Session, profile: Profile, args: dict) -> dict:
    return dict(profile.preferences or {})


def _jobs(session: Session, profile: Profile, args: dict) -> list[dict]:
    limit = max(1, min(int(args.get("limite") or 10), 10)) if str(args.get("limite") or "10").isdigit() else 10
    rows = session.exec(select(Job, JobMatch).join(JobMatch, col(JobMatch.job_id) == col(Job.id), isouter=True)
                        .where(Job.profile_id == profile.id)).all()
    wanted = _fold(args.get("testo"))
    out = []
    for job, match in rows:
        data = job.data or {}
        if wanted and wanted not in _fold(f"{data.get('title')} {data.get('company')} {data.get('location')}"):
            continue
        out.append({"id": str(job.id), "titolo": data.get("title"), "azienda": data.get("company"),
                    "luogo": data.get("location"), "punteggio": match.score if match else None, "stato": job.status})
    return sorted(out, key=lambda j: j["punteggio"] or 0, reverse=True)[:limit]


def _job(session: Session, profile: Profile, args: dict) -> dict:
    job_id = _uuid(args.get("id"))
    job = session.get(Job, job_id) if job_id else None
    if job is None or job.profile_id != profile.id:
        return NOT_FOUND
    data, match = job.data or {}, session.get(JobMatch, job.id)
    return {"id": str(job.id), "titolo": data.get("title"), "azienda": data.get("company"),
            "luogo": data.get("location"), "requisiti": data.get("requirements"),
            "descrizione": sanitize_external(data.get("description") or job.raw_text or "")[0][:3000],
            "canale": data.get("apply_channel"),
            "punteggio": match.score if match else None, "pro": match.pros if match else [],
            "lacune": match.gaps if match else [], "rischi": match.scam_flags if match else []}


def _applications(session: Session, profile: Profile, args: dict) -> list[dict]:
    q = select(Application).where(Application.profile_id == profile.id)
    if args.get("stato"):
        q = q.where(Application.status == str(args["stato"]))
    out = []
    for app in session.exec(q.order_by(col(Application.created_at).desc()).limit(30)).all():
        data = (session.get(Job, app.job_id).data if session.get(Job, app.job_id) else {}) or {}
        out.append({"id": str(app.id), "job_id": str(app.job_id), "titolo": data.get("title"),
                    "azienda": data.get("company"), "stato": app.status, "motivo": app.reason,
                    "inviata_il": app.sent_at.date().isoformat() if app.sent_at else None})
    return out


def _settings(session: Session, profile: Profile, args: dict) -> dict:
    return get_settings(session).model_dump(exclude={"id"})


def _guide(session: Session, profile: Profile, args: dict) -> dict:
    text = (ROLES_DIR / "assistente" / "skills" / "guida.md").read_text(encoding="utf-8")
    sections = [s.strip() for s in re.split(r"(?m)^## ", text) if s.strip()]
    wanted = _fold(args.get("argomento"))
    found = [s for s in sections if wanted and any(w in _fold(s) for w in wanted.split() if len(w) > 3)]
    return {"sezioni": found[:3]} if found else {"argomenti": [s.splitlines()[0] for s in sections]}


TOOLS: dict[str, Tool] = {t.name: t for t in [
    Tool("profilo", "La scheda personale dell'utente (esperienze, studi, competenze, patenti)", "Leggo il profilo…",
         _profile),
    Tool("preferenze", "Le preferenze di ricerca (ruoli, zone, contratto, stipendio)", "Leggo le preferenze…",
         _preferences),
    Tool("annunci", "Gli annunci trovati, dal punteggio più alto", "Consulto gli annunci…", _jobs,
         {"testo": "facoltativo, filtra per titolo, azienda o luogo", "limite": "facoltativo, massimo 10"}),
    Tool("annuncio", "Il dettaglio di un annuncio", "Leggo l'annuncio…", _job, {"id": "id dell'annuncio"}),
    Tool("candidature", "Le candidature con il loro stato", "Consulto le candidature…", _applications,
         {"stato": "facoltativo: inviata, serve_intervento, pronta, risposta, colloquio, rifiutata, offerta"}),
    Tool("impostazioni", "Le impostazioni di ricerca e candidatura (soglia, frequenze, limiti)",
         "Leggo le impostazioni…", _settings),
    Tool("guida", "Come si configura e si usa SearchJob", "Consulto la guida…", _guide,
         {"argomento": "di cosa ha bisogno l'utente"}),
]}


def tools_for(session: Session, profile: Profile) -> dict[str, Tool]:
    return dict(TOOLS)


def run_tool(tool: Tool, session: Session, profile: Profile, args: Any) -> Any:
    if not isinstance(args, dict):
        return {"errore": "argomenti non validi"}
    try:
        return tool.run(session, profile, args)
    except Exception as exc:  # noqa: BLE001 - un errore dello strumento torna al modello, non all'utente
        return {"errore": f"strumento non riuscito: {str(exc)[:200]}"}
