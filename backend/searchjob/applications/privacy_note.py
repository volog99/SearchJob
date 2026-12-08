"""Riga dell'informativa privacy in fondo all'email del primo contatto (spec dell'invio automatico §6.4, scelta 4A).

Nel CV nessuna formula di consenso. Il testo di serie è «da confermare»: le fonti sono secondarie (ricerca
`docs/riuso/2026-12-07-ricerca-invio-automatico.md`, riga «Italia, GDPR») e il testo di legge va verificato. Il link
all'informativa breve non c'è; il testo si cambia in Impostazioni › Candidature. Per ora vale solo per
«Da solo»: le email del capo restano come prima."""

from typing import Literal
from uuid import UUID

from sqlmodel import Session, col, select

from searchjob.contacts.models import Contact, ContactEvent
from searchjob.settings.service import get_settings

STATUS: Literal["da_confermare", "confermata"] = "da_confermare"
PREFIX = "Trattamento dei dati:"
LINE = ("Trattamento dei dati: CV inviato di mia iniziativa; il consenso non è necessario (art. 111-bis del Codice "
        "privacy) e l'informativa dell'art. 13 GDPR va fornita al primo contatto utile.")


def first_contact(session: Session, profile_id: UUID, address: str) -> bool:
    """Vero se a questo indirizzo il profilo non ha mai scritto (storico della rubrica)."""
    written = session.exec(select(ContactEvent.id).join(Contact, col(Contact.id) == col(ContactEvent.contact_id))
                           .where(Contact.profile_id == profile_id, Contact.email == (address or "").strip().lower(),
                                  ContactEvent.kind == "email_inviata")).first()
    return written is None


def line(session: Session) -> str:
    """La riga da aggiungere: il testo scritto dal capo in Impostazioni, su una riga sola; vuoto = testo di serie."""
    text = " ".join((get_settings(session).privacy_note or "").split())
    if not text:
        return LINE
    return text if text.startswith(PREFIX) else f"{PREFIX} {text}"


def with_note(session: Session, profile_id: UUID, address: str, body: str) -> str:
    """Il testo con la riga dell'informativa in fondo, solo al primo contatto."""
    return f"{body}\n\n{line(session)}" if first_contact(session, profile_id, address) else body


def split_note(body: str, current: str = LINE) -> tuple[str, str]:
    """Il testo e la riga dell'informativa in coda (vuota se manca): la riga non è un fatto della lettera. Vale
    solo la riga esatta, quella di oggi o quella di serie: mai una frase solo somigliante."""
    text = body.rstrip()
    for known in (current, LINE):
        if text.endswith(known):
            rest = text[: -len(known)].rstrip()
            return rest, text[len(rest):]
    return body, ""
