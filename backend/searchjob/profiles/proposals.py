# Ripristino delle date ispirato a Resume-Matcher/apps/backend/app/services/parser.py (restore_dates_from_markdown)
"""Analisi dei documenti con l'AI e proposte di modifica alla scheda, da accettare o rifiutare."""

import re
import uuid
from datetime import UTC, date, datetime
from typing import Any

from pydantic import ValidationError
from sqlalchemy import JSON, Column, update
from sqlmodel import Field, Session, SQLModel

from searchjob.ai.runner import AllModelsFailed, ConsentRequired, run_role
from searchjob.core import tasks
from searchjob.core.errors import friendly
from searchjob.documents import (
    CONSENT_PENDING,
    CONSENT_PHASE,
    IDENTITY_LABEL,
    ask_consent,
    sensitivity,
)
from searchjob.documents.classify import classify, find_expiry
from searchjob.documents.identity import has_mrz, parse_mrz_text
from searchjob.documents.models import SENSITIVE, Document
from searchjob.documents.naming import archive_name
from searchjob.documents.pairing import auto_pair
from searchjob.monitor import DocumentEvent, emit
from searchjob.notifications.service import notify
from searchjob.privacy import Consent, Data
from searchjob.profiles import auto_accept
from searchjob.profiles.dates import parse_it_date
from searchjob.profiles.models import Profile
from searchjob.profiles.sheet import (
    Patch,
    Sheet,
    Source,
    apply_patch,
    conflicts,
    split_name,
)

MAX_TEXT = 30000
ANALYST = "analista_documenti"


class Proposal(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    document_id: uuid.UUID | None = Field(default=None, foreign_key="document.id", ondelete="CASCADE")
    patch: dict[str, Any] = Field(sa_column=Column(JSON))
    conflict: list[dict[str, Any]] | None = Field(default=None, sa_column=Column(JSON))
    status: str = Field(default="in_attesa", max_length=12)  # in_attesa|accettata|rifiutata|automatica|annullata|doppione
    previous: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))  # per «Annulla» di un aggiornamento
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


def _normalize_dates(value: dict[str, Any]) -> dict[str, Any]:
    out = dict(value)
    for key in ("startDate", "endDate", "data", "scadenza", "date"):
        if isinstance(out.get(key), str):
            parsed = parse_it_date(out[key])
            if parsed is not None:
                iso = parsed.to_iso()
                if iso is None:
                    out.pop(key)
                else:
                    out[key] = iso
    return out


LITERAL_FIELDS = ("durata", "esito", "numero")  # dell'attestato: valgono solo se scritti nel documento


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


def grounded(value: str, text: str) -> bool:
    """Il valore si legge nel testo del documento a parole e numeri interi (maiuscole, spazi e punteggiatura a
    parte): «4 ore» non è dentro «14 ore», e l'AI non inventa un numero."""
    wanted = _words(value)
    if not wanted:
        return False
    have = _words(text)
    return any(have[i:i + len(wanted)] == wanted for i in range(len(have) - len(wanted) + 1))


def _only_written(patch_path: str, value: dict[str, Any], text: str, dropped: list[str] | None = None) -> dict[str, Any]:
    """`attestati` e `attestati/<n>`: durata, esito e numero restano solo se scritti nel testo; gli scartati
    finiscono in `dropped`."""
    if patch_path.split("/", 1)[0] != "attestati" or not isinstance(value, dict):
        return value
    out: dict[str, Any] = {}
    for k, v in value.items():
        if k in LITERAL_FIELDS and not (isinstance(v, str) and grounded(v, text)):
            if v not in (None, "") and dropped is not None:
                dropped.append(k)
            continue
        out[k] = v
    return out


def unwritten_note(dropped: list[str]) -> str:
    names = " e ".join(d.capitalize() for d in dict.fromkeys(dropped))
    return f"{names}: non trovato nel testo letto, non l'ho aggiunto"


NO_AI_NOTE = ("Nessuna AI collegata: collegane una in Impostazioni › Intelligenza artificiale "
              "per leggere i dati di questo documento.")


def _ai_unavailable(exc: BaseException) -> str:
    """Cosa legge l'utente quando l'analisi non parte: senza nessuna AI collegata un invito, non un errore tecnico."""
    return NO_AI_NOTE if "Nessun provider AI collegato" in str(exc) else f"Analisi AI non disponibile: {friendly(exc)}"


def _parse_expiry(value: str | None) -> date | None:
    parsed = parse_it_date(value) if value else None
    if parsed is None or parsed.year is None:
        return None
    return date(parsed.year, parsed.month or 12, 1 if parsed.month else 31)


