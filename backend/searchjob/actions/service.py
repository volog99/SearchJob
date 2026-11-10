"""Registro delle azioni e controlli d'esito. Un'azione non riuscita lascia una riga, un errore nella pagina Errori
(ruolo «app», tipo «azione_fallita») e una notifica: l'utente lo vede subito e può chiedere all'Assistente di indagare.
Non fa mai fallire chi lo chiama."""

import logging
import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlmodel import Session, col, delete, select

from searchjob.actions.models import ActionLog
from searchjob.privacy.pseudonymize import PiiMap, pseudonymize

log = logging.getLogger("searchjob")
KEEP = timedelta(days=30)
_ID = re.compile(r"/[0-9a-f]{8}-[0-9a-f-]{27,}|/[0-9a-f]{32}|/\d+(?=/|$)", re.I)
_SECRET = re.compile(r"(password|passw\w*|pwd|token|chiave|key)(\s*[:=]?\s*)\S+", re.I)
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
# (metodo, frammento del percorso) → nome dell'azione; il primo che corrisponde vince
LABELS: list[tuple[str, str, str]] = [
    ("POST", "/search", "Avvia ricerca"), ("POST", "/sources/find", "Cerca nuove fonti"),
    ("POST", "/sources/activate", "Attiva fonti"), ("POST", "/sources/discover", "Scoperta delle fonti"),
    ("POST", "/connettori/", "Verifica di un collegamento"), ("PUT", "/settings/mail", "Salva l'account email"),
    ("POST", "/settings/mail/", "Verifica dell'email"), ("POST", "/documents", "Carica documenti"),
    ("DELETE", "/documents/", "Elimina un documento"), ("POST", "/cv", "Genera CV"),
    ("POST", "/apply", "Candidatura veloce"), ("POST", "/confirm", "Conferma invio"),
    ("POST", "/followup", "Invia sollecito"), ("PUT", "/status", "Cambia stato della candidatura"),
    ("PUT", "/preferences", "Salva preferenze"), ("POST", "/keys", "Chiave API"),
    ("POST", "/proposals/", "Proposta del profilo"), ("POST", "/companies", "Aziende"),
    ("POST", "/outreach", "Candidature spontanee"), ("POST", "/backup", "Backup"),
    ("PUT", "/settings/app", "Salva impostazioni"), ("POST", "/vault", "Cassaforte"),
]
TASK_LABELS = {
    "document.extract": "Lettura di un documento", "document.analyze": "Analisi di un documento",
    "search.run": "Ricerca annunci", "discovery.run": "Ricerca di nuove fonti", "job.import": "Importazione di un annuncio",
    "application.form": "Compilazione del modulo di candidatura", "profile.checks": "Controllo del profilo",
}


def endpoint_of(method: str, path: str) -> str:
    path = (path or "").split("?")[0].removeprefix("/api/v1")
    return f"{method.upper()} {_ID.sub('/{id}', path)}"[:200]


def label_for(method: str, path: str) -> str:
    method = method.upper()
    for m, fragment, label in LABELS:
        if m == method and fragment in path:
            return label
    first = (path.split("?")[0].removeprefix("/api/v1").strip("/").split("/") or [""])[0]
    return f"Operazione ({method} {first})"


def clean_message(text: str | None) -> str | None:
    """Corto, pseudonimizzato, senza password, chiavi né email."""
    if not text:
        return None
    text = _SECRET.sub(r"\1\2•••", " ".join(str(text).split()))
    text = _EMAIL.sub("<EMAIL>", text)
    return pseudonymize(text, PiiMap(), {})[:500]


def record(session: Session, *, user_id: uuid.UUID | None, profile_id: uuid.UUID | None, method: str, path: str,
           status: int | None, message: str | None = None, task_id: uuid.UUID | None = None,
           action: str | None = None, outcome: str | None = None) -> ActionLog:
    outcome = outcome or ("ok" if status is not None and status < 400 else "errore")
    row = ActionLog(user_id=user_id, profile_id=profile_id, action=(action or label_for(method, path))[:120],
                    endpoint=endpoint_of(method, path), outcome=outcome, http_status=status,
                    message=clean_message(message) if outcome != "ok" else None, task_id=task_id)
    session.add(row)
    session.commit()
    session.refresh(row)
    if outcome != "ok":
        _report(session, row)
    return row


def _report(session: Session, row: ActionLog) -> None:
    """Errore nella pagina Errori e notifica (se c'è un profilo): mai un'eccezione verso chi ha chiamato."""
    try:
        from searchjob.agent_errors import service as agent_errors

        agent_errors.record(session, "app", "azione_fallita", f"{row.action}: {row.message or row.endpoint}",
                            profile_id=row.profile_id)
        if row.profile_id:
            from searchjob.notifications.service import notify

            notify(session, row.profile_id, "azione_fallita", f"Non riuscito: {row.action}"[:150],
                   row.message or "", link=f"/errori?azione={row.id}")
    except Exception:  # noqa: BLE001 - il registro non deve rompere l'azione dell'utente
        log.exception("Segnalazione di un'azione non riuscita")
        session.rollback()


def failures(session: Session, user_id: uuid.UUID, after: datetime) -> list[ActionLog]:
    return list(session.exec(select(ActionLog).where(
        ActionLog.user_id == user_id, col(ActionLog.outcome) != "ok", col(ActionLog.seen).is_(False),
        ActionLog.at > after).order_by(col(ActionLog.at))).all())


def expect_search(session: Session, *, user_id: uuid.UUID | None, profile_id: uuid.UUID | None, collected: int,
                  errors: list[str]) -> ActionLog | None:
    """«Avvia ricerca» riuscita ma senza annunci raccolti e con fonti in errore: l'utente deve saperlo."""
    if collected > 0 or not errors:
        return None
    return record(session, user_id=user_id, profile_id=profile_id, method="POST", path="/search", status=200,
                  action="Avvia ricerca", outcome="esito_mancato",
                  message="Nessun annuncio raccolto: " + "; ".join(errors[:3]))


def on_task_failure(task: Any) -> None:
    """Agganciato a core.tasks: un lavoro in background finito in errore è un esito mancato."""
    from searchjob.core.db import engine

    payload = task.payload or {}
    try:
        with Session(engine) as session:
            user = payload.get("user_id")
            profile = payload.get("profile_id")
            if not user and profile:
                from searchjob.profiles.models import Profile

                owner = session.get(Profile, uuid.UUID(profile))
                user = str(owner.owner_id) if owner else None
            record(session, user_id=uuid.UUID(user) if user else None,
                   profile_id=uuid.UUID(profile) if profile else None, method="TASK", path=f"/{task.kind}",
                   status=None, message=(task.error or "").split("\n")[0], task_id=task.id,
                   action=TASK_LABELS.get(task.kind, task.kind), outcome="esito_mancato")
    except Exception:  # noqa: BLE001 - come sopra
        log.exception("Registro di un task non riuscito")


def cleanup(session: Session, now: datetime | None = None) -> None:
    now = now or datetime.now(UTC)
    session.exec(delete(ActionLog).where(col(ActionLog.at) < now - KEEP))  # type: ignore[call-overload]
    session.commit()


def daily_cleanup() -> None:
    from searchjob.core.db import engine

    with Session(engine) as session:
        cleanup(session)


def _register() -> None:
    from searchjob.core import tasks
    from searchjob.core.config import settings

    tasks.on_failure(on_task_failure)
    if settings.SCHEDULE_SEARCH:
        tasks.register_periodic(daily_cleanup)


_register()
