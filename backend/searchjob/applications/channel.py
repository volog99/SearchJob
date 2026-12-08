"""Canale di una candidatura (spec 2026-12-07 §4.2): il canale indicato dall'annuncio vince.

- Modulo indicato dall'annuncio → `modulo`, salvo i siti «a mano» (`jobs.apply_by_hand`: portali spenti o vietati,
  accesso SSO, ATS che chiedono un account; scelta 3A).
- Email indicata dall'annuncio → `email_annuncio`; se è proprio l'email legata al referente → `email_referente`.
- Nessun canale indicato → il referente, solo con un legame esplicito email↔persona (`JobContact.person_email`).
- Il resto → `a_mano`. Con `auto=True` e l'interruttore spento (`gate.auto_send_enabled`) tutto va `a_mano`."""

from typing import Literal

from sqlmodel import Session

from searchjob import jobs
from searchjob.applications import gate
from searchjob.applications.stops import Block
from searchjob.jobs.models import JobContact, JobPosting

Channel = Literal["modulo", "email_annuncio", "email_referente", "a_mano"]
NO_CHANNEL = "L'annuncio non indica come candidarsi: candidati a mano dal link dell'annuncio"
# dopo I11: «Da solo» spento dal capo durante un giro, o un pezzo nuovo non ancora registrato (§6.3)
SWITCHED_OFF = "Invio automatico spento: la candidatura resta da inviare a mano"


def referent(contacts: list[JobContact]) -> JobContact | None:
    """Il primo referente con l'email legata a lui nel testo dell'annuncio. Dato di terzi: solo in locale."""
    return next((c for c in contacts if c.kind == "person" and c.person_email), None)


def choose_channel(session: Session, posting: JobPosting, contacts: list[JobContact], *, auto: bool) -> Channel:
    """Con `auto=True` e `gate.auto_send_enabled(session)` spento dà sempre `a_mano`: da solo non parte nulla (§6.3).
    I contatti sono dati di terzi: servono solo qui, in locale, e non vanno mai al provider AI."""
    if auto and not gate.auto_send_enabled(session):
        return "a_mano"
    if posting.apply_channel == "form":
        return "modulo" if posting.apply_url and jobs.apply_by_hand(posting.apply_url) is None else "a_mano"
    person = referent(contacts)
    if posting.apply_channel == "email":
        if not posting.apply_email:
            return "a_mano"
        same = person is not None and (person.person_email or "").lower() == posting.apply_email.strip().lower()
        return "email_referente" if same else "email_annuncio"
    if not posting.apply_channel and person is not None:
        return "email_referente"
    return "a_mano"


def by_hand(session: Session, posting: JobPosting, *, auto: bool) -> Block:
    """Perché `a_mano`: codice per «Andamento» e motivo in italiano per il capo."""
    if auto and not gate.auto_send_enabled(session):
        return Block("altro", SWITCHED_OFF)
    if posting.apply_channel == "form" and posting.apply_url and (why := jobs.apply_by_hand(posting.apply_url)):
        return Block("portale_bloccato", why)
    return Block("senza_canale", NO_CHANNEL)
