"""Fermate di una candidatura con un codice (spec funzioni prima del collaudo §2.9, «Andamento»).

Contratto (tappa C0): `STOP_CODES`, `StopCode`, `SentBy` e `stop`. Oggi `stop` fa quello che fa `_stop` di
`quick_apply.py` (la candidatura passa al capo, con evento e avviso) e rifiuta un codice sconosciuto. Il codice
non si salva ancora: i campi `Application.sent_by`, `stop_code` e `capo_seconds` (con la migrazione) e il
passaggio dei chiamanti da `_stop` e `forms/run._set` a `stop` arrivano dopo l'unione della PR #217, che tocca
`applications/models.py`. La variante A/B di ogni invio c'è già: `insights.models.ApplicationVariant`."""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal, get_args

from sqlmodel import Session

from searchjob.applications.models import Application, ApplicationEvent
from searchjob.notifications.service import notify

StopCode = Literal["captcha", "accesso", "domanda_senza_risposta", "azienda_preferita", "selezionatore",
                   "esito_incerto", "truffa", "fedelta", "limite", "senza_canale", "portale_bloccato", "cassaforte",
                   "ai_non_disponibile", "annuncio_sparito", "documento_identita", "errore", "altro"]
STOP_CODES: tuple[StopCode, ...] = get_args(StopCode)
SentBy = Literal["capo", "da_solo"]  # chi ha inviato; vuoto nelle candidature di prima = «non noto»


@dataclass(frozen=True)
class Block:
    """Perché non si invia, con il codice per «Andamento» e il motivo per il capo (in italiano)."""
    code: StopCode
    reason: str

    def __post_init__(self) -> None:
        if self.code not in STOP_CODES or not self.reason:
            raise ValueError("una fermata ha un codice noto e un motivo")


def stop(session: Session, app: Application, code: StopCode, reason: str) -> Application:
    """Ferma la candidatura e la passa al capo con il motivo (testo per l'utente, in italiano). Un'azienda preferita
    non è un errore (spec dell'invio §6.6): la candidatura resta `pronta` e aspetta la conferma del capo."""
    if code not in STOP_CODES:
        raise ValueError(f"codice di fermata sconosciuto: {code}")
    status, title = (("pronta", "Candidatura pronta: serve la tua conferma") if code == "azienda_preferita"
                     else ("serve_intervento", "Una candidatura ha bisogno di te"))
    app.status, app.reason, app.updated_at = status, reason, datetime.now(UTC)
    if code == "esito_incerto":  # forse partita: nessun nuovo invio automatico finché non decide il capo (§4.6)
        app.outcome = "incerto"
    session.add(ApplicationEvent(application_id=app.id, kind=status, detail=reason))
    notify(session, app.profile_id, status, title, reason, link=f"/candidature?app={app.id}")
    session.add(app)
    session.commit()
    session.refresh(app)
    return app
