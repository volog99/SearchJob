"""Strumenti MCP di sola lettura: annunci, candidature, aziende, contatti, appunti (con conferma) e importazioni.

Ogni funzione riceve la sessione e restituisce `(profilo, dati)`: il registro maschera i dati con quel profilo."""

import unicodedata
import uuid
from typing import Any, Literal

from sqlmodel import Session, col, select

from searchjob.api.mcp_server.context import (
    McpError,
    mask_with,
    owner_of,
    parse_id,
    profile_for,
    record,
)
from searchjob.api.routes.applications import list_applications, list_events
from searchjob.api.routes.companies import list_companies
from searchjob.api.routes.contacts import list_contacts
from searchjob.applications.models import Application
from searchjob.contacts.service import contact_known
from searchjob.core.tasks import Task
from searchjob.jobs.models import Job, JobMatch, is_listing
from searchjob.notes.api import read_note
from searchjob.privacy import sanitize_external
from searchjob.profiles.models import Profile

Out = tuple[uuid.UUID | None, Any]
MAX_ROWS = 30


def _fold(text: str | None) -> str:
    s = unicodedata.normalize("NFD", (text or "").lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def clean(text: Any, flags: list[str] | None = None) -> Any:
    """Testo esterno (annunci, aziende, contatti) senza parti nascoste né caratteri invisibili; i segnali (testo
    nascosto, istruzioni rivolte all'AI) si aggiungono a `flags` e arrivano al client come «avvisi»."""
    if isinstance(text, list):
        return [clean(t, flags) for t in text]
    if not isinstance(text, str):
        return text
    out, found = sanitize_external(text)
    if flags is not None:
        flags.extend(f for f in found if f not in flags)
    return out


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
                  .where(Job.profile_id == profile.id, is_listing())).all()
    wanted = _fold(testo)
    out = []
    for job, match in rows:
        data = job.data or {}
        if wanted and wanted not in _fold(f"{data.get('title')} {data.get('company')} {data.get('location')}"):
            continue
        if stato and (match.status if match else "nuovo") != stato:
            continue
        flags: list[str] = []
        out.append({"id": str(job.id), "titolo": clean(data.get("title"), flags),
                    "azienda": clean(data.get("company"), flags), "luogo": clean(data.get("location"), flags),
                    "punteggio": match.score if match else None, "stato": match.status if match else "nuovo",
                    "attivo": job.active, "avvisi": flags})
    return profile.id, sorted(out, key=lambda j: j["punteggio"] or 0, reverse=True)[:_rows(limite)]


def leggi_annuncio(s: Session, annuncio: str) -> Out:
    job, profile = owned_job(s, annuncio)
    data, match = job.data or {}, s.get(JobMatch, job.id)
    flags: list[str] = []
    return profile.id, {
        "id": str(job.id), "titolo": clean(data.get("title"), flags), "azienda": clean(data.get("company"), flags),
        "luogo": clean(data.get("location"), flags), "link": clean(job.url, flags),
        "requisiti": clean(data.get("requirements"), flags),
        "descrizione": clean(data.get("description") or job.raw_text or "", flags)[:4000],
        "canale": data.get("apply_channel"), "scade_il": clean(data.get("expires_at"), flags),
        "punteggio": match.score if match else None, "pro": clean(match.pros if match else [], flags),
        "lacune": clean(match.gaps if match else [], flags), "rischi": match.scam_flags if match else [],
        "stato": match.status if match else "nuovo", "avvisi": flags}


def _application(app: Any, flags: list[str]) -> dict[str, Any]:
    return {"id": str(app.id), "annuncio": str(app.job_id), "titolo": clean(app.title, flags),
            "azienda": clean(app.company, flags),
            "canale": app.channel, "stato": app.status, "motivo": clean(app.reason, flags),
            "inviata_il": app.sent_at.isoformat() if app.sent_at else None,
            "bozza_sollecito": bool(app.followup_draft), "sollecito_inviato_il":
                app.followup_sent_at.isoformat() if app.followup_sent_at else None,
            "spontanea": app.kind == "spontaneous", "avvisi": flags}  # niente nomi degli allegati (documenti)


def candidature(s: Session, stato: str | None = None, limite: int = 20, profilo: str | None = None) -> Out:
    profile = profile_for(s, profilo)
    apps = list_applications(profile.id, s, owner_of(s, profile))
    return profile.id, [_application(a, []) for a in apps if not stato or a.status == stato][:_rows(limite)]