def analyze_document(session: Session, doc: Document, consents: tuple[Consent, ...] = ()) -> int:
    """Analizza il documento e crea le proposte; restituisce quanti dati sono entrati da soli. `consents`: la
    conferma data con un clic per questo documento (solo da `ingest.run_extract`, mai da un lavoro automatico).
    La Salute si analizza come gli altri documenti (spec Provider AI liberi, decisione 4)."""
    profile = session.get(Profile, doc.profile_id)
    assert profile is not None
    doc.analyzed_on = None
    confirmed = any(c.kind == "identita" and c.document_id == doc.id for c in consents)
    kind = sensitivity(doc)  # riconoscimento sul PC prima dell'AI (§5.3)
    label = kind[1] if kind else None
    if kind and kind[0] == "identita" and not confirmed:  # fuori dai ruoli automatici (decisione 8): niente AI
        _archive_identity(session, doc, profile, label or IDENTITY_LABEL)
        return 0
    found, expiry = classify(doc.text), find_expiry(doc.text)
    if found and found.category == "identita" and kind is None:  # l'utente ha detto «No»: il tipo non decide
        found = None
    payload = {"tipo_file": doc.original_name.rsplit(".", 1)[-1].lower(), "testo": (doc.text or "")[:MAX_TEXT]}
    if found:
        payload["tipo_riconosciuto"] = found.doc_type
    data = Data.IDENTITY_TEXT if kind or confirmed else Data.PERSONAL_TEXT  # nel dubbio: al cloud solo con conferma
    used: dict[str, Any] = {}
    try:
        result = run_role(ANALYST, payload, profile_id=profile.id, session=session, data=data, consents=consents,
                          document_id=doc.id, used=used)
    except ConsentRequired as exc:  # nel dubbio e nessun modello sul PC: si aspetta il clic dell'utente
        ask_consent(doc, exc.ask, exc.provider)
        return 0
    except AllModelsFailed as exc:
        if confirmed:  # confermato come identità: il testo non resta in chiaro anche se l'AI non risponde
            _archive_identity(session, doc, profile, label or IDENTITY_LABEL)
            doc.status_message = _ai_unavailable(exc)
            return 0
        doc.status, doc.status_message = "da_verificare", _ai_unavailable(exc)
        if found:  # il tipo riconosciuto sul PC basta per archiviarlo bene
            doc.category, doc.doc_type, doc.expiry = found.category, found.doc_type, expiry
            _set_archive_name(doc, profile)
        elif doc.identity_user_says_no:  # «No» nel dubbio: un documento normale ha una categoria
            doc.category = doc.category or "altro"
        return 0
    if used:  # l'etichetta dice all'utente dove
        doc.analyzed_on = "pc" if used["local"] else "cloud"
    if confirmed:
        # dopo la conferma sempre come identità, qualunque sia la risposta dell'Analista (§5.3): testo tolto
        _archive_identity(session, doc, profile, label or result.get("doc_type") or IDENTITY_LABEL,
                          fallback_expiry=_parse_expiry(result.get("expiry")))
        return 0
    doc.category = found.category if found else result.get("category")
    if doc.identity_user_says_no and (not doc.category or doc.category in SENSITIVE):
        doc.category = "altro"  # «No» nel dubbio: decide l'utente, mai «identita» con il testo in chiaro
    doc.doc_type = found.doc_type if found else result.get("doc_type")
    doc.expiry, doc.extracted = expiry or _parse_expiry(result.get("expiry")), result
    sheet = Sheet.model_validate(profile.sheet or {})
    created: list[Proposal] = []
    dropped: list[str] = []
    for raw in result.get("patches", []):
        try:
            patch = Patch(op=raw["op"], path=raw["path"], value=_normalize_dates(_only_written(raw["path"], raw["value"], doc.text or "", dropped)),
                          source=Source(document_id=doc.id))
        except (ValidationError, KeyError, TypeError):  # patch non valida (es. `update` su un elenco): si scarta
            continue
        found = [c.model_dump(mode="json") for c in conflicts(sheet, patch)]
        created.append(Proposal(profile_id=profile.id, document_id=doc.id,
                                patch=patch.model_dump(mode="json"), conflict=found or None))
    session.add_all(created)
    added, pending = auto_accept.apply_safe(session, profile, created)
    if created:
        notify(session, profile.id, "documento",  # il nome nel titolo: una notifica per documento (regola 153)
               f"Documento analizzato: «{doc.original_name}», {added} dati aggiunti, {pending} da confermare",
               link="/profilo")
    doc.status, doc.status_message = "analizzato", unwritten_note(dropped) if dropped else None
    _set_archive_name(doc, profile)
    return added


