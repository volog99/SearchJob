"""Fermate di una candidatura con un codice (spec funzioni prima del collaudo §2.9, «Andamento»).

Contratto (tappa C0): `STOP_CODES`, `StopCode`, `SentBy` e `stop`. Oggi `stop` fa quello che fa `_stop` di
`quick_apply.py` (la candidatura passa al capo, con evento e avviso) e rifiuta un codice sconosciuto. Il codice
non si salva ancora: i campi `Application.sent_by`, `stop_code` e `capo_seconds` (con la migrazione) e il
passaggio dei chiamanti da `_stop` e `forms/run._set` a `stop` arrivano dopo l'unione della PR #217, che tocca
`applications/models.py`. La variante A/B di ogni invio c'è già: `insights.models.ApplicationVariant`."""

from datetime import UTC, datetime
from typing import Literal, get_args

from sqlmodel import Session

from searchjob.applications.models import Application, ApplicationEvent
from searchjob.notifications.service import notify

StopCode = Literal["captcha", "accesso", "domanda_senza_risposta", "azienda_preferita", "selezionatore",
                   "esito_incerto", "truffa", "fedelta", "altro"]
STOP_CODES: tuple[StopCode, ...] = get_args(StopCode)
SentBy = Literal["capo", "da_solo"]  # chi ha inviato: di serie «capo», anche per le candidature vecchie


def stop(session: Session, app: Application, code: StopCode, reason: str) -> Application:
    """Ferma la candidatura e la passa al capo con il motivo (testo per l'utente, in italiano)."""
    if code not in STOP_CODES:
        raise ValueError(f"codice di fermata sconosciuto: {code}")
    app.status, app.reason, app.updated_at = "serve_intervento", reason, datetime.now(UTC)
    session.add(ApplicationEvent(application_id=app.id, kind="serve_intervento", detail=reason))
    notify(session, app.profile_id, "serve_intervento", "Una candidatura ha bisogno di te", reason,
           link=f"/candidature?app={app.id}")
    session.add(app)
    session.commit()
    session.refresh(app)
    return app
