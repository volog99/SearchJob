"""Rubrica dei contatti (spec Contatti §7): elenco con filtri, scheda, inserimento a mano, unione."""

import re
import uuid
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session, col, func, select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.applications.models import Application
from searchjob.contacts import cleanup as _cleanup  # noqa: F401  (registra la pulizia giornaliera)
from searchjob.contacts.models import (
    Contact,
    ContactEvent,
    ContactLink,
    ContactReminder,
)
from searchjob.contacts.service import (
    FIELDS,
    LINKEDIN,
    ContactIn,
    LinkIn,
    contact_blocked,
    dismiss_merge,
    find,
    is_valid,
    keep,
    merge,
    merge_proposals,
    normalize_phone,
    set_status,
    title,
    upsert_contact,
)
from searchjob.jobs.models import Job
from searchjob.models import Message
from searchjob.profiles.models import Profile, get_owned_profile

router = APIRouter(tags=["contacts"])
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
CRM_FIELDS = ("tie_strength", "recontact_weeks")
Filter = Literal["candidato", "risposta", "solo_annuncio", "non_contattare", "promemoria"]


class ContactRow(BaseModel):
    id: uuid.UUID
    title: str
    name: str | None
    role: str | None
    company_name: str | None
    email: str | None
    phone: str | None
    status: str
    email_bounced: bool
    last_contact: datetime | None
    expires_at: datetime | None
    next_reminder: datetime | None = None  # promemoria aperto più vicino
    tie_strength: int | None = None
    origin: str = "manuale"  # «linkedin»: dalla rete importata, nascosto di serie (segno «Rete LinkedIn»)


class ContactLinkOut(BaseModel):
    origin: str
    source_url: str | None
    found_at: datetime
    job_id: uuid.UUID | None
    job_title: str | None
    application_id: uuid.UUID | None
    application_status: str | None
    company_id: uuid.UUID | None


class ContactDetail(BaseModel):
    contact: Contact
    title: str
    links: list[ContactLinkOut]
    events: list[ContactEvent]
    reminders: list[ContactReminder]
    blocked_reason: str | None


class ContactPatch(BaseModel):
    name: str | None = None
    role: str | None = None
    company_name: str | None = None
    email: str | None = None
    phone: str | None = None
    linkedin_url: str | None = None
    notes: str | None = None
    status: Literal["normal", "do_not_contact"] | None = None
    tie_strength: int | None = Field(default=None, ge=1, le=3)  # CRM: vuoto = non indicato
    recontact_weeks: int | None = Field(default=None, ge=1, le=104)


class ContactMergeIn(BaseModel):
    keep_id: uuid.UUID
    drop_id: uuid.UUID


def owned_contact(session: Session, user: CurrentUser, contact_id: uuid.UUID) -> tuple[Contact, Profile]:
    contact = session.get(Contact, contact_id)
    if contact is None:
        raise HTTPException(404, "Contatto non trovato")
    try:
        profile = get_owned_profile(session, user, contact.profile_id)
    except HTTPException:
        raise HTTPException(404, "Contatto non trovato") from None
    return contact, profile


def _check_email(value: str | None) -> None:
    if value and not _EMAIL.match(value.strip()):
        raise HTTPException(422, "Email non valida")


def _check_phone(value: str | None) -> None:
    if value and value.strip() and normalize_phone(value) is None:
        raise HTTPException(422, "Telefono non valido: scrivi il numero con il prefisso (es. 333 1234567)")


def _sets(session: Session, ids: list[uuid.UUID]) -> dict[str, set[uuid.UUID]]:
    links = session.exec(select(ContactLink).where(col(ContactLink.contact_id).in_(ids))).all()
    job_ids = {link.job_id for link in links if link.job_id}
    applied_jobs = set(session.exec(select(Application.job_id).where(col(Application.job_id).in_(job_ids)))) \
        if job_ids else set()
    candidato = {link.contact_id for link in links if link.application_id or link.job_id in applied_jobs}
    risposta = set(session.exec(select(ContactEvent.contact_id).where(col(ContactEvent.contact_id).in_(ids),
                                                                      ContactEvent.kind == "email_ricevuta")))
    promemoria = set(session.exec(select(ContactReminder.contact_id).where(
        col(ContactReminder.contact_id).in_(ids), ContactReminder.done == False)))  # noqa: E712
    origins: dict[uuid.UUID, set[str]] = {}
    for link in links:
        origins.setdefault(link.contact_id, set()).add(link.origin)
    solo = {i for i, o in origins.items() if o == {"annuncio"}} - candidato - risposta
    return {"candidato": candidato, "risposta": risposta, "promemoria": promemoria, "solo_annuncio": solo}