def leggi_candidatura(s: Session, candidatura: str) -> Out:
    app, profile = owned_application(s, candidatura)
    user = owner_of(s, profile)
    row = next(a for a in list_applications(profile.id, s, user) if a.id == app.id)
    flags: list[str] = []
    events = [{"quando": e.created_at.isoformat(), "evento": e.kind, "dettaglio": clean(e.detail, flags)}
              for e in list_events(app.id, s, user)]
    return profile.id, {**_application(row, flags), "registro": events,
                        "bozza_sollecito": clean(app.followup_draft, flags)}


def aziende(s: Session, testo: str | None = None, limite: int = 20, profilo: str | None = None) -> Out:
    profile = profile_for(s, profilo)
    wanted = _fold(testo)
    rows = [c for c in list_companies(profile.id, s, owner_of(s, profile))
            if not wanted or wanted in _fold(f"{c.company.name} {c.company.municipality} {c.company.sector}")]
    out = []
    for c in rows[:_rows(limite)]:
        flags: list[str] = []
        out.append({"id": str(c.company.id), "nome": clean(c.company.name, flags),
                    "comune": clean(c.company.municipality, flags), "settore": clean(c.company.sector, flags),
                    "sito": clean(c.company.domain, flags), "esclusa": c.excluded, "punteggio": c.score,
                    "riassunto": clean(c.summary, flags), "avvisi": flags})
    return profile.id, out


ASK_CONTACTS = ("Recapiti e rete LinkedIn dei contatti sono dati di terzi: chiedi all'utente se vuole condividerli e, "
                "solo dopo il suo sì, richiama con confirm: true")


def _masker(row: Any, flags: list[str]) -> Any:
    """Nome, cognome e recapiti del contatto come valori noti: escono sempre come segnaposto, anche dentro ruolo e
    azienda e anche scritti in minuscolo (dati di terzi, spec funzioni §2.1)."""
    known = contact_known(row.name, row.email, row.phone)
    return lambda text: clean(mask_with(text, known) if isinstance(text, str) else text, flags)


def _matches(row: Any, wanted: str) -> bool:
    """Ricerca su nome, ruolo e azienda: senza `con_recapiti` un'email o un telefono non si cercano (né si provano)."""
    text = _fold(" ".join(v for v in (row.name, row.role, row.company_name) if v))
    return all(w in text for w in wanted.split())


def contatti(s: Session, testo: str | None = None, limite: int = 20, con_recapiti: bool = False,
             rete_linkedin: bool = False, confirm: bool = False, profilo: str | None = None) -> Out:
    """Di serie senza email né telefono (solo `ha_email`/`ha_telefono`) e senza la rete LinkedIn importata: dati di
    terzi che vanno all'AI solo con `con_recapiti` o `rete_linkedin` e il sì esplicito dell'utente (`confirm`), come
    per gli appunti. Nome e cognome escono sempre mascherati."""
    profile = profile_for(s, profilo)
    if (con_recapiti or rete_linkedin) and not confirm:
        return profile.id, {"letti": False, "messaggio": ASK_CONTACTS}
    rows = list_contacts(profile.id, s, owner_of(s, profile), q=(testo or None) if con_recapiti else None,
                         rete_linkedin=rete_linkedin)
    if testo and not con_recapiti:
        rows = [c for c in rows if _matches(c, _fold(testo))]
    out = []
    for c in rows[:_rows(limite)]:
        flags: list[str] = []
        text = _masker(c, flags)
        row = {"id": str(c.id), "nome": text(c.name or "Contatto"), "ruolo": text(c.role),
               "azienda": text(c.company_name),
               "ha_email": bool(c.email), "ha_telefono": bool(c.phone), "rete_linkedin": c.origin == "linkedin",
               "da_non_contattare": c.status == "do_not_contact",
               "ultimo_contatto": c.last_contact.isoformat() if c.last_contact else None, "avvisi": flags}
        if con_recapiti:
            row |= {"email": text(c.email), "telefono": text(c.phone)}
        out.append(row)
    if con_recapiti or rete_linkedin:  # condivisi con un'AI cloud: resta traccia
        record(s, profile.id, "mcp_leggi_recapiti" if con_recapiti else "mcp_leggi_rete_linkedin")
    return profile.id, out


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
    flags: list[str] = []  # l'errore può riportare testo della pagina importata
    return profile_id, {"stato": task.status, "errore": clean((task.error or "").split("\n")[0] or None, flags),
                        "annuncio": result.get("job_id"), "già_presente": bool(result.get("skipped")), "avvisi": flags}
