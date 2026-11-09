"""«Da contattare a mano» (spec Candidature spontanee §3): aziende con solo modulo o telefono, email
rimbalzate, moduli con CAPTCHA. L'utente segna l'esito."""

import uuid
from datetime import UTC, datetime
from typing import Any, Literal

from sqlmodel import Session, select

from searchjob.companies.exclusions import block
from searchjob.companies.models import Company, Outreach

Outcome = Literal["contattata", "non_interessata", "da_richiamare", "non_contattare"]


def manual_items(session: Session, profile: Any) -> list[Outreach]:
    return list(session.exec(select(Outreach).where(Outreach.profile_id == profile.id, Outreach.status == "manual")))


def manual_done(session: Session, profile: Any, outreach_id: uuid.UUID, outcome: Outcome,
                now: datetime | None = None) -> Outreach:
    item = session.get(Outreach, outreach_id)
    if item is None or item.profile_id != profile.id:
        raise LookupError("Contatto non trovato")
    now = now or datetime.now(UTC)
    item.outcome = outcome
    if outcome == "da_richiamare":
        pass  # resta nella coda manuale
    elif outcome == "contattata":
        item.status, item.sent_at = "sent", now  # vale la regola dei 6 mesi
    else:
        item.status, item.sent_at = "closed", now
        if outcome == "non_contattare" and (company := session.get(Company, item.company_id)):
            block(session, profile, company, "do_not_contact")
    session.add(item)
    session.commit()
    session.refresh(item)
    return item
