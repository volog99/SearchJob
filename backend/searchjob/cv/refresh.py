"""CV sempre aggiornato (spec Fase 9 §4): impronta della scheda, aggiornamento da solo, ultime versioni.

Il CV generale si rigenera senza AI, nello stesso stile dell'ultimo; la versione inglese (che usa l'AI)
resta da rigenerare a mano.
"""

import hashlib
import json
import uuid
from typing import Any

from sqlmodel import Session, col, select

from searchjob.core import tasks
from searchjob.cv.models import GeneratedCV
from searchjob.profiles.models import Profile
from searchjob.profiles.sheet import Sheet

KEEP_VERSIONS = 5
REFRESH_DELAY = 8.0  # secondi dopo l'ultimo dato aggiunto: una sola rigenerazione per una serie


def _strip_sources(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _strip_sources(v) for k, v in value.items() if k != "source"}
    if isinstance(value, list):
        return [_strip_sources(v) for v in value]
    return value


def sheet_hash(sheet: Sheet) -> str:
    """Impronta del contenuto della scheda: la provenienza delle voci non conta."""
    data = _strip_sources(sheet.model_dump(mode="json", exclude_none=True))
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def latest_general(session: Session, profile_id: uuid.UUID) -> GeneratedCV | None:
    return session.exec(select(GeneratedCV).where(GeneratedCV.profile_id == profile_id,
                                                  col(GeneratedCV.job_id).is_(None))
                        .order_by(col(GeneratedCV.created_at).desc(), col(GeneratedCV.version).desc())).first()


def cv_status(session: Session, profile: Profile) -> dict[str, Any]:
    cv = latest_general(session, profile.id)
    if cv is None:
        return {"cv": None, "outdated": False}
    return {"cv": cv, "outdated": cv.sheet_hash != sheet_hash(Sheet.model_validate(profile.sheet or {}))}


def schedule(profile_id: Any) -> None:
    """Da chiamare dopo il commit dei dati nuovi (regola 149)."""
    if tasks.is_registered("cv.refresh"):
        tasks.submit_debounced("cv.refresh", {"profile_id": str(profile_id)}, delay=REFRESH_DELAY)


def prune(session: Session, profile_id: uuid.UUID, style: str) -> None:
    """Tiene le ultime versioni del CV generale di uno stile; le più vecchie si cancellano con i loro file."""
    from searchjob.documents.manage import DocumentInUse, delete_document
    from searchjob.documents.models import Document

    old = session.exec(select(GeneratedCV).where(GeneratedCV.profile_id == profile_id, GeneratedCV.style == style,
                                                 col(GeneratedCV.job_id).is_(None))
                       .order_by(col(GeneratedCV.version).desc())).all()[KEEP_VERSIONS:]
    for cv in old:
        docs = [session.get(Document, d) for d in (cv.pdf_document_id, cv.docx_document_id) if d]
        try:
            for doc in (d for d in docs if d is not None):
                delete_document(session, doc, keep_data=True)  # l'ultimo cancella anche la versione
        except DocumentInUse:
            continue  # allegato a una candidatura ancora da inviare: resta finché serve
        if session.get(GeneratedCV, cv.id) is not None:
            session.delete(cv)
            session.commit()


def run_refresh(payload: dict) -> dict:
    from searchjob.core.db import engine
    from searchjob.cv.privacy_clause import needs_clause
    from searchjob.cv.render import generate_cv
    from searchjob.settings.service import get_settings

    with Session(engine) as session:
        profile = session.get(Profile, uuid.UUID(payload["profile_id"]))
        if profile is None:
            return {"skipped": "profilo eliminato"}
        status = cv_status(session, profile)
        cv = status["cv"]
        if cv is None:
            return {"skipped": "nessun CV generato"}
        if not status["outdated"]:
            return {"skipped": "già aggiornato"}
        if cv.lang != "it":
            return {"skipped": "versione inglese: si rigenera a mano (usa l'AI)"}
        tasks.report(30, f"Rigenero il CV ({cv.style}) con i dati nuovi del profilo")
        privacy = needs_clause("", get_settings(session).privacy_clause)
        fresh = generate_cv(session, profile, cv.style, "it", privacy=privacy)  # type: ignore[arg-type]
        return {"version": fresh.version}


tasks.register("cv.refresh", run_refresh)