@router.get("/profiles/{profile_id}/address-book", response_model=list[ContactRow])
def list_contacts(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser, q: str | None = None,
                  filter: Filter | None = None, rete_linkedin: bool = False) -> list[ContactRow]:  # noqa: A002
    """Di serie senza la rete LinkedIn importata (scelta 2b): si vede solo con `rete_linkedin`."""
    profile = get_owned_profile(session, user, profile_id)
    query = select(Contact).where(Contact.profile_id == profile.id)
    if not rete_linkedin:
        query = query.where(Contact.origin != LINKEDIN)
    contacts = list(session.exec(query))
    if q:
        words = q.lower().split()
        contacts = [c for c in contacts if all(w in " ".join(str(getattr(c, f) or "") for f in
                                                              ("name", "role", "company_name", "email", "phone")).lower()
                                               for w in words)]
    ids = [c.id for c in contacts]
    if filter == "non_contattare":
        contacts = [c for c in contacts if c.status == "do_not_contact"]
    elif filter and ids:
        chosen = _sets(session, ids)[filter]
        contacts = [c for c in contacts if c.id in chosen]
    rows_last = session.exec(select(ContactEvent.contact_id, func.max(ContactEvent.at))
                             .where(col(ContactEvent.contact_id).in_([c.id for c in contacts]))
                             .group_by(col(ContactEvent.contact_id))).all() if contacts else []
    last = {row[0]: row[1] for row in rows_last}  # Row non è una coppia per dict()
    rows_next = session.exec(select(ContactReminder.contact_id, func.min(ContactReminder.due_at))
                             .where(col(ContactReminder.contact_id).in_([c.id for c in contacts]),
                                    ContactReminder.done == False)  # noqa: E712
                             .group_by(col(ContactReminder.contact_id))).all() if contacts else []
    nxt = {row[0]: row[1] for row in rows_next}
    rows = [ContactRow(id=c.id, title=title(c), name=c.name, role=c.role, company_name=c.company_name, email=c.email,
                       phone=c.phone, status=c.status, email_bounced=c.email_bounced, last_contact=last.get(c.id),
                       expires_at=c.expires_at, next_reminder=nxt.get(c.id), tie_strength=c.tie_strength,
                       origin=c.origin)
            for c in contacts]
    return sorted(rows, key=lambda r: r.title.lower())


