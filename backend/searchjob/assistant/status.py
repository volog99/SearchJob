"""Strumento «stato» dell'assistente: operazioni in coda, in corso o non riuscite e documenti in elaborazione.
Solo i profili del proprietario del profilo attivo; dei task degli altri si usa solo il numero (posizione)."""

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlmodel import Session, col, select

from searchjob.applications.models import Application
from searchjob.core.tasks import Task
from searchjob.documents import consent
from searchjob.documents.models import Document
from searchjob.jobs.models import Source
from searchjob.profiles.models import Profile

RECENT = timedelta(days=3)  # errori e documenti più vecchi non interessano più
LIMIT = 10
KIND_LABELS = {
    "document.extract": "Lettura di un documento", "document.analyze": "Analisi di un documento",
    "search.run": "Ricerca annunci", "discovery.run": "Ricerca di nuove fonti",
    "job.import": "Importazione di un annuncio", "application.form": "Compilazione del modulo di candidatura",
    "interview.prep": "Preparazione al colloquio", "profile.checks": "Controllo del profilo",
}
TASK_STATES = {"queued": "in coda", "running": "in corso", "error": "non riuscito"}
DOC_STATES = {"caricato": "in coda per la lettura", "testo_estratto": "testo letto, analisi in corso",
              "da_verificare": "da verificare", "errore": "non letto (errore)",
              "da_confermare": "aspetta la tua conferma per la lettura con l'AI"}
SOURCE_STATES = {"errore": "in errore", "da_configurare": "da configurare", "da_aggiornare": "da aggiornare"}


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)  # SQLite restituisce date senza fuso


def _since(value: datetime, now: datetime) -> str:
    minutes = max(0, int((now - _aware(value)).total_seconds() // 60))
    if minutes < 1:
        return "meno di un minuto"
    if minutes < 60:
        return "1 minuto" if minutes == 1 else f"{minutes} minuti"
    hours = minutes // 60
    return "1 ora" if hours == 1 else f"{hours} ore"


def _first_line(text: str | None) -> str | None:
    return (text or "").strip().splitlines()[0][:160] if (text or "").strip() else None


def _doc_name(doc: Document) -> str:
    hidden = {"identita": "documento d'identità", "salute": "documento sanitario"}  # il nome può dire troppo
    if doc.category in hidden:
        return hidden[doc.category]
    # non ancora archiviato: riconosciuto d'identità sul PC, nel dubbio (anche foto o scansione non ancora letta) o
    # in attesa di conferma; il nome del file («CI_Rossini.jpg») direbbe chi è
    kind = consent.sensitivity(doc)
    if kind and kind[0] == "identita":
        return hidden["identita"]
    if kind or doc.status == consent.PENDING:
        return "documento da riconoscere"
    return doc.original_name[:120]


def _owner_of(task: Task, profiles: dict[str, str], docs: dict[str, Document], apps: dict[str, str]) -> str | None:
    """Nome del profilo a cui appartiene il task, oppure None se non è dell'utente."""
    payload = task.payload if isinstance(task.payload, dict) else {}
    if (pid := str(payload.get("profile_id") or "")) in profiles:
        return profiles[pid]
    if (did := str(payload.get("document_id") or "")) in docs:
        return profiles.get(str(docs[did].profile_id))
    if (aid := str(payload.get("application_id") or "")) in apps:
        return profiles.get(apps[aid])
    return None


def user_status(session: Session, profile: Profile, _args: dict) -> dict[str, Any]:
    now = datetime.now(UTC)
    owned = session.exec(select(Profile).where(Profile.owner_id == profile.owner_id)).all()
    profiles = {str(p.id): p.name for p in owned}
    pids = [p.id for p in owned]
    docs = {str(d.id): d for d in session.exec(select(Document).where(col(Document.profile_id).in_(pids))).all()}
    apps = {str(a_id): str(p_id) for a_id, p_id in session.exec(
        select(Application.id, Application.profile_id).where(col(Application.profile_id).in_(pids))).all()}
    active = session.exec(select(Task).where(col(Task.status).in_(("queued", "running", "error")))
                          .order_by(col(Task.created_at))).all()
    queue = [t.id for t in active if t.status == "queued"]  # stessa lettura: niente task mancanti
    tasks: list[dict[str, Any]] = []
    for task in active:
        owner = _owner_of(task, profiles, docs, apps)
        if owner is None or (task.status == "error" and now - _aware(task.updated_at) > RECENT):
            continue
        item: dict[str, Any] = {"tipo": KIND_LABELS.get(task.kind, "Operazione"), "stato": TASK_STATES[task.status],
                                "da": _since(task.created_at if task.status == "queued" else task.updated_at, now)}
        if len(profiles) > 1:
            item["profilo"] = owner
        if task.status == "queued":
            item["posizione_in_coda"] = queue.index(task.id) + 1
            if _aware(task.run_after) > now:
                item["nota"] = "nuovo tentativo tra poco"
        if task.status == "error":
            item["errore"] = _first_line(task.error)
        if (did := str((task.payload or {}).get("document_id") or "")) in docs:
            item["documento"] = _doc_name(docs[did])
        tasks.append(item)
    documents = [{"nome": _doc_name(d), "stato": DOC_STATES[d.status], "da": _since(d.created_at, now)}
                 | ({"nota": _first_line(d.status_message)} if d.status_message else {})
                 for d in sorted(docs.values(), key=lambda d: _aware(d.created_at), reverse=True)
                 if d.status in DOC_STATES and now - _aware(d.created_at) <= RECENT]
    sources = session.exec(select(Source).where(Source.profile_id == profile.id,
                                                col(Source.status).in_(tuple(SOURCE_STATES)))).all()
    return {"task": tasks[-LIMIT:], "documenti": documents[:LIMIT],
            "fonti_da_sistemare": [{"fonte": s.name or s.kind, "stato": SOURCE_STATES[s.status],
                                    "messaggio": _first_line(s.last_error)} for s in sources][:LIMIT],
            "in_coda_in_totale": len(queue)}


