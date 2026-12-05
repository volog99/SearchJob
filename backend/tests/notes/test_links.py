"""Collegamenti degli appunti (spec Appunti §5): stato ok/modificato/rimosso, destinazioni cancellate."""

import uuid
from datetime import UTC, datetime

from sqlmodel import Session, select

from searchjob.applications.models import Application
from searchjob.contacts.cleanup import cleanup, forget_job
from searchjob.contacts.models import Contact
from searchjob.contacts.service import ContactIn, LinkIn, upsert_contact
from searchjob.core.config import settings
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.notes.models import NoteLink
from searchjob.notes.service import (
    drop_orphans,
    get_note,
    link,
    links_for,
    save,
    targets,
)
from searchjob.profiles.models import Profile

API = settings.API_V1_STR
TEXT = "Mario della Ditta Finta: richiamare lunedì per il colloquio.\n- [ ] preparare il CV"


def _profile(db: Session) -> Profile:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Link {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    return p


def _setup(db: Session) -> tuple[Profile, Contact, NoteLink]:
    p = _profile(db)
    contact = upsert_contact(db, p.id, ContactIn(name="Mario Finto", email=f"m{uuid.uuid4().hex[:12]}@ditta-finta.it"),
                             LinkIn(origin="manuale"))
    note = save(db, p.id, TEXT, 0)
    snippet = "richiamare lunedì per il colloquio"
    row = link(db, note, "contact", contact.id, snippet, TEXT.index(snippet))
    return p, contact, row


def test_link_visible_from_contact_with_status(db: Session) -> None:
    p, contact, _ = _setup(db)
    [view] = links_for(db, p.id, "contact", contact.id)
    assert view.status == "ok" and view.snippet == "richiamare lunedì per il colloquio"
    note = get_note(db, p.id)
    save(db, p.id, TEXT.replace("richiamare lunedì", "richiamare martedì"), note.version)
    assert links_for(db, p.id, "contact", contact.id)[0].status == "modificato"
    note = get_note(db, p.id)
    save(db, p.id, "- [ ] preparare il CV", note.version)
    assert links_for(db, p.id, "contact", contact.id)[0].status == "rimosso"


def test_deleted_contact_drops_link_keeps_text(db: Session) -> None:
    p, contact, row = _setup(db)
    db.delete(contact)
    db.commit()
    assert links_for(db, p.id, "contact", contact.id) == []
    assert drop_orphans(db) >= 1 and db.get(NoteLink, row.id) is None
    assert get_note(db, p.id).content == TEXT


def test_job_discard_and_expired_contact_drop_links(db: Session) -> None:
    p = _profile(db)
    job = Job(profile_id=p.id, raw_text="Referente: Luca Finto, luca@ditta-finta.it", data={"title": "Autista"})
    db.add(job)
    db.commit()
    from searchjob.jobs.contacts import save_contacts

    save_contacts(db, job)
    contact = db.exec(select(Contact).where(Contact.profile_id == p.id)).one()
    note = save(db, p.id, "Luca: autista", 0)
    row = link(db, note, "contact", contact.id, "Luca", 0)
    forget_job(db, job.id)
    cleanup(db, datetime.now(UTC))  # la pulizia giornaliera toglie anche i collegamenti orfani
    assert db.get(NoteLink, row.id) is None


def test_target_of_other_profile_is_refused(db: Session) -> None:
    import pytest

    p, contact, _ = _setup(db)
    other = _profile(db)
    with pytest.raises(LookupError):
        link(db, get_note(db, other.id), "contact", contact.id, "x", 0)


def test_targets_search(db: Session) -> None:
    p, _, _ = _setup(db)
    job = Job(profile_id=p.id, data={"title": "Magazziniere notturno", "company": "Ditta Finta"})
    db.add(job)
    db.commit()
    db.add(Application(profile_id=p.id, job_id=job.id, status="inviata"))
    db.commit()
    kinds = {t["kind"] for t in targets(db, p.id, "magazz")}
    assert kinds == {"job", "application"}
    assert [t["label"] for t in targets(db, p.id, "mario")] == ["Mario Finto"]


def test_links_api(client, superuser_token_headers: dict[str, str], normal_user_token_headers: dict[str, str],  # noqa: ANN001
                   db: Session) -> None:
    p, contact, row = _setup(db)
    h = superuser_token_headers
    got = client.get(f"{API}/notes/{p.id}/links", headers=h, params={"kind": "contact", "target_id": str(contact.id)})
    assert got.json()[0]["status"] == "ok"
    made = client.post(f"{API}/notes/{p.id}/links", headers=h, json={
        "target_kind": "contact", "target_id": str(contact.id), "snippet": "preparare il CV", "anchor": 70})
    assert made.status_code == 200
    assert client.get(f"{API}/notes/{p.id}/targets", headers=h, params={"q": "mario"}).json()[0]["kind"] == "contact"
    assert client.delete(f"{API}/notes/links/{row.id}", headers=normal_user_token_headers).status_code == 404
    assert client.delete(f"{API}/notes/links/{row.id}", headers=h).status_code == 200


def test_all_links_of_the_sheet(client, superuser_token_headers: dict[str, str], db: Session) -> None:  # noqa: ANN001
    p, contact, _ = _setup(db)
    rows = client.get(f"{API}/notes/{p.id}/links", headers=superuser_token_headers).json()
    assert [(r["target_kind"], r["target_id"], r["status"]) for r in rows] == [("contact", str(contact.id), "ok")]
