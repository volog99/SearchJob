"""Problemi minori rinviati della Fase 6: versione atomica, importazione dei contatti esistenti, risposte alle
email della rubrica, telefono non valido, proposte di unione scartabili, blocco per tutta la casella."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlmodel import Session, select

from searchjob.companies.exclusions import save_companies
from searchjob.companies.models import CompanyCandidate, CompanyContact
from searchjob.contacts.backfill import import_existing
from searchjob.contacts.ingest import handle_contact_reply, record_sent
from searchjob.contacts.models import Contact, ContactLink
from searchjob.contacts.service import (
    ContactIn,
    blocked_reason,
    merge_proposals,
    set_status,
    upsert_contact,
)
from searchjob.core.config import settings
from searchjob.core.db import engine
from searchjob.jobs.models import Job, JobContact
from searchjob.mail.imap import AlertMessage
from searchjob.models import User
from searchjob.notes.service import VersionConflict, get_note, save
from searchjob.profiles.models import Profile

API = settings.API_V1_STR


def _profile(db: Session, owner: User | None = None) -> Profile:
    owner = owner or db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Minori {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    return p


def test_concurrent_note_saves_conflict(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.notes import service

    p = _profile(db)
    save(db, p.id, "base", 0)
    real_day, raced = service._day, []

    def day_with_race(value: datetime):  # noqa: ANN202 - un altro salvataggio arriva tra controllo e scrittura
        if not raced:
            raced.append(True)
            with Session(engine) as other:
                save(other, p.id, "dalla scheda B", 1)
        return real_day(value)

    monkeypatch.setattr(service, "_day", day_with_race)
    with pytest.raises(VersionConflict):
        save(db, p.id, "dalla scheda A", 1)
    monkeypatch.setattr(service, "_day", real_day)
    assert get_note(db, p.id).content == "dalla scheda B"


def test_existing_contacts_imported_once(db: Session) -> None:
    p = _profile(db)
    fresh = Job(profile_id=p.id, data={"title": "Magazziniere", "company": "Ditta Vecchia"})
    old = Job(profile_id=p.id, data={"title": "Autista", "company": "Ditta Scaduta"})
    db.add_all([fresh, old])
    db.commit()
    db.add_all([JobContact(job_id=fresh.id, kind="email", value="hr@ditta-vecchia.it"),
                JobContact(job_id=fresh.id, kind="person", value="Mario Finto"),
                JobContact(job_id=old.id, kind="email", value="hr@ditta-scaduta.it",
                           found_at=datetime.now(UTC) - timedelta(days=120))])
    [company] = save_companies(db, p, [CompanyCandidate(name="Acme Vecchia", domain="acme-vecchia.it", found_by=["web"])])
    db.add(CompanyContact(company_id=company.id, kind="email", value="info@acme-vecchia.it"))
    db.commit()
    assert import_existing(db) >= 2
    emails = {c.email: c for c in db.exec(select(Contact).where(Contact.profile_id == p.id))}
    assert set(emails) == {"hr@ditta-vecchia.it", "info@acme-vecchia.it"}  # quello scaduto no
    assert emails["hr@ditta-vecchia.it"].name == "Mario Finto" and emails["info@acme-vecchia.it"].expires_at is None
    links = len(db.exec(select(ContactLink)).all())
    import_existing(db)
    assert len(db.exec(select(ContactLink)).all()) == links  # idempotente


def _msg(sender: str, subject: str, text: str) -> AlertMessage:
    return AlertMessage(sender=sender, subject=subject, html="", text=text, date=None)


def test_replies_to_address_book_emails(db: Session) -> None:
    p = _profile(db)
    record_sent(db, p.id, "hr@rubrica-finta.it", "Ciao")
    record_sent(db, p.id, "sel@rubrica-due.it", "Ciao")
    assert handle_contact_reply(db, p, _msg("MAILER-DAEMON@posta.it", "Undelivered Mail",
                                           "failed: hr@rubrica-finta.it")) == "rimbalzo"
    assert handle_contact_reply(db, p, _msg("Selezione <sel@rubrica-due.it>", "Re: Ciao",
                                           "Non contattateci più, grazie.")) == "non_contattare"
    assert handle_contact_reply(db, p, _msg("<altro@sconosciuto.it>", "Re", "non contattatemi")) is None
    by = {c.email: c for c in db.exec(select(Contact).where(Contact.profile_id == p.id))}
    assert by["hr@rubrica-finta.it"].email_bounced and by["sel@rubrica-due.it"].status == "do_not_contact"


def test_invalid_phone_and_duplicate_address(client, superuser_token_headers: dict[str, str], db: Session) -> None:  # noqa: ANN001
    p, h = _profile(db), superuser_token_headers
    url = f"{API}/profiles/{p.id}/address-book"
    only = client.post(url, headers=h, json={"phone": "12345"})
    assert only.status_code == 422 and "Telefono non valido" in only.text
    both = client.post(url, headers=h, json={"email": "x@telefono-finto.it", "phone": "12345"})
    assert both.status_code == 422 and "Telefono non valido" in both.text
    a = client.post(url, headers=h, json={"email": "a@telefono-finto.it"}).json()
    client.post(url, headers=h, json={"email": "b@telefono-finto.it"})
    bad = client.patch(f"{API}/contacts/{a['id']}", headers=h, json={"phone": "12345"})
    assert bad.status_code == 422 and "Telefono non valido" in bad.text
    dup = client.patch(f"{API}/contacts/{a['id']}", headers=h, json={"email": "b@telefono-finto.it"})
    assert dup.status_code == 409 and "già" in dup.text


def test_merge_proposal_can_be_dismissed(client, superuser_token_headers: dict[str, str], db: Session) -> None:  # noqa: ANN001
    p = _profile(db)
    a = upsert_contact(db, p.id, ContactIn(name="Luca Finto", company_name="Acme", email="l1@acme-omonimi.it"), None)
    b = upsert_contact(db, p.id, ContactIn(name="Luca Finto", company_name="Acme", email="l2@acme-omonimi.it"), None)
    assert len(merge_proposals(db, p.id)) == 1
    r = client.post(f"{API}/contacts/merge-dismiss", headers=superuser_token_headers,
                    json={"keep_id": str(a.id), "drop_id": str(b.id)})
    db.expire_all()
    assert r.status_code == 200 and merge_proposals(db, p.id) == []


def test_do_not_contact_applies_to_all_profiles_of_the_mailbox(db: Session) -> None:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    a, b = _profile(db, owner), _profile(db, owner)
    c = upsert_contact(db, a.id, ContactIn(email="stop@gmail.com"), None)
    set_status(db, a, c, "do_not_contact")
    assert blocked_reason(db, b.id, email="stop@gmail.com")  # stessa casella di invio: vale anche qui
