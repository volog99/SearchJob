"""Interfaccia pubblica delle candidature per gli altri moduli e il server MCP."""

import uuid
from typing import Any

from sqlmodel import Session

from searchjob.applications.followup import FollowupError, draft_followup
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.applications.quick_apply import Prepared, prepare_material, quick_apply

__all__ = ["FollowupError", "Prepared", "prepare_followup", "prepare_material", "send_prepared"]


def send_prepared(session: Session, profile: Any, job_id: uuid.UUID, prepared: Prepared, *,
                  user_email: str) -> Application:
    """Candidatura via email con lettera e CV già preparati e mostrati all'utente: stessi controlli della
    candidatura veloce (truffa, limiti, documenti d'identità, mai un secondo invio), nessun rischio accettato."""
    return quick_apply(session, profile, job_id, user_email=user_email, prepared=prepared)


def prepare_followup(session: Session, profile: Any, app: Application) -> Application:
    """Bozza di sollecito chiesta subito (non dopo i giorni d'attesa): mai inviata, solo salvata.

    Se c'è già una bozza la si tiene (nessun token speso). Solleva `FollowupError` se il sollecito non ha senso
    e `ValueError` se la bozza non supera la verifica di fedeltà."""
    if app.status != "inviata" or app.sent_at is None:
        raise FollowupError(409, "Il sollecito si prepara solo per una candidatura inviata e senza risposta")
    if app.followup_sent_at is not None:
        raise FollowupError(409, "Sollecito già inviato")
    if (app.followup_draft or "").strip():
        return app
    app.followup_draft = draft_followup(session, profile, app)
    session.add(ApplicationEvent(application_id=app.id, kind="sollecito_proposto"))
    session.add(app)
    session.commit()
    session.refresh(app)
    return app
