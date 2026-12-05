"""I due clic della candidatura veloce nei test (decisione del capo del 05/12/2026): «Candidatura veloce» prepara
l'anteprima, «Invia davvero» la invia. Per i test del percorso d'invio, che prima partiva al primo clic."""

import uuid
from typing import Any

from sqlmodel import Session

from searchjob.applications import preview
from searchjob.applications.models import Application
from searchjob.applications.quick_apply import quick_apply
from searchjob.applications.send import send_preview


def apply_and_send(session: Session, profile: Any, job_id: uuid.UUID, **kwargs: Any) -> Application:
    app = quick_apply(session, profile, job_id, **kwargs)
    shown = preview.latest(session, app) if app.status == preview.KIND else None
    if shown is None:
        return app  # fermata prima dell'anteprima (serve intervento, già inviata, modulo in approvazione)
    return send_preview(session, profile, app, shown.id, user_email=kwargs.get("user_email", "utente"))
