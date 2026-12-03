"""Strumenti MCP che inviano fuori: candidatura e sollecito.

Regole (spec connettori C §2.3): senza `confirm: true` si restituisce solo il riepilogo, da mostrare all'utente;
mai documenti d'identità né rischi accettati per conto dell'utente; verifica di fedeltà prima di ogni invio."""

from sqlmodel import Session, select

from searchjob.api.mcp_server.context import McpError, owner_of, record
from searchjob.api.mcp_server.read_tools import Out, owned_application, owned_job
from searchjob.api.routes.applications import (
    ConfirmIn,
    FollowupIn,
    apply,
    send_followup_route,
)
from searchjob.api.routes.applications import confirm as approve
from searchjob.applications.models import Application
from searchjob.core.vault import vault
from searchjob.cv import check_fidelity
from searchjob.jobs.models import JobMatch
from searchjob.profiles import Sheet

ASK = ("Niente è stato inviato. Mostra questo riepilogo all'utente e, solo dopo il suo sì esplicito, "
       "richiama lo strumento con confirm: true")
NO_ID = "Nessun documento d'identità viene allegato da qui: se l'annuncio lo chiede, si conferma in SearchJob"


def _vault_open() -> None:
    if not vault.is_unlocked:
        raise McpError("La cassaforte di SearchJob è chiusa: aprila in SearchJob, poi riprova")


def invia_candidatura(s: Session, annuncio: str, confirm: bool = False) -> Out:
    job, profile = owned_job(s, annuncio)
    user = owner_of(s, profile)
    data, match = job.data or {}, s.get(JobMatch, job.id)
    app = s.exec(select(Application).where(Application.profile_id == profile.id,
                                           Application.job_id == job.id)).first()
    status = app.status if app else None
    if not confirm:
        return profile.id, {
            "inviato": False, "annuncio": data.get("title"), "azienda": data.get("company"),
            "canale": data.get("apply_channel") or "sconosciuto", "destinatario": data.get("apply_email"),
            "allegati": "CV su misura in PDF + lettera, preparati ora e verificati contro la scheda (fedeltà)",
            "documenti_identità": NO_ID, "rischi": match.scam_flags if match else [],
            "stato_attuale": status or "mai inviata",
            "nota": ("Il modulo è già compilato e aspetta l'approvazione: rivedilo in SearchJob → Candidature"
                     if status == "pronta" else None),
            "istruzioni": ASK}
    _vault_open()
    if status == "pronta" and app is not None:
        out = approve(app.id, ConfirmIn(), s, user)  # ConfirmIn() = nessun rischio, nessun documento
    else:
        out = apply(profile.id, job.id, s, user)  # mai `accept_risk`, documenti o reinvio da qui
    record(s, profile.id, "mcp_invia_candidatura", application_id=out.id, to=out.recipient,
           detail=f"Invio confermato da Claude Desktop: {out.status}")
    return profile.id, {"inviato": out.status == "inviata", "candidatura": str(out.id), "stato": out.status,
                        "motivo": out.reason}


def invia_sollecito(s: Session, candidatura: str, confirm: bool = False) -> Out:
    app, profile = owned_application(s, candidatura)
    user = owner_of(s, profile)
    draft = (app.followup_draft or "").strip()
    if not draft:
        raise McpError("Nessuna bozza di sollecito: preparala con «prepara_sollecito»")
    if app.followup_sent_at is not None:
        raise McpError("Sollecito già inviato")
    if check_fidelity(Sheet.model_validate(profile.sheet or {}), draft):  # anche se modificata a mano
        raise McpError("La bozza di sollecito non ha superato la verifica di fedeltà: correggila in SearchJob")
    if not confirm:
        return profile.id, {"inviato": False, "candidatura": str(app.id), "bozza": draft, "istruzioni": ASK}
    _vault_open()
    out = send_followup_route(app.id, FollowupIn(), s, user)  # invia la bozza salvata, verificata qui sopra
    record(s, profile.id, "mcp_invia_sollecito", application_id=app.id, to=out.recipient,
           detail="Sollecito inviato, confermato da Claude Desktop")
    return profile.id, {"inviato": True, "candidatura": str(app.id), "stato": out.status}
