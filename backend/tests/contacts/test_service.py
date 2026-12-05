"""Rubrica dei contatti (spec Contatti §4–5): modelli, deduplica e unione. Solo dati finti."""

import uuid
from collections.abc import Generator

import pytest
from sqlmodel import Session, select

from searchjob.contacts.models import Contact, ContactEvent, ContactLink
from searchjob.contacts.service import (
    ContactIn,
    LinkIn,
    merge,
    merge_proposals,
    normalize_phone,
    title,
    upsert_contact,
)
from searchjob.models import User
from searchjob.profiles.models import Profile


def _profile(db: Session, name: str = "Rubrica") -> Profile:
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"{name} {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    return p


@pytest.fixture
def profile(db: Session) -> Generator[Profile]:
    yield _profile(db)


def test_phone_normalized() -> None:
    assert normalize_phone("333 123 4567") == "+393331234567"
    assert normalize_phone("+39 035 123456") == "+39035123456"
    assert normalize_phone("non è un numero") is None


def test_same_email_or_phone_is_same_contact(db: Session, profile: Profile) -> None:
    a = upsert_contact(db, profile.id, ContactIn(email="Hr@Ditta-Finta.it"), LinkIn(origin="manuale"))
    b = upsert_contact(db, profile.id, ContactIn(email="hr@ditta-finta.it", name="Mario Finto"), LinkIn(origin="annuncio"))
    assert a.id == b.id and b.name == "Mario Finto" and b.email == "hr@ditta-finta.it"
    c = upsert_contact(db, profile.id, ContactIn(phone="333 123 4567"), None)
    d = upsert_contact(db, profile.id, ContactIn(phone="+393331234567", role="HR"), None)
    assert c.id == d.id and d.role == "HR"
    links = db.exec(select(ContactLink).where(ContactLink.contact_id == a.id)).all()
    assert {link.origin for link in links} == {"manuale", "annuncio"}


def test_full_fields_not_overwritten(db: Session, profile: Profile) -> None:
    upsert_contact(db, profile.id, ContactIn(email="x@ditta-finta.it", name="Mario Finto"), None)
    again = upsert_contact(db, profile.id, ContactIn(email="x@ditta-finta.it", name="Altro Nome"), None)
    assert again.name == "Mario Finto"


def test_no_dedup_across_profiles(db: Session, profile: Profile) -> None:
    other = _profile(db, "Altro")
    a = upsert_contact(db, profile.id, ContactIn(email="hr@ditta-finta.it"), None)
    b = upsert_contact(db, other.id, ContactIn(email="hr@ditta-finta.it"), None)
    assert a.id != b.id


def test_merge_proposal_never_automatic(db: Session, profile: Profile) -> None:
    a = upsert_contact(db, profile.id, ContactIn(name="Mario Finto", company_name="Ditta Finta Srl",
                                                 email="mario@ditta-finta.it"), None)
    b = upsert_contact(db, profile.id, ContactIn(name="mario  finto", company_name="Ditta Finta S.r.l.",
                                                 phone="333 765 4321"), None)
    assert a.id != b.id
    [(x, y)] = merge_proposals(db, profile.id)
    assert {x.id, y.id} == {a.id, b.id}
    db.add(ContactEvent(contact_id=b.id, kind="chiamata", summary="Richiamare"))
    db.commit()
    kept = merge(db, a, b)
    assert kept.phone == "+393337654321" and db.get(Contact, b.id) is None
    assert db.exec(select(ContactEvent).where(ContactEvent.contact_id == a.id)).one().summary == "Richiamare"
    assert merge_proposals(db, profile.id) == []


def test_merge_keeps_bounced_address_and_discarded_proposals(db: Session, profile: Profile) -> None:
    keep = upsert_contact(db, profile.id, ContactIn(phone="333 111 2233"), None)
    drop = upsert_contact(db, profile.id, ContactIn(email="rimbalza@ditta-finta.it"), None)
    other = str(uuid.uuid4())
    drop.email_bounced, drop.not_same_as = True, [other]
    db.add(drop)
    db.commit()
    kept = merge(db, keep, drop)
    assert kept.email == "rimbalza@ditta-finta.it" and kept.email_bounced
    assert kept.not_same_as == [other]


def test_phone_only_contact_title(db: Session, profile: Profile) -> None:
    c = upsert_contact(db, profile.id, ContactIn(phone="035 123456"), None)
    assert title(c) == "+39035123456"
    assert title(upsert_contact(db, profile.id, ContactIn(email="info@ditta-finta.it"), None)) == "info@ditta-finta.it"


def test_email_or_phone_required(db: Session, profile: Profile) -> None:
    with pytest.raises(ValueError):
        upsert_contact(db, profile.id, ContactIn(name="Solo Nome"), None)
