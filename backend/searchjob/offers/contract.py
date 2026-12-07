"""Lettura del contratto o della lettera d'offerta (spec Funzioni prima del collaudo §2.4).

L'AI (`lettore_contratto`) estrae le voci con la frase citata; il confronto con la legge lo fanno le regole di
`contract_rules`, senza AI. Il documento lo sceglie l'utente: identità e documenti sanitari non si leggono mai qui;
uno nel dubbio va al cloud solo con la conferma (stesso flusso dell'archivio, `ConsentRequired`). Dove va il testo
lo decide `run_role` (`privacy.destination.route`): `data=` dice che cosa parte, nessun filtro a mano.
"""

import re
import uuid
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel
from sqlmodel import Session, col, select

from searchjob.ai.runner import run_role
from searchjob.applications.models import Application
from searchjob.documents import (
    CONSENT_PENDING,
    classify_text,
    identity_type,
    sensitivity,
)
from searchjob.documents.models import RESERVED, Document
from searchjob.jobs import clean_text
from searchjob.offers.contract_rules import ClauseCheck, evaluate, rules
from searchjob.offers.models import ContractReading
from searchjob.privacy import Consent, Data

ROLE = "lettore_contratto"
PURPOSE = "contratto"  # `Document.purpose` dei file caricati da «Leggi il contratto»: niente analisi per la scheda
MAX_TEXT = 40_000
READY = ("testo_estratto", "analizzato")
_CONTRACT_TYPE = re.compile(r"contratt|offert|lettera|assunzion|unilav", re.IGNORECASE)


class ContractRefused(ValueError):
    """Il documento non si legge come contratto: il messaggio è per l'utente."""


class NotReady(ValueError):
    """Il testo del documento non è ancora pronto (lettura in corso, conferma in attesa) o è vuoto."""


class ContractReview(BaseModel):
    document_id: uuid.UUID
    document_name: str
    items: list[ClauseCheck]
    analyzed_on: str | None = None  # pc | cloud
    created_at: datetime
    truncated: bool = False  # documento più lungo di `MAX_TEXT`: l'AI ne ha letto solo la prima parte
    advice: str  # «fallo vedere a un CAF, a un sindacato o a un consulente del lavoro»


def _kind(doc: Document) -> str | None:
    """Il tipo del documento: quello salvato o, se manca, quello riconosciuto sul PC dal testo."""
    found = classify_text(doc.text) if doc.text else None
    return doc.doc_type or (found.doc_type if found else None)


def refusal(doc: Document) -> str | None:
    """Perché questo documento non si legge come contratto, o None se si può leggere. Identità (anche dalla MRZ o
    dalla categoria scelta) e sanità prima di tutto: non si allegano e non partono mai da qui."""
    if identity_type(doc):
        return "È un documento d'identità: non lo leggo come contratto e non lo mando a nessuna AI"
    found = classify_text(doc.text) if doc.text else None
    if doc.category in RESERVED or (found and found.category in RESERVED):
        return "È un documento sanitario: non lo leggo come contratto e non lo mando a nessuna AI"
    if doc.purpose == PURPOSE or _CONTRACT_TYPE.search(_kind(doc) or ""):
        return None
    return "Scegli il contratto o la lettera d'offerta: questo documento non sembra uno dei due"


def choosable(session: Session, profile_id: uuid.UUID) -> list[Document]:
    """I documenti del profilo che si possono leggere come contratto, i più recenti per primi."""
    docs = session.exec(select(Document).where(Document.profile_id == profile_id)
                        .order_by(col(Document.created_at).desc())).all()
    return [d for d in docs if (d.purpose == PURPOSE or d.doc_type) and refusal(d) is None]


def _owned_doc(session: Session, app: Application, document_id: uuid.UUID) -> Document:
    doc = session.get(Document, document_id)
    if doc is None or doc.profile_id != app.profile_id:
        raise LookupError("Documento non trovato")
    return doc


def _out(row: ContractReading, doc: Document) -> ContractReview:
    return ContractReview(document_id=doc.id, document_name=doc.original_name, analyzed_on=row.analyzed_on, truncated=row.truncated,
                          items=[ClauseCheck.model_validate(i) for i in row.items or []], created_at=row.created_at,
                          advice=rules()["consiglio"].strip())


def stored(session: Session, app: Application) -> ContractReview | None:
    row = session.get(ContractReading, app.id)
    doc = session.get(Document, row.document_id) if row else None
    return _out(row, doc) if row and doc else None


def review(session: Session, app: Application, document_id: uuid.UUID, *,
           consents: tuple[Consent, ...] = ()) -> ContractReview:
    """Legge il documento scelto e lo confronta con le regole; salva e restituisce l'esito.
    `LookupError` (documento di un altro profilo), `ContractRefused`, `NotReady`; dall'AI `ConsentRequired` (nel
    dubbio e solo il cloud: serve il clic dell'utente) e `AllModelsFailed`."""
    doc = _owned_doc(session, app, document_id)
    if why := refusal(doc):
        raise ContractRefused(why)
    if doc.status == CONSENT_PENDING:
        raise NotReady("Il documento aspetta la tua conferma nell'archivio prima di essere letto")
    if doc.status == "caricato":
        raise NotReady(doc.status_message or "Sto ancora leggendo il documento: riprova tra poco")
    if doc.status not in READY:  # errore o testo da verificare: il motivo salvato dalla lettura
        raise NotReady(doc.status_message or "Il documento non si legge: caricane una copia più nitida")
    text = (doc.text or "").strip()
    if not text:
        raise NotReady("Nel documento non c'è testo leggibile: caricane una copia più nitida")
    # nel dubbio (OCR incerto, tipo non riconosciuto) vale come identità: al cloud solo con conferma, e il runner
    # toglie i valori dei campi personali (`strip_identity`, solo qui: toglierebbe anche la sede di lavoro)
    data = Data.IDENTITY_TEXT if sensitivity(doc) else Data.PERSONAL_TEXT
    used: dict[str, Any] = {}
    # testo scritto dall'azienda: via testo nascosto, caratteri invisibili e recapiti di terzi (`clean_text`); la
    # citazione si controlla poi sul testo intero del documento
    cleaned = clean_text(text)[0]
    truncated = len(cleaned) > MAX_TEXT
    result = run_role(ROLE, {"testo": cleaned[:MAX_TEXT]}, profile_id=app.profile_id, session=session, data=data,
                      consents=consents, document_id=doc.id, used=used)
    items = evaluate(result, text, truncated=truncated)
    row = session.get(ContractReading, app.id) or ContractReading(application_id=app.id, document_id=doc.id)
    row.document_id, row.items = doc.id, [i.model_dump(mode="json") for i in items]
    row.truncated = truncated
    row.analyzed_on = ("pc" if used["local"] else "cloud") if used else None
    row.created_at = datetime.now(UTC)
    session.add(row)
    session.commit()
    session.refresh(row)
    return _out(row, doc)
