"""Correzioni della revisione finale (Fase 6): contatti lavorati non scadono, unione senza perdite, blocco
esteso all'azienda anche senza scheda azienda, conferme automatiche non entrano in rubrica."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlmodel import Session, select

from searchjob.companies.exclusions import excluded, save_companies
from searchjob.companies.models import CompanyBlock, CompanyCandidate
from searchjob.contacts.cleanup import cleanup
from searchjob.contacts.models import Contact
from searchjob.contacts.service import (
    ContactIn,
    LinkIn,
    blocked_reason,
    merge,
    set_status,
    upsert_contact,
)
from searchjob.core.config import settings
from searchjob.models import User
from searchjob.notes.models import NoteLink
from searchjob.notes.service import link, save
from searchjob.profiles.models import Profile

API = settings.API_V1_STR


def _profile(db: Session) -> Profile:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Rev {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    return p


def _job_contact(db: Session, p: Profile) -> Contact:
    c = upsert_contact(db, p.id, ContactIn(email=f"hr{uuid.uuid4().hex[:12]}@acme-finta.it"), LinkIn(origin="annuncio"))
    c.expires_at = datetime.now(UTC) + timedelta(days=90)
    db.add(c)
    db.commit()
    return c


def test_worked_contacts_never_expire(client, superuser_token_headers: dict[str, str], db: Session) -> None:  # noqa: ANN001
    p, h = _profile(db), superuser_token_headers
    actions = {
        "patch": lambda c: client.patch(f"{API}/contacts/{c.id}", headers=h, json={"notes": "Gentile al telefono"}),
        "call": lambda c: client.post(f"{API}/contacts/{c.id}/call", headers=h, json={"esito": "Richiamare"}),
        "reminder": lambda c: client.post(f"{API}/contacts/{c.id}/reminders", headers=h,
                                          json={"due_at": "2027-03-01T09:00:00Z", "text": "Sentire"}),
    }
    ids = {}
    for name, act in actions.items():
        c = _job_contact(db, p)
        assert act(c).status_code == 200, name
        ids[name] = c.id
    cleanup(db, datetime.now(UTC) + timedelta(days=200))
    db.expire_all()
    assert all(db.get(Contact, i) is not None for i in ids.values()), ids


def test_merge_keeps_both_addresses_block_and_note_links(db: Session) -> None:
    p = _profile(db)
    a = upsert_contact(db, p.id, ContactIn(name="Mario Finto", company_name="Acme", email="m.finto@gmail.com"), None)
    b = upsert_contact(db, p.id, ContactIn(name="Mario Finto", company_name="Acme", email="mario@acme-finta.it"), None)
    set_status(db, p, b, "do_not_contact")
    note = save(db, p.id, "Mario: non disturbare", 0)
    row = link(db, note, "contact", b.id, "non disturbare", 7)
    kept = merge(db, a, b)
    assert blocked_reason(db, p.id, email="mario@acme-finta.it")  # il recapito unito resta bloccato
    again = upsert_contact(db, p.id, ContactIn(email="mario@acme-finta.it"), None)
    assert again.id == kept.id  # niente contatto nuovo per il recapito unito
    db.refresh(row)
    assert db.get(NoteLink, row.id).target_id == kept.id


def test_block_without_company_record_extends_to_company(db: Session) -> None:
    p = _profile(db)
    c = upsert_contact(db, p.id, ContactIn(email="hr@acme-blocco.it", company_name="Acme Blocco Srl"), None)
    set_status(db, p, c, "do_not_contact")
    set_status(db, p, c, "do_not_contact")  # ripetuto: nessun blocco doppio
    [company] = save_companies(db, p, [CompanyCandidate(name="Acme Blocco", domain="acme-blocco.it", found_by=["web"])])
    assert excluded(db, p, company) is not None
    assert blocked_reason(db, p.id, email="info@acme-blocco.it")
    assert len(db.exec(select(CompanyBlock).where(CompanyBlock.profile_id == p.id)).all()) == 1
    set_status(db, p, c, "normal")  # «Riattiva» toglie anche il blocco dell'azienda
    assert excluded(db, p, company) is None and blocked_reason(db, p.id, email="hr@acme-blocco.it") is None


def test_free_mail_block_does_not_block_the_provider(db: Session) -> None:
    p = _profile(db)
    c = upsert_contact(db, p.id, ContactIn(email="pizzeria@gmail.com"), None)
    set_status(db, p, c, "do_not_contact")
    assert blocked_reason(db, p.id, email="altro@gmail.com") is None
