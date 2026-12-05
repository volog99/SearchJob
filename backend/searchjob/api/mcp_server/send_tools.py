"""Strumenti MCP che inviano fuori: candidatura e sollecito.

Regole (spec connettori C §2.3): prima il riepilogo da mostrare all'utente, con un codice di conferma monouso;
l'invio parte solo con `confirm: true` più quel codice, e invia proprio la lettera e il CV mostrati. Mai documenti
d'identità né rischi accettati per conto dell'utente; verifica di fedeltà prima di ogni invio."""

from datetime import datetime, timedelta
from typing import Any

from sqlmodel import Session, select

from searchjob.api.mcp_server import codes
from searchjob.api.mcp_server.context import McpError, owner_of, record
from searchjob.api.mcp_server.read_tools import Out, clean, owned_application, owned_job
from searchjob.api.routes.applications import (
    ConfirmIn,
    FollowupIn,
    apply,
    send_followup_route,
)
from searchjob.api.routes.applications import confirm as approve
from searchjob.applications.models import Application
from searchjob.applications.service import Prepared, prepare_material, send_prepared
from searchjob.core.vault import vault
from searchjob.cv import FidelityError, check_fidelity
from searchjob.jobs.models import Job, JobMatch
from searchjob.profiles import Sheet
from searchjob.settings.service import get_settings

TTL = timedelta(minutes=10)  # il codice vale poco: il riepilogo deve essere appena stato mostrato
FORM_PREVIEW = ("Modulo preparato ma non inviato: rivedi l'anteprima in SearchJob → Candidature e premi «Invia davvero» "
                "(decisione del 05/12/2026: il modulo in «manuale» parte solo da lì)")
NO_ID = "Nessun documento d'identità viene allegato da qui: se l'annuncio lo chiede, si conferma in SearchJob"
RETRY = ("Manca il codice_conferma di questo riepilogo, oppure è scaduto, già usato o di un altro invio: niente è "
         "stato inviato. Ecco un riepilogo nuovo con il suo codice")
FAITHLESS = ("La lettera o il CV preparati non hanno superato la verifica di fedeltà (aggiungevano fatti che la "
             "scheda non contiene): niente da inviare. Controlla la scheda in SearchJob e chiedi un nuovo riepilogo")


