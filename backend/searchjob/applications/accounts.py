"""Quale casella email usa un profilo: quella dei suoi contatti, altrimenti la prima dell'utente."""

from typing import Any

from sqlmodel import Session, select

from searchjob.applications.models import MailAccount
from searchjob.profiles.contacts import effective_contacts


def pick_account(session: Session, profile: Any) -> MailAccount | None:
    """Solo le caselle del proprietario del profilo: mai quella di un altro familiare."""
    accounts = session.exec(select(MailAccount).where(MailAccount.owner_id == profile.owner_id)).all()
    preferred = (effective_contacts(profile).email or "").lower()
    return next((a for a in accounts if a.address.lower() == preferred), accounts[0] if accounts else None)
