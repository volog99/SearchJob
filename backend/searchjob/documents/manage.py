"""Gestione di un documento caricato (spec Fase 9 §1): dati collegati nella scheda ed eliminazione."""

import uuid
from typing import Any

from sqlmodel import Session, col, select

from searchjob.core import tasks
from searchjob.core.files import delete_file
from searchjob.documents.models import Document

SECTIONS = ("work", "education", "skills", "languages", "certificates", "patenti", "attestati")


class DocumentInUse(Exception):
    """Il documento serve a una candidatura spontanea ancora da inviare."""


def _label(section: str, item: dict[str, Any]) -> str:
    table: dict[str, list[Any]] = {
        "work": [item.get("position"), item.get("name")],
        "education": [item.get("studyType") or item.get("area"), item.get("institution")],
        "skills": [item.get("name")],
        "languages": [item.get("language"), item.get("fluency")],
        "certificates": [item.get("name"), item.get("issuer")],
        "patenti": [f"Patente {' '.join(str(c) for c in item.get('categorie') or [])}".strip()],
        "attestati": [item.get("nome"), item.get("ente")],
    }
    parts = table[section]
    return " — ".join(p for p in parts if p) or "voce senza nome"


FIELD_LABELS = {  # solo i testi brevi della voce, come li chiama l'utente (lettura animata, F36)
    "nome": "Corso", "ente": "Ente", "data": "Data", "scadenza": "Scadenza", "durata": "Durata", "esito": "Esito",
    "numero": "Numero", "name": "Nome", "position": "Ruolo", "location": "Luogo", "startDate": "Dal", "endDate": "Al",
    "institution": "Istituto", "studyType": "Titolo", "area": "Indirizzo", "language": "Lingua", "fluency": "Livello",
    "issuer": "Ente", "date": "Data"}


def _from(item: Any, doc_id: uuid.UUID) -> bool:
    return isinstance(item, dict) and str((item.get("source") or {}).get("document_id")) == str(doc_id)


def linked_items(sheet: dict[str, Any] | None, doc_id: uuid.UUID) -> list[dict[str, Any]]:
    """Le voci della scheda venute da questo documento, con un'etichetta leggibile."""
    sheet = sheet or {}
    return [{"section": section, "index": i, "label": _label(section, item)}
            for section in SECTIONS for i, item in enumerate(sheet.get(section) or []) if _from(item, doc_id)]


def linked_fields(sheet: dict[str, Any] | None, doc_id: uuid.UUID,
                  pending: list[tuple[str, dict[str, Any]]] | None = None) -> list[tuple[str, str, str]]:
    """(sezione, etichetta, valore) dei campi venuti da questo documento, da cercare sulla pagina: quelli già nella
    scheda e quelli ancora da confermare (`pending`: sezione e valore di una proposta in attesa)."""
    items = [(section, item) for section in SECTIONS for item in (sheet or {}).get(section) or [] if _from(item, doc_id)]
    items += [(section, value) for section, value in pending or [] if section in SECTIONS]
    return [(section, label, v.strip()) for section, item in items for key, label in FIELD_LABELS.items()
            if isinstance(v := item.get(key), str) and v.strip()]


def _clean_sheet(sheet: dict[str, Any], doc_id: uuid.UUID, keep_data: bool) -> dict[str, Any]:
    out = dict(sheet)
    for section in SECTIONS:
        items = out.get(section) or []
        if keep_data:  # i dati restano, senza più il riferimento al file eliminato
            out[section] = [{**it, "source": {**(it.get("source") or {}), "document_id": None}}
                            if _from(it, doc_id) else it for it in items]
        else:
            out[section] = [it for it in items if not _from(it, doc_id)]
    return out


def ensure_free(session: Session, doc_id: uuid.UUID) -> None:
    """Solleva `DocumentInUse` se il file è allegato a una candidatura spontanea ancora da concludere."""
    from searchjob.companies.models import Outreach
    from searchjob.companies.outreach import (
        ACTIVE,  # candidature spontanee che allegheranno ancora il file
    )

    waiting = session.exec(select(Outreach).where(Outreach.cv_document_id == doc_id,
                                                  col(Outreach.status).in_(ACTIVE))).first()
    if waiting is not None:
        raise DocumentInUse("Questo file è allegato a una candidatura spontanea non ancora conclusa")


def delete_document(session: Session, doc: Document, *, keep_data: bool) -> None:
    from searchjob.cv.models import GeneratedCV
    from searchjob.profiles.models import Profile
    from searchjob.profiles.proposals import Proposal

    ensure_free(session, doc.id)
    for proposal in session.exec(select(Proposal).where(Proposal.document_id == doc.id)).all():
        session.delete(proposal)
    for task in session.exec(select(tasks.Task).where(tasks.Task.status == "queued")).all():
        if (task.payload or {}).get("document_id") == str(doc.id):
            session.delete(task)
    profile = session.get(Profile, doc.profile_id)
    if profile is not None and profile.sheet:
        profile.sheet = _clean_sheet(profile.sheet, doc.id, keep_data)
        session.add(profile)
    for cv in session.exec(select(GeneratedCV).where((GeneratedCV.pdf_document_id == doc.id)
                                                     | (GeneratedCV.docx_document_id == doc.id))).all():
        cv.pdf_document_id = None if cv.pdf_document_id == doc.id else cv.pdf_document_id
        cv.docx_document_id = None if cv.docx_document_id == doc.id else cv.docx_document_id
        if cv.pdf_document_id is None and cv.docx_document_id is None:
            session.delete(cv)
        else:
            session.add(cv)
    if doc.group_id is not None:  # l'altro lato di un fronte/retro resta, da solo
        for other in session.exec(select(Document).where(Document.group_id == doc.group_id,
                                                         Document.id != doc.id)).all():
            other.group_id, other.side = None, None
            session.add(other)
    path = doc.storage_path
    session.delete(doc)
    session.commit()
    delete_file(path)
