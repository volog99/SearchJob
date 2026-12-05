"""API della rubrica (spec Contatti §7): elenco con filtri, scheda, inserimento, modifica, unione."""

import uuid

from sqlmodel import Session, select

from searchjob.applications.models import Application
from searchjob.contacts.models import ContactEvent, ContactReminder
from searchjob.contacts.service import ContactIn, LinkIn, upsert_contact
from searchjob.core.config import settings
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.models import Profile

API = settings.API_V1_STR


def _profile(db: Session) -> Profile:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"ApiRubrica {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    return p


def _rubrica(db: Session, p: Profile) -> dict[str, uuid.UUID]:
    d = uuid.uuid4().hex[:12]  # domini unici: i blocchi valgono per tutti i profili della casella
    job = Job(profile_id=p.id, data={"title": "Magazziniere", "company": "Ditta Finta"})
    db.add(job)
    db.commit()
    db.add(Application(profile_id=p.id, job_id=job.id, status="inviata"))
    only_ad = upsert_contact(db, p.id, ContactIn(email=f"annuncio@ditta-{d}.it"), LinkIn(origin="annuncio"))
    applied = upsert_contact(db, p.id, ContactIn(email=f"hr@ditta-{d}.it", name="Mario Finto"),
                             LinkIn(origin="annuncio", job_id=job.id))
    replied = upsert_contact(db, p.id, ContactIn(email=f"sel@altra-{d}.it", company_name="Altra Finta"), None)
    db.add(ContactEvent(contact_id=replied.id, kind="email_ricevuta", summary="Re: colloquio"))
    blocked = upsert_contact(db, p.id, ContactIn(phone="333 111 2222"), LinkIn(origin="manuale"))
    blocked.status = "do_not_contact"
    reminder = upsert_contact(db, p.id, ContactIn(phone="333 999 8888", name="Lucia Finta"), LinkIn(origin="manuale"))
    from datetime import UTC, datetime

    db.add_all([blocked, ContactReminder(contact_id=reminder.id, due_at=datetime.now(UTC), text="Richiamare")])
    db.commit()
    return {"solo_annuncio": only_ad.id, "candidato": applied.id, "risposta": replied.id,
            "non_contattare": blocked.id, "promemoria": reminder.id}


def test_filters_and_search(client, superuser_token_headers: dict[str, str], db: Session) -> None:  # noqa: ANN001
    p = _profile(db)
    ids = _rubrica(db, p)
    url = f"{API}/profiles/{p.id}/address-book"
    assert len(client.get(url, headers=superuser_token_headers).json()) == 5
    for name, cid in ids.items():
        rows = client.get(url, headers=superuser_token_headers, params={"filter": name}).json()
        assert [r["id"] for r in rows] == [str(cid)], name
    rows = client.get(url, headers=superuser_token_headers, params={"q": "altra finta"}).json()
    assert [r["id"] for r in rows] == [str(ids["risposta"])]
    [row] = client.get(url, headers=superuser_token_headers, params={"q": "lucia"}).json()
    assert row["title"] == "Lucia Finta" and row["phone"] == "+393339998888"
    [phone_only] = client.get(url, headers=superuser_token_headers, params={"filter": "non_contattare"}).json()
    assert phone_only["title"] == "+393331112222"
    replied = client.get(url, headers=superuser_token_headers, params={"filter": "risposta"}).json()[0]
    assert replied["last_contact"] is not None


