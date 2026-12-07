"""Anteprima di un invio (decisione del capo del 05/12/2026): ciò che partirà davvero, salvato una volta.

«Candidatura veloce» prepara destinatario, oggetto, testo e allegati e li salva come evento «anteprima»; solo
«Conferma», con l'id di quell'anteprima, li invia (`applications.send.send_preview`). Così parte proprio ciò che
l'utente ha visto, anche se nel frattempo cambiano profilo o annuncio.
"""

import json
import mimetypes
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field

from sqlmodel import Session, col, select

from searchjob.applications.models import Application, ApplicationEvent
from searchjob.cv import Cited
from searchjob.documents.models import Document

KIND = "anteprima"  # stato della candidatura in attesa di «Conferma»
EVENT = "anteprima_invio"  # evento che conserva il materiale (JSON interno, mai mostrato nel registro)


@dataclass(frozen=True)
class Preview:
    id: uuid.UUID  # id dell'evento: «Conferma» deve citarlo
    channel: str  # email | form
    recipient: str  # indirizzo email o pagina del modulo
    subject: str | None  # solo per l'email
    body: str  # testo dell'email o lettera caricata nel modulo
    attachments: list[str]
    cv_document_id: uuid.UUID | None = None
    identity_document_ids: list[uuid.UUID] = field(default_factory=list)
    kinds: list[str] = field(default_factory=list)  # ruolo di ogni allegato (cv, lettera, identita); vuoto prima di C0d
    # frasi della lettera con la voce della scheda citata dal Copywriter (§6.5); vuoto = testo senza riferimenti
    cited: tuple[Cited, ...] = ()


@dataclass(frozen=True)
class PreviewFile:
    """Un allegato come lo vede l'utente nella finestra (C0d): nome, ruolo, tipo e, se c'è, il documento da aprire."""
    name: str
    kind: str | None  # cv | lettera | identita (None: anteprima salvata prima di C0d)
    mime: str
    document_id: uuid.UUID | None  # documento dell'archivio (CV e documenti d'identità dell'email)


def save(session: Session, app: Application, *, channel: str, recipient: str, subject: str | None, body: str,
         attachments: list[str], cv_document_id: uuid.UUID | None = None,
         identity_document_ids: list[uuid.UUID] | None = None, kinds: list[str] | None = None,
         cited: Sequence[Cited] = ()) -> None:
    """Aggiunge l'anteprima alla sessione (il commit lo fa chi cambia lo stato della candidatura). Per l'email gli
    allegati sono nell'ordine dei documenti: prima il CV, poi i documenti d'identità. `cited`: le frasi della lettera
    con la voce citata (§6.5), dentro l'evento come il testo."""
    detail = {"kinds": kinds or [], "channel": channel, "recipient": recipient, "subject": subject, "body": body,
              "attachments": attachments, "cv_document_id": str(cv_document_id) if cv_document_id else None,
              "identity_document_ids": [str(x) for x in identity_document_ids or []],
              "cited": [[c.text, c.ref] for c in cited]}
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
                   [uuid.UUID(x) for x in data.get("identity_document_ids") or []], list(data.get("kinds") or []),
                   tuple(Cited(text, ref) for text, ref in data.get("cited") or []))


def edit(session: Session, app: Application, subject: str | None, body: str, cited: Sequence[Cited] = ()) -> Preview:
    """L'utente ha riscritto titolo e lettera: nasce un'anteprima nuova (id nuovo) con gli stessi destinatario e
    allegati. «Conferma» deve citare questa, così parte proprio il testo che ha riletto (errore 734). `cited`: la
    lettera rifatta dal Copywriter; senza, restano i riferimenti di prima e valgono solo per le frasi non toccate
    (`cv.align`)."""
    shown = latest(session, app)
    if shown is None:
        raise LookupError("Nessuna anteprima da modificare")
    save(session, app, channel=shown.channel, recipient=shown.recipient,
         subject=subject if shown.subject is not None else None, body=body,
         attachments=shown.attachments, cv_document_id=shown.cv_document_id,
         identity_document_ids=shown.identity_document_ids, kinds=shown.kinds, cited=cited or shown.cited)
    session.commit()
    edited = latest(session, app)
    assert edited is not None
    return edited


def files(session: Session, shown: Preview) -> list[PreviewFile]:
    """Gli allegati con ruolo e tipo; per l'email anche il documento dell'archivio, che si può aprire."""
    ids = [shown.cv_document_id, *shown.identity_document_ids] if shown.channel == "email" else []
    out = []
    for i, name in enumerate(shown.attachments):
        kind = shown.kinds[i] if i < len(shown.kinds) else None
        doc_id = ids[i] if i < len(ids) else None
        doc = session.get(Document, doc_id) if doc_id else None
        cv_pdf = "application/pdf" if ids and i == 0 else None  # il CV parte sempre in PDF (`read_attachments`)
        mime = cv_pdf or (doc.mime if doc else None) or mimetypes.guess_type(name)[0] or "application/octet-stream"
        out.append(PreviewFile(name, kind, mime, doc.id if doc else None))
    return out
