"""Servizio dell'indagine (spec §3, §4.5). Tappa N3: qui solo le firme che route e finestra usano."""

import uuid
from typing import Any

from sqlmodel import Session

from searchjob.inquiry.types import InquiryOut

TASK_KIND = "inquiry.run"  # corsia `interactive`


def start(session: Session, job_id: uuid.UUID, *, include_person: bool = False, refresh: bool = False,
          confirmed: bool = False) -> InquiryOut:
    """Ritorna subito: `in_attesa_conferma` con la stima (conferma del costo accesa e `confirmed` falso: nessuna
    richiesta di rete), `in_corso` con il lavoro avviato, oppure `pronta` dalla cache (soggetti < 30 giorni)."""
    raise NotImplementedError


def latest(session: Session, job_id: uuid.UUID) -> InquiryOut | None:
    """L'ultima indagine dell'annuncio, con avanzamento e fonti (anche `attesa_capo`) mentre il lavoro gira."""
    raise NotImplementedError


def run_inquiry_task(payload: dict[str, Any]) -> dict[str, Any]:
    """Lavoro `inquiry.run`: raccolta (tetto `policy.COLLECT_SECONDS`, più l'attesa del capo), `relevance.apply`,
    sintesi, salvataggio. Mostra `attesa_capo` dalle chiamate a `CollectContext.on_status`. Contatori ed errori in
    variabili locali, assegnati alla fine (regola 10)."""
    raise NotImplementedError
