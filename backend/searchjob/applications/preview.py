"""Anteprima di un invio (decisione del capo del 05/12/2026): ciò che partirà davvero, salvato una volta.

«Candidatura veloce» prepara destinatario, oggetto, testo e allegati e li salva come evento «anteprima»; solo
«Invia davvero», con l'id di quell'anteprima, li invia (`applications.send.send_preview`). Così parte proprio ciò che
l'utente ha visto, anche se nel frattempo cambiano profilo o annuncio.
"""

import json
import uuid
from dataclasses import dataclass, field

from sqlmodel import Session, col, select

from searchjob.applications.models import Application, ApplicationEvent

KIND = "anteprima"  # stato della candidatura in attesa di «Invia davvero»
EVENT = "anteprima_invio"  # evento che conserva il materiale (JSON interno, mai mostrato nel registro)


@dataclass(frozen=True)
class Preview:
    id: uuid.UUID  # id dell'evento: «Invia davvero» deve citarlo
    channel: str  # email | form
    recipient: str  # indirizzo email o pagina del modulo
    subject: str | None  # solo per l'email
    body: str  # testo dell'email o lettera caricata nel modulo
    attachments: list[str]
    cv_document_id: uuid.UUID | None = None
    identity_document_ids: list[uuid.UUID] = field(default_factory=list)


def save(session: Session, app: Application, *, channel: str, recipient: str, subject: str | None, body: str,
         attachments: list[str], cv_document_id: uuid.UUID | None = None,
         identity_document_ids: list[uuid.UUID] | None = None) -> None:
    """Aggiunge l'anteprima alla sessione (il commit lo fa chi cambia lo stato della candidatura)."""
    detail = {"channel": channel, "recipient": recipient, "subject": subject, "body": body,
              "attachments": attachments, "cv_document_id": str(cv_document_id) if cv_document_id else None,
              "identity_document_ids": [str(x) for x in identity_document_ids or []]}
    session.add(ApplicationEvent(application_id=app.id, kind=EVENT, detail=json.dumps(detail, ensure_ascii=False)))


def latest(session: Session, app: Application) -> Preview | None:
    event = session.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id,
                                                        ApplicationEvent.kind == EVENT)
                         .order_by(col(ApplicationEvent.created_at).desc())).first()
    if event is None or not event.detail:
        return None
    data = json.loads(event.detail)
    cv = data.get("cv_document_id")
    return Preview(event.id, data["channel"], data["recipient"], data.get("subject"), data.get("body") or "",
                   list(data.get("attachments") or []), uuid.UUID(cv) if cv else None,
                   [uuid.UUID(x) for x in data.get("identity_document_ids") or []])