def _archive_identity(session: Session, doc: Document, profile: Profile, identity: str, *,
                      fallback_expiry: date | None = None) -> None:
    doc.category, doc.doc_type, doc.status, doc.status_message = "identita", identity, "analizzato", None
    mrz = parse_mrz_text(doc.text or "")
    if mrz and mrz.get("expiration_date"):
        doc.expiry = date.fromisoformat(mrz["expiration_date"])
    doc.expiry = doc.expiry or find_expiry(doc.text) or fallback_expiry
    doc.extracted = {"mrz": has_mrz(doc.text), "len": len(doc.text or "")}  # per riconoscere il retro
    doc.text = None  # il testo di un documento d'identità non resta in chiaro nel database
    other = auto_pair(session, doc)
    for side in (doc, other) if other else (doc,):
        _set_archive_name(side, profile)


def _set_archive_name(doc: Document, profile: Profile) -> None:
    full_name = ((profile.sheet or {}).get("basics") or {}).get("name") or ""
    surname = split_name(full_name)[1]
    ext = doc.original_name.rsplit(".", 1)[-1] if "." in doc.original_name else "bin"
    doc.archive_name = archive_name(doc.category, doc.doc_type, surname, doc.side, doc.expiry, ext)


def run_analyze(payload: dict, consents: tuple[Consent, ...] = ()) -> dict:
    """Lavoro `document.analyze`; `consents` solo nella chiamata diretta di `ingest.run_extract` dopo un clic."""
    from searchjob.core.db import engine

    with Session(engine) as session:
        doc = session.get(Document, uuid.UUID(payload["document_id"]))
        if doc is None or (doc.purpose and sensitivity(doc) is None):  # lettura dedicata (es. contratto): niente
            return {"skipped": True}  # proposte per la scheda; l'identità sì, per archiviarla senza AI
        doc.phase, doc.progress = "analisi AI", 60
        session.add(doc)
        session.commit()
        tasks.report(60, f"Analizzo {doc.original_name} e preparo i dati per il profilo")
        added = 0
        try:
            added = analyze_document(session, doc, consents)
            if doc.doc_type:  # monitor: il tipo fuori dall'elenco chiuso (testo libero dell'Analista) è «Documento»
                emit(DocumentEvent, document_type=doc.doc_type)
        except Exception as exc:  # l'utente vede il motivo e può rianalizzare
            session.rollback()
            doc = session.get(Document, uuid.UUID(payload["document_id"]))
            assert doc is not None
            doc.status, doc.status_message = "da_verificare", f"Analisi non riuscita: {friendly(exc, ours=True)}"
        doc.phase, doc.progress = {"analizzato": ("fatto", 100), CONSENT_PENDING: (CONSENT_PHASE, 100)}.get(
            doc.status, ("da verificare", 100))
        session.add(doc)
        session.commit()
        if added:
            auto_accept.schedule_checks(doc.profile_id)
        return {"status": doc.status}


class ProposalHandled(Exception):
    """La proposta non è più in attesa (già accettata o rifiutata, anche da un altro clic)."""


def _claim(session: Session, proposal: Proposal, status: str) -> None:
    """Cambia stato solo se la proposta è ancora in attesa, in un'unica UPDATE: un doppio clic agisce una volta."""
    result = session.execute(update(Proposal).where(Proposal.id == proposal.id, Proposal.status == "in_attesa")  # type: ignore[arg-type]
                             .values(status=status))
    if result.rowcount != 1:  # type: ignore[attr-defined]
        session.rollback()
        raise ProposalHandled


def accept_proposal(session: Session, proposal: Proposal) -> Profile:
    _claim(session, proposal, "accettata")
    profile = session.get(Profile, proposal.profile_id)
    assert profile is not None
    sheet = apply_patch(Sheet.model_validate(profile.sheet or {}), Patch.model_validate(proposal.patch))
    profile.sheet = sheet.model_dump(mode="json", exclude_none=True)
    proposal.status = "accettata"
    session.add_all([profile, proposal])
    session.commit()
    session.refresh(profile)
    auto_accept.schedule_checks(profile.id)  # controllo del profilo e CV aggiornato
    return profile


def reject_proposal(session: Session, proposal: Proposal) -> None:
    _claim(session, proposal, "rifiutata")
    proposal.status = "rifiutata"
    session.add(proposal)
    session.commit()


tasks.register("document.analyze", run_analyze, lane="interactive")
