"""Azioni rapide della rubrica (spec Contatti §7–8): bozza del Copywriter, invio, chiamata.

All'AI non vanno mai nome, email o telefono del contatto: solo azienda, ruolo e annuncio (e la scheda,
pseudonimizzata da `run_role`). Il saluto con il nome si aggiunge qui, in locale."""

from typing import Any

from sqlmodel import Session, select

from searchjob.contacts.models import Contact, ContactEvent, ContactLink
from searchjob.contacts.service import contact_blocked, contact_known, keep
from searchjob.core.errors import described
from searchjob.privacy import sanitize_external


class ActionError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def _job_title(session: Session, contact: Contact) -> str | None:
    from searchjob.jobs.models import Job

    link = session.exec(select(ContactLink).where(ContactLink.contact_id == contact.id,
                                                  ContactLink.job_id != None)).first()  # noqa: E711
    job = session.get(Job, link.job_id) if link and link.job_id else None
    return (job.data or {}).get("title") if job else None


def external(text: str | None) -> str | None:
    """Ruolo e azienda di un contatto possono venire da un file di terzi: ripuliti prima di andare all'AI."""
    return sanitize_external(text)[0] if text else text


def draft_email(session: Session, profile: Any, contact: Contact, motivo: str) -> str:
    from searchjob.profiles import Sheet

    sheet = Sheet.model_validate(profile.sheet or {})
    payload = {"compito": "email_contatto", "azienda": external(contact.company_name),
               "ruolo": external(contact.role),
               "annuncio": _job_title(session, contact), "motivo": (motivo or "")[:500],
               "profilo": {"basics": sheet.basics.model_dump(exclude_none=True)}}
    return faithful_draft(session, profile, contact, payload, "contatto", "Email della rubrica")


def faithful_draft(session: Session, profile: Any, contact: Contact, payload: dict[str, Any], skill: str, what: str) -> str:
    """Bozza del Copywriter che supera la verifica di fedeltà; il saluto con il nome si aggiunge in locale."""
    from searchjob.ai.runner import run_role
    from searchjob.cv import check_fidelity
    from searchjob.profiles import Sheet

    sheet = Sheet.model_validate(profile.sheet or {})
    result = run_role("copywriter", payload, profile_id=profile.id, session=session, skills=[skill],
                      known_extra=contact_known(contact.name, contact.email, contact.phone, contact.linkedin_url))
    body = "\n\n".join(p.strip() for p in result.get("paragraphs", []) if p.strip())
    if not body or (violations := check_fidelity(sheet, body)):
        if body:
            from searchjob.agent_errors import service as agent_errors

            agent_errors.record(session, "copywriter", "bozza_non_fedele",
                                f"{what}: " + agent_errors.describe(violations), profile_id=profile.id)
        raise ActionError(422, "La bozza non è fedele alla tua scheda: scrivi il testo a mano")
    greeting = f"Gentile {contact.name}," if contact.name else "Buongiorno,"
    return f"{greeting}\n\n{body}"


def send_email(session: Session, profile: Any, contact: Contact, subject: str, body: str) -> ContactEvent:
    from searchjob.applications import mailer as mailer_mod
    from searchjob.applications.accounts import pick_account
    from searchjob.core.vault import VaultLocked, vault

    if reason := contact_blocked(session, profile.id, contact):
        raise ActionError(409, reason)
    if not contact.email:
        raise ActionError(409, "Questo contatto non ha un'email")
    if not body.strip():
        raise ActionError(422, "Scrivi il testo dell'email")
    account = pick_account(session, profile)
    try:
        password = vault.get_secret(f"smtp:{account.address}") if account else None
    except VaultLocked:
        raise ActionError(409, "Sblocca la cassaforte per inviare") from None
    if account is None or not password:
        raise ActionError(409, "Configura l'account email in Impostazioni")
    try:
        mailer_mod.mailer.send(account, password, contact.email, subject.strip() or "Candidatura", body, [])
    except Exception as exc:  # noqa: BLE001 - errore SMTP: si può riprovare
        raise ActionError(502, described("Invio non riuscito", exc)) from None
    keep(session, contact)
    event = ContactEvent(contact_id=contact.id, kind="email_inviata", summary=(subject or "")[:1000])
    session.add(event)
    session.commit()
    session.refresh(event)
    return event


def log_call(session: Session, contact: Contact, esito: str) -> ContactEvent:
    keep(session, contact)
    event = ContactEvent(contact_id=contact.id, kind="chiamata", summary=(esito or "").strip()[:1000] or None)
    session.add(event)
    session.commit()
    session.refresh(event)
    return event
