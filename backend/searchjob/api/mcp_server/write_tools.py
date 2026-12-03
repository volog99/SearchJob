"""Strumenti MCP che cambiano dati dentro SearchJob ma non inviano nulla: annunci e bozze.

Le bozze restano in chiaro solo in SearchJob; al client MCP arrivano mascherate come ogni altra uscita."""

from typing import Literal

from sqlmodel import Session

from searchjob.api.mcp_server.context import McpError, owner_of, profile_for, record
from searchjob.api.mcp_server.read_tools import Out, owned_application, owned_job
from searchjob.api.routes.jobs import JobIn, JobStatusIn, add_job, set_job_status
from searchjob.api.routes.letters import AdaptIn, adapt
from searchjob.applications.service import FollowupError, prepare_followup
from searchjob.cv import FidelityError
from searchjob.cv.service import tailored_cv

Reason = Literal["troppo lontano", "stipendio", "ruolo", "azienda", "altro"]


def aggiungi_annuncio(s: Session, link: str | None = None, testo: str | None = None,
                      profilo: str | None = None) -> Out:
    profile = profile_for(s, profilo)
    task = add_job(profile.id, JobIn(url=(link or "").strip() or None, text=testo), s, owner_of(s, profile))
    record(s, profile.id, "mcp_aggiungi_annuncio")
    return profile.id, {"operazione": str(task.id), "messaggio": "Annuncio in lettura: lo legge SearchJob (deve "
                        "essere acceso). Controlla l'esito con «stato_importazione»"}


def _status(s: Session, annuncio: str, body: JobStatusIn, what: str) -> Out:
    job, profile = owned_job(s, annuncio)
    match = set_job_status(job.id, body, s, owner_of(s, profile))
    record(s, profile.id, what)
    return profile.id, {"annuncio": str(job.id), "stato": match.status}


def salva_annuncio(s: Session, annuncio: str) -> Out:
    return _status(s, annuncio, JobStatusIn(status="salvato"), "mcp_salva_annuncio")


def scarta_annuncio(s: Session, annuncio: str, motivo: Reason, nota: str | None = None) -> Out:
    """Lo scarto insegna alla ricerca (stesso percorso dell'interfaccia)."""
    return _status(s, annuncio, JobStatusIn(status="scartato", reason=motivo, note=nota), "mcp_scarta_annuncio")


def prepara_lettera(s: Session, annuncio: str) -> Out:
    job, profile = owned_job(s, annuncio)
    letter = adapt(profile.id, AdaptIn(job_id=job.id), s, owner_of(s, profile))  # verificata contro la scheda
    record(s, profile.id, "mcp_prepara_lettera")
    return profile.id, {"bozza": letter.text, "dove": "SearchJob → Profilo → Lettera (in chiaro, modificabile)"}


def prepara_cv(s: Session, annuncio: str) -> Out:
    job, profile = owned_job(s, annuncio)
    data = job.data or {}
    try:
        made = tailored_cv(s, profile, data.get("description") or job.raw_text or "", job_id=job.id)
    except FidelityError:
        raise McpError("Il CV su misura non ha superato la verifica di fedeltà: non è stato salvato") from None
    record(s, profile.id, "mcp_prepara_cv")
    return profile.id, {"salvato": True, "lingua": made.cv.lang, "versione": made.cv.version,
                        "parole_chiave_aggiunte": made.tailored.report.get("parole_chiave", []),
                        "dove": "SearchJob → Documenti (PDF del CV su misura)"}


def prepara_sollecito(s: Session, candidatura: str) -> Out:
    app, profile = owned_application(s, candidatura)
    owner_of(s, profile)
    try:
        app = prepare_followup(s, profile, app)
    except FollowupError as exc:
        raise McpError(str(exc)) from None
    except ValueError:
        raise McpError("La bozza di sollecito non ha superato la verifica di fedeltà: riprova o scrivila tu") \
            from None
    record(s, profile.id, "mcp_prepara_sollecito", application_id=app.id, detail="Bozza di sollecito preparata")
    return profile.id, {"candidatura": str(app.id), "bozza": app.followup_draft,
                        "dove": "SearchJob → Candidature (in chiaro, modificabile). Per inviarla: «invia_sollecito»"}