def _ask(code: str) -> str:
    minutes = int(TTL.total_seconds() // 60)
    return (f"Niente è stato inviato. Mostra questo riepilogo all'utente e, solo dopo il suo sì esplicito, "
            f"richiama lo strumento con confirm: true e codice_conferma: \"{code}\" (vale {minutes} minuti, "
            f"una volta sola)")


def _day(when: datetime) -> str:
    return when.strftime("%d/%m/%Y")


def _domain(email: str | None) -> str | None:
    """Il dominio del destinatario (dell'azienda, non dell'utente): aiuta a riconoscerlo senza l'indirizzo."""
    return email.rsplit("@", 1)[1].lower() if email and "@" in email else None


def _vault_open() -> None:
    if not vault.is_unlocked:
        raise McpError("La cassaforte di SearchJob è chiusa: aprila in SearchJob, poi riprova")


def _cv(sheet: Sheet) -> dict[str, Any]:
    """Estratto del CV allegato: titolo, sommario ed esperienze (il PDF completo è nei Documenti)."""
    return {"titolo": sheet.basics.label, "sommario": sheet.basics.summary,
            "esperienze": [" – ".join(x for x in (w.position, w.name) if x) for w in sheet.work[:4]],
            "competenze": [k.name for k in sheet.skills[:8] if k.name],
            "file": "CV su misura in PDF, salvato nei Documenti di SearchJob"}


def _content(s: Session, profile: Any, job: Job, app: Application | None, match: JobMatch | None) -> str:
    """Impronta di ciò che decide l'invio e il materiale: annuncio, rischi, scheda del profilo e impostazioni che
    entrano in CV e lettera. Se cambia dopo il riepilogo, il codice non vale più e il materiale si rifà."""
    data, cfg = job.data or {}, get_settings(s)
    return codes.digest(data.get("apply_channel"), data.get("apply_email"), data.get("apply_url"), job.raw_text,
                        data.get("description"), match.scam_flags if match else [],
                        app is not None and app.status == "pronta",
                        profile.name, profile.sheet, profile.contacts, profile.cv_settings,
                        cfg.privacy_clause, cfg.keyword_cap, cfg.style_max_rewritten, cfg.style_max_length_delta)


def _summary(s: Session, profile: Any, job: Job, app: Application | None, match: JobMatch | None, target: str,
             content: str) -> dict[str, Any]:
    data, flags = job.data or {}, (match.scam_flags if match else []) or []
    channel, email = data.get("apply_channel") or "sconosciuto", data.get("apply_email")
    status = app.status if app else None
    prepared: Prepared | None = None
    problem = None
    if channel == "email" and email and not flags and status != "pronta":  # con rischi l'invio si ferma: niente token
        prepared = codes.reusable(target, content)
        if prepared is None:
            try:
                prepared = prepare_material(s, profile, job)
            except FidelityError:
                problem = FAITHLESS
    code = None if problem else codes.issue(target, content, prepared, TTL)
    warnings: list[str] = []  # titolo, azienda e lettera nascono da testo esterno (l'annuncio)
    return {
        "inviato": False, "annuncio": clean(data.get("title"), warnings),
        "azienda": clean(data.get("company"), warnings), "canale": channel,
        "destinatario": clean(email, warnings), "dominio_destinatario": _domain(email),
        "lettera": clean("\n\n".join(prepared.letter), warnings) if prepared else None,
        "cv": _cv(prepared.sheet) if prepared else None,
        "allegati": ("il CV qui sopra in PDF + la lettera nel testo dell'email, verificati contro la scheda"
                     if prepared else None),
        "documenti_identità": NO_ID, "rischi": flags, "stato_attuale": status or "mai inviata",
        "nota": ("Il modulo è già compilato e aspetta l'approvazione: rivedilo in SearchJob → Candidature"
                 if status == "pronta" else None),
        "problema": problem, "codice_conferma": code,
        "istruzioni": _ask(code) if code else "Niente da inviare: risolvi il problema indicato", "avvisi": warnings}


def _send(s: Session, profile: Any, job: Job, app: Application | None, prepared: Prepared | None) -> dict[str, Any]:
    _vault_open()
    user = owner_of(s, profile)
    if app is not None and app.status == "pronta":
        out = approve(app.id, ConfirmIn(), s, user)  # ConfirmIn() = nessun rischio, nessun documento
        app_id, status, reason, to = out.id, out.status, out.reason, out.recipient
    elif prepared is not None:  # proprio la lettera e il CV mostrati nel riepilogo
        sent = send_prepared(s, profile, job.id, prepared, user_email=user.email)
        app_id, status, reason, to = sent.id, sent.status, sent.reason, (job.data or {}).get("apply_email")
    else:  # modulo, o rischi segnalati (la candidatura si ferma): mai `accept_risk`, documenti o reinvio da qui
        out = apply(profile.id, job.id, s, user)  # modulo in «manuale»: solo l'anteprima, mai l'invio (C0c)
        app_id, status, reason, to = out.id, out.status, out.reason, out.recipient
        if status == "anteprima":
            reason = FORM_PREVIEW
    record(s, profile.id, "mcp_invia_candidatura", application_id=app_id, to=to,
           detail=f"Invio confermato da Claude Desktop: {status}")
    return {"inviato": status == "inviata", "candidatura": str(app_id), "stato": status, "motivo": clean(reason)}


def invia_candidatura(s: Session, annuncio: str, confirm: bool = False, codice_conferma: str | None = None) -> Out:
    job, profile = owned_job(s, annuncio)
    match = s.get(JobMatch, job.id)
    app = s.exec(select(Application).where(Application.profile_id == profile.id,
                                           Application.job_id == job.id)).first()
    if app is not None and app.sent_at is not None:
        return profile.id, {"inviato": False, "candidatura": str(app.id), "stato": app.status,
                            "motivo": f"Candidatura già inviata il {_day(app.sent_at)}: nessun nuovo invio"}
    target, content = f"candidatura:{job.id}", _content(s, profile, job, app, match)
    if confirm:
        ok, prepared = codes.take(target, codice_conferma, content)  # consumato prima dell'invio: niente doppi
        if ok:
            try:
                out = _send(s, profile, job, app, prepared)
            except Exception:
                if prepared is not None:  # il prossimo riepilogo riusa lettera e CV già fatti (niente PDF orfani)
                    codes.keep(target, content, prepared, TTL)
                raise
            if prepared is not None and out["stato"] != "inviata":
                codes.keep(target, content, prepared, TTL)
            return profile.id, out
    summary = _summary(s, profile, job, app, match, target, content)
    return profile.id, ({**summary, "nota_conferma": RETRY} if confirm else summary)


def invia_sollecito(s: Session, candidatura: str, confirm: bool = False, codice_conferma: str | None = None) -> Out:
    app, profile = owned_application(s, candidatura)
    if app.followup_sent_at is not None:
        return profile.id, {"inviato": False, "candidatura": str(app.id),
                            "motivo": f"Sollecito già inviato il {_day(app.followup_sent_at)}: nessun nuovo invio"}
    draft = (app.followup_draft or "").strip()
    if not draft:
        raise McpError("Nessuna bozza di sollecito: preparala con «prepara_sollecito»")
    if check_fidelity(Sheet.model_validate(profile.sheet or {}), draft):  # anche se modificata a mano
        raise McpError("La bozza di sollecito non ha superato la verifica di fedeltà: correggila in SearchJob")
    target, content = f"sollecito:{app.id}", codes.digest(draft, app.status, app.sent_at)
    if confirm and codes.take(target, codice_conferma, content)[0]:
        _vault_open()
        out = send_followup_route(app.id, FollowupIn(), s, owner_of(s, profile))  # la bozza verificata qui sopra
        record(s, profile.id, "mcp_invia_sollecito", application_id=app.id, to=out.recipient,
               detail="Sollecito inviato, confermato da Claude Desktop")
        return profile.id, {"inviato": True, "candidatura": str(app.id), "stato": out.status}
    job = s.get(Job, app.job_id)
    data = (job.data if job else None) or {}
    code = codes.issue(target, content, None, TTL)
    warnings: list[str] = []
    return profile.id, {"inviato": False, "candidatura": str(app.id), "azienda": clean(data.get("company"), warnings),
                        "dominio_destinatario": _domain(data.get("apply_email")), "bozza": clean(draft, warnings),
                        "codice_conferma": code, "istruzioni": _ask(code), "avvisi": warnings,
                        **({"nota_conferma": RETRY} if confirm else {})}