def test_detail_create_patch_delete(client, superuser_token_headers: dict[str, str], db: Session) -> None:  # noqa: ANN001
    p = _profile(db)
    ids = _rubrica(db, p)
    detail = client.get(f"{API}/contacts/{ids['candidato']}", headers=superuser_token_headers).json()
    assert detail["contact"]["name"] == "Mario Finto" and detail["links"][0]["job_title"] == "Magazziniere"
    assert detail["links"][0]["application_status"] == "inviata" and detail["blocked_reason"] is None
    r = client.post(f"{API}/profiles/{p.id}/address-book", headers=superuser_token_headers, json={"phone": "035 123456"})
    assert r.status_code == 200 and r.json()["phone"] == "+39035123456" and r.json()["expires_at"] is None
    bad = client.post(f"{API}/profiles/{p.id}/address-book", headers=superuser_token_headers, json={"email": "non-valida"})
    assert bad.status_code == 422 and "Email non valida" in bad.text
    empty = client.post(f"{API}/profiles/{p.id}/address-book", headers=superuser_token_headers, json={"name": "Solo"})
    assert empty.status_code == 422
    cid = r.json()["id"]
    ok = client.patch(f"{API}/contacts/{cid}", headers=superuser_token_headers, json={"name": "", "role": None})
    assert ok.status_code == 200
    both = client.patch(f"{API}/contacts/{cid}", headers=superuser_token_headers, json={"phone": ""})
    assert both.status_code == 422 and "email o un telefono" in both.text
    blocked = client.patch(f"{API}/contacts/{cid}", headers=superuser_token_headers, json={"status": "do_not_contact"})
    assert blocked.json()["status"] == "do_not_contact"
    assert client.delete(f"{API}/contacts/{cid}", headers=superuser_token_headers).status_code == 200
    assert client.get(f"{API}/contacts/{cid}", headers=superuser_token_headers).status_code == 404


def test_merge_proposals_and_merge(client, superuser_token_headers: dict[str, str], db: Session) -> None:  # noqa: ANN001
    p = _profile(db)
    a = upsert_contact(db, p.id, ContactIn(name="Mario Finto", company_name="Ditta Finta", email="m@ditta-finta.it"), None)
    b = upsert_contact(db, p.id, ContactIn(name="Mario Finto", company_name="Ditta Finta", phone="333 222 3333"), None)
    [pair] = client.get(f"{API}/profiles/{p.id}/address-book/merge-proposals", headers=superuser_token_headers).json()
    assert {pair[0]["id"], pair[1]["id"]} == {str(a.id), str(b.id)}
    merged = client.post(f"{API}/contacts/merge", headers=superuser_token_headers,
                         json={"keep_id": str(a.id), "drop_id": str(b.id)}).json()
    assert merged["phone"] == "+393332223333"


def test_other_users_contacts_are_404(client, superuser_token_headers: dict[str, str],  # noqa: ANN001
                                      normal_user_token_headers: dict[str, str], db: Session) -> None:
    p = _profile(db)
    ids = _rubrica(db, p)
    assert client.get(f"{API}/profiles/{p.id}/address-book", headers=normal_user_token_headers).status_code == 404
    for method in ("get", "delete"):
        r = getattr(client, method)(f"{API}/contacts/{ids['candidato']}", headers=normal_user_token_headers)
        assert r.status_code == 404
    r = client.patch(f"{API}/contacts/{ids['candidato']}", headers=normal_user_token_headers, json={"name": "X"})
    assert r.status_code == 404


def test_list_shows_next_open_reminder(client, superuser_token_headers: dict[str, str], db: Session) -> None:  # noqa: ANN001
    """La colonna «Scadenza» usa il promemoria aperto più vicino (prova guidata, 10/11/2026)."""
    from datetime import UTC, datetime, timedelta

    p = _profile(db)
    ids = _rubrica(db, p)
    cid = ids["promemoria"]
    later = datetime.now(UTC) + timedelta(days=14)
    db.add_all([ContactReminder(contact_id=cid, due_at=later, text="Scrivi"),
                ContactReminder(contact_id=cid, due_at=datetime(2026, 1, 1, 9, tzinfo=UTC), done=True)])
    db.commit()
    rows = {r["id"]: r for r in client.get(f"{API}/profiles/{p.id}/address-book",
                                           headers=superuser_token_headers).json()}
    nxt = rows[str(cid)]["next_reminder"]
    assert nxt is not None and not nxt.startswith("2026-01-01")  # quello già fatto non conta
    assert nxt[:10] < later.date().isoformat()  # il più vicino (quello di _rubrica, oggi)
    assert rows[str(ids["candidato"])]["next_reminder"] is None
