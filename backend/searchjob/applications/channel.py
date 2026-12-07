"""Canale di una candidatura (spec 2026-12-07 §4.2): il canale indicato dall'annuncio vince.

Contratto (tappa C0): la logica arriva in I3, che controlla anche `gate.auto_send_enabled`. Fino ad allora ogni
annuncio va «a mano»: nessun modulo e nessuna email partono da soli."""

from typing import Literal

from sqlmodel import Session

from searchjob.jobs.models import JobContact, JobPosting

Channel = Literal["modulo", "email_annuncio", "email_referente", "a_mano"]


def choose_channel(session: Session, posting: JobPosting, contacts: list[JobContact], *,  # noqa: ARG001 - C0
                   auto: bool) -> Channel:  # noqa: ARG001 - firma del contratto C0
    """Con `auto=True` e `gate.auto_send_enabled(session)` spento non dà mai `modulo` né `email_referente` (§6.3).
    I contatti sono dati di terzi: servono solo qui, in locale, e non vanno mai al provider AI."""
    return "a_mano"
