"""Strumenti MCP di sola lettura: annunci, candidature, aziende, contatti, appunti (con conferma) e importazioni.

Ogni funzione riceve la sessione e restituisce `(profilo, dati)`: il registro maschera i dati con quel profilo."""

import unicodedata
import uuid
from typing import Any, Literal

from sqlmodel import Session, col, select

from searchjob.api.mcp_server.context import (
    McpError,
    owner_of,
    parse_id,
    profile_for,
    record,
)
from searchjob.api.routes.applications import list_applications, list_events
from searchjob.api.routes.companies import list_companies
from searchjob.api.routes.contacts import list_contacts
from searchjob.applications.models import Application
from searchjob.core.tasks import Task
from searchjob.jobs.models import Job, JobMatch
from searchjob.notes.api import read_note
from searchjob.privacy import sanitize_external
from searchjob.profiles.models import Profile

Out = tuple[uuid.UUID | None, Any]
MAX_ROWS = 30


def _fold(text: str | None) -> str:
    s = unicodedata.normalize("NFD", (text or "").lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def _rows(limite: int) -> int:
    return max(1, min(limite, MAX_ROWS))


def owned_job(session: Session, annuncio: str) -> tuple[Job, Profile]:
    job = session.get(Job, parse_id(annuncio, "dell'annuncio"))
    profile = session.get(Profile, job.profile_id) if job else None
    if job is None or profile is None:
        raise McpError("Annuncio non trovato")
    return job, profile


def owned_application(session: Session, candidatura: str) -> tuple[Application, Profile]:
    app = session.get(Application, parse_id(candidatura, "della candidatura"))
    profile = session.get(Profile, app.profile_id) if app else None
    if app is None or profile is None:
        raise McpError("Candidatura non trovata")
    return app, profile


def profili(s: Session) -> Out:
    """Profili presenti in SearchJob (servono solo se ce n'è più d'uno)."""
    rows = s.exec(select(Profile).order_by(col(Profile.created_at))).all()
    return None, [{"id": str(p.id), "nome": p.name} for p in rows]


def cerca_annunci(s: Session, testo: str | None = None,
                  stato: Literal["nuovo", "salvato", "scartato"] | None = None, limite: int = 10,
                  profilo: str | None = None) -> Out:
    profile = profile_for(s, profilo)
    rows = s.exec(select(Job, JobMatch).join(JobMatch, col(JobMatch.job_id) == col(Job.id), isouter=True)
                  .where(Job.profile_id == profile.id, Job.source != "spontanea")).all()
    wanted = _fold(testo)
    out = []
    for job, match in rows:
        data = job.data or {}
        if wanted and wanted not in _fold(f"{data.get('title')} {data.get('company')} {data.get('location')}"):
            continue
        if stato and (match.status if match else "nuovo") != stato:
            continue
        out.append({"id": str(job.id), "titolo": data.get("title"), "azienda": data.get("company"),
                    "luogo": data.get("location"), "punteggio": match.score if match else None,
                    "stato": match.status if match else "nuovo", "attivo": job.active})
    return profile.id, sorted(out, key=lambda j: j["punteggio"] or 0, reverse=True)[:_rows(limite)]


def leggi_annuncio(s: Session, annuncio: str) -> Out:
    job, profile = owned_job(s, annuncio)
    data, match = job.data or {}, s.get(JobMatch, job.id)
    return profile.id, {
        "id": str(job.id), "titolo": data.get("title"), "azienda": data.get("company"),
        "luogo": data.get("location"), "link": job.url, "requisiti": data.get("requirements"),
        "descrizione": sanitize_external(data.get("description") or job.raw_text or "")[0][:4000],
        "canale": data.get("apply_channel"), "scade_il": data.get("expires_at"),
        "punteggio": match.score if match else None, "pro": match.pros if match else [],
        "lacune": match.gaps if match else [], "rischi": match.scam_flags if match else [],
        "stato": match.status if match else "nuovo"}


def _application(app: Any) -> dict[str, Any]:
    return {"id": str(app.id), "annuncio": str(app.job_id), "titolo": app.title, "azienda": app.company,
            "canale": app.channel, "stato": app.status, "motivo": app.reason,
            "inviata_il": app.sent_at.isoformat() if app.sent_at else None,
            "bozza_sollecito": bool(app.followup_draft), "sollecito_inviato_il":
                app.followup_sent_at.isoformat() if app.followup_sent_at else None,
            "spontanea": app.kind == "spontaneous"}  # niente nomi degli allegati: potrebbero essere documenti


def candidature(s: Session, stato: str | None = None, limite: int = 20, profilo: str | None = None) -> Out:
    profile = profile_for(s, profilo)
    apps = list_applications(profile.id, s, owner_of(s, profile))
    return profile.id, [_application(a) for a in apps if not stato or a.status == stato][:_rows(limite)]


def leggi_candidatura(s: Session, candidatura: str) -> Out:
    app, profile = owned_application(s, candidatura)
    user = owner_of(s, profile)
    row = next(a for a in list_applications(profile.id, s, user) if a.id == app.id)
    events = [{"quando": e.created_at.isoformat(), "evento": e.kind, "dettaglio": e.detail}
              for e in list_events(app.id, s, user)]
    return profile.id, {**_application(row), "registro": events, "bozza_sollecito": app.followup_draft}


def aziende(s: Session, testo: str | None = None, limite: int = 20, profilo: str | None = None) -> Out:
    profile = profile_for(s, profilo)
    wanted = _fold(testo)
    out = [{"id": str(c.company.id), "nome": c.company.name, "comune": c.company.municipality,
            "settore": c.company.sector, "sito": c.company.domain, "esclusa": c.excluded, "punteggio": c.score,
            "riassunto": c.summary}
           for c in list_companies(profile.id, s, owner_of(s, profile))
           if not wanted or wanted in _fold(f"{c.company.name} {c.company.municipality} {c.company.sector}")]
    return profile.id, out[:_rows(limite)]


def contatti(s: Session, testo: str | None = None, limite: int = 20, profilo: str | None = None) -> Out:
    profile = profile_for(s, profilo)
    rows = list_contacts(profile.id, s, owner_of(s, profile), q=testo or None)
    return profile.id, [{"id": str(c.id), "nome": c.title, "ruolo": c.role, "azienda": c.company_name,
                         "email": c.email, "telefono": c.phone, "da_non_contattare": c.status == "do_not_contact",
                         "ultimo_contatto": c.last_contact.isoformat() if c.last_contact else None}
                        for c in rows][:_rows(limite)]


def appunti(s: Session, confirm: bool = False, profilo: str | None = None) -> Out:
    """Gli appunti non vanno mai all'AI senza un sì esplicito dell'utente (spec Appunti §6)."""
    profile = profile_for(s, profilo)
    if not confirm:
        return profile.id, {"letti": False, "messaggio": "Gli appunti sono privati: chiedi all'utente se vuole "
                            "condividerli e, solo dopo il suo sì, richiama con confirm: true"}
    note = read_note(profile.id, s, owner_of(s, profile))
    record(s, profile.id, "mcp_leggi_appunti")  # condivisi con un'AI cloud: resta traccia
    return profile.id, {"letti": True, "testo": note.content[:20000]}


def stato_importazione(s: Session, operazione: str) -> Out:
    """Esito di «aggiungi_annuncio»: la lettura dell'annuncio la fa SearchJob (deve essere acceso)."""
    task = s.get(Task, parse_id(operazione, "dell'operazione"))
    if task is None or task.kind != "job.import":
        raise McpError("Operazione non trovata")
    profile_id = uuid.UUID(str(task.payload.get("profile_id")))
    result = task.result or {}
    return profile_id, {"stato": task.status, "errore": (task.error or "").split("\n")[0] or None,
                        "annuncio": result.get("job_id"), "già_presente": bool(result.get("skipped"))}