@router.get("/contacts/{contact_id}", response_model=ContactDetail)
def read_contact(contact_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> ContactDetail:
    contact, profile = owned_contact(session, user, contact_id)
    links = []
    for link in session.exec(select(ContactLink).where(ContactLink.contact_id == contact.id)
                             .order_by(col(ContactLink.found_at))):
        job = session.get(Job, link.job_id) if link.job_id else None
        app = session.get(Application, link.application_id) if link.application_id else (
            session.exec(select(Application).where(Application.job_id == link.job_id)).first() if link.job_id else None)
        links.append(ContactLinkOut(origin=link.origin, source_url=link.source_url, found_at=link.found_at,
                                    job_id=link.job_id, job_title=(job.data or {}).get("title") if job else None,
                                    application_id=app.id if app else None,
                                    application_status=app.status if app else None, company_id=link.company_id))
    events = list(session.exec(select(ContactEvent).where(ContactEvent.contact_id == contact.id)
                               .order_by(col(ContactEvent.at).desc())))
    reminders = list(session.exec(select(ContactReminder).where(ContactReminder.contact_id == contact.id)
                                  .order_by(col(ContactReminder.due_at))))
    return ContactDetail(contact=contact, title=title(contact), links=links, events=events, reminders=reminders,
                         blocked_reason=contact_blocked(session, profile.id, contact))


@router.post("/profiles/{profile_id}/address-book", response_model=Contact)
def create_contact(profile_id: uuid.UUID, body: ContactIn, session: SessionDep, user: CurrentUser) -> Contact:
    profile = get_owned_profile(session, user, profile_id)
    _check_email(body.email)
    _check_phone(body.phone)
    try:
        contact = upsert_contact(session, profile.id, body, LinkIn(origin="manuale"))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    contact.expires_at = None  # inserito a mano: resta finché l'utente non lo cancella
    session.add(contact)
    session.commit()
    session.refresh(contact)
    return contact


@router.patch("/contacts/{contact_id}", response_model=Contact)
def update_contact(contact_id: uuid.UUID, body: ContactPatch, session: SessionDep, user: CurrentUser) -> Contact:
    contact, profile = owned_contact(session, user, contact_id)
    values = body.model_dump(exclude_unset=True)
    status = values.pop("status", None)
    for key in CRM_FIELDS:  # anche None: l'utente toglie il valore
        if key in values:
            setattr(contact, key, values.pop(key))
    _check_email(values.get("email"))
    _check_phone(values.get("phone"))
    if "phone" in values and values["phone"]:
        values["phone"] = normalize_phone(values["phone"])
    if "email" in values and values["email"]:
        values["email"] = values["email"].strip().lower()
    other = find(session, contact.profile_id, values.get("email") or None, values.get("phone") or None)
    if other is not None and other.id != contact.id:
        raise HTTPException(409, f"Email o telefono già usati da «{title(other)}»: unisci i due contatti")
    after = {f: values[f] if f in values else getattr(contact, f) for f in (*FIELDS,)}
    if not is_valid(after, contact.origin):
        raise HTTPException(422, "Serve il profilo LinkedIn, o nome e azienda" if contact.origin == LINKEDIN
                            else "Serve almeno un'email o un telefono")
    for key, value in values.items():
        if key in FIELDS:
            setattr(contact, key, (value.strip() if isinstance(value, str) else value) or None)
    contact.updated_at = datetime.now(UTC)
    contact.expires_at = None  # modificato dall'utente: non scade più
    session.add(contact)
    session.commit()
    if status:
        set_status(session, profile, contact, status)
    session.refresh(contact)
    return contact


@router.delete("/contacts/{contact_id}", response_model=Message)
def delete_contact(contact_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Message:
    contact, _ = owned_contact(session, user, contact_id)
    session.delete(contact)
    session.commit()
    return Message(message="Contatto eliminato")


class NetworkSize(BaseModel):
    count: int


@router.get("/profiles/{profile_id}/address-book/linkedin", response_model=NetworkSize)
def linkedin_network_size(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> NetworkSize:
    """Quanti contatti ha la rete LinkedIn nascosta: per lo stato vuoto e l'interruttore della rubrica."""
    from searchjob.contacts.linkedin_import import network_size

    profile = get_owned_profile(session, user, profile_id)
    return NetworkSize(count=network_size(session, profile.id))


@router.delete("/profiles/{profile_id}/address-book/linkedin", response_model=Message)
def remove_linkedin_network(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Message:
    """«Rimuovi la rete LinkedIn»: via in blocco i contatti importati da Connections.csv."""
    from searchjob.contacts.linkedin_import import remove_network

    profile = get_owned_profile(session, user, profile_id)
    removed = remove_network(session, profile.id)
    return Message(message=f"Rete LinkedIn rimossa: {removed} contatti" if removed
                   else "Nessun contatto della rete LinkedIn da rimuovere")


@router.get("/profiles/{profile_id}/address-book/merge-proposals", response_model=list[list[ContactRow]])
def list_merge_proposals(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[list[ContactRow]]:
    profile = get_owned_profile(session, user, profile_id)

    def row(c: Contact) -> ContactRow:
        return ContactRow(id=c.id, title=title(c), name=c.name, role=c.role, company_name=c.company_name,
                          email=c.email, phone=c.phone, status=c.status, email_bounced=c.email_bounced,
                          last_contact=None, expires_at=c.expires_at, origin=c.origin)

    return [[row(a), row(b)] for a, b in merge_proposals(session, profile.id)]


@router.post("/contacts/merge", response_model=Contact)
def merge_contacts(body: ContactMergeIn, session: SessionDep, user: CurrentUser) -> Contact:
    keep, _ = owned_contact(session, user, body.keep_id)
    drop, _ = owned_contact(session, user, body.drop_id)
    if keep.id == drop.id or keep.profile_id != drop.profile_id:
        raise HTTPException(422, "Si uniscono solo due contatti diversi dello stesso profilo")
    return merge(session, keep, drop)


class ContactDraftIn(BaseModel):
    motivo: str = ""


class ContactDraftOut(BaseModel):
    text: str


class ContactEmailIn(BaseModel):
    subject: str = ""
    body: str


class ContactCallIn(BaseModel):
    esito: str = ""


class ContactReminderIn(BaseModel):
    due_at: datetime
    text: str = ""


class ContactReminderPatch(BaseModel):
    due_at: datetime | None = None
    text: str | None = None
    done: bool | None = None


def _action(fn, *args):  # noqa: ANN001, ANN202
    from searchjob.contacts.actions import ActionError

    try:
        return fn(*args)
    except ActionError as exc:
        raise HTTPException(exc.status, str(exc)) from None


@router.post("/contacts/{contact_id}/draft", response_model=ContactDraftOut)
def draft_contact_email(contact_id: uuid.UUID, body: ContactDraftIn, session: SessionDep,
                        user: CurrentUser) -> ContactDraftOut:
    from searchjob.ai.runner import AllModelsFailed
    from searchjob.contacts.actions import draft_email

    contact, profile = owned_contact(session, user, contact_id)
    try:
        return ContactDraftOut(text=_action(draft_email, session, profile, contact, body.motivo))
    except AllModelsFailed:
        raise HTTPException(502, "AI non disponibile: scrivi il testo a mano") from None


@router.post("/contacts/{contact_id}/email", response_model=ContactEvent)
def send_contact_email(contact_id: uuid.UUID, body: ContactEmailIn, session: SessionDep,
                       user: CurrentUser) -> ContactEvent:
    from searchjob.contacts.actions import send_email

    contact, profile = owned_contact(session, user, contact_id)
    return _action(send_email, session, profile, contact, body.subject, body.body)


@router.post("/contacts/{contact_id}/call", response_model=ContactEvent)
def log_contact_call(contact_id: uuid.UUID, body: ContactCallIn, session: SessionDep, user: CurrentUser) -> ContactEvent:
    from searchjob.contacts.actions import log_call

    contact, _ = owned_contact(session, user, contact_id)
    return log_call(session, contact, body.esito)


@router.post("/contacts/{contact_id}/reminders", response_model=ContactReminder)
def add_reminder(contact_id: uuid.UUID, body: ContactReminderIn, session: SessionDep,
                 user: CurrentUser) -> ContactReminder:
    contact, _ = owned_contact(session, user, contact_id)
    keep(session, contact)
    row = ContactReminder(contact_id=contact.id, due_at=body.due_at, text=body.text.strip()[:500])
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def _owned_reminder(session: Session, user: CurrentUser, reminder_id: uuid.UUID) -> ContactReminder:
    row = session.get(ContactReminder, reminder_id)
    if row is None:
        raise HTTPException(404, "Promemoria non trovato")
    owned_contact(session, user, row.contact_id)
    return row


@router.patch("/reminders/{reminder_id}", response_model=ContactReminder)
def update_reminder(reminder_id: uuid.UUID, body: ContactReminderPatch, session: SessionDep,
                    user: CurrentUser) -> ContactReminder:
    row = _owned_reminder(session, user, reminder_id)
    for key, value in body.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(row, key, value)
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


@router.delete("/reminders/{reminder_id}", response_model=Message)
def delete_reminder(reminder_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Message:
    session.delete(_owned_reminder(session, user, reminder_id))
    session.commit()
    return Message(message="Promemoria eliminato")


@router.post("/contacts/merge-dismiss", response_model=Message)
def dismiss_merge_proposal(body: ContactMergeIn, session: SessionDep, user: CurrentUser) -> Message:
    a, _ = owned_contact(session, user, body.keep_id)
    b, _ = owned_contact(session, user, body.drop_id)
    dismiss_merge(session, a, b)
    return Message(message="Proposta scartata")
