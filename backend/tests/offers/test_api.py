"""Route del confronto offerte (spec Confronto offerte §6): proprietà, stato «offerta», modifica, bozza."""

import uuid

from fastapi.testclient import TestClient
from sqlmodel import Session

from searchjob.applications.models import Application
from searchjob.core.config import settings
from searchjob.jobs.models import Job

API = settings.API_V1_STR


def _offer(db: Session, pid: str, status: str = "offerta") -> Application:
    job = Job(profile_id=uuid.UUID(pid), source="manuale", data={"title": "Magazziniere", "comune": "Bergamo"})
    db.add(job)
    db.commit()
    app = Application(profile_id=uuid.UUID(pid), job_id=job.id, status=status)
    db.add(app)
    db.commit()
    return app


def test_offer_routes(client: TestClient, superuser_token_headers: dict[str, str],
                      normal_user_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Offerte API {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    a, b, sent = _offer(db, pid), _offer(db, pid), _offer(db, pid, status="inviata")
    saved = client.put(f"{API}/applications/{a.id}/offer", json={"ral": 27000, "prova_giorni": 60}, headers=h).json()
    assert saved["ral"] == 27000 and saved["origine"]["ral"] == "manuale"
    cmp = client.get(f"{API}/profiles/{pid}/offers/compare", params={"ids": [str(a.id), str(b.id)]}, headers=h).json()
    assert [c["application_id"] for c in cmp["columns"]] == [str(a.id), str(b.id)]
    assert client.put(f"{API}/applications/{sent.id}/offer", json={"ral": 1}, headers=h).status_code == 409
    assert client.get(f"{API}/profiles/{pid}/offers/compare", params={"ids": [str(sent.id)]},
                      headers=h).status_code == 404
    assert client.put(f"{API}/applications/{a.id}/offer", json={"ral": 1},
                      headers=normal_user_token_headers).status_code == 404
    assert client.post(f"{API}/applications/{b.id}/offer/draft", json={}, headers=h).status_code == 422  # manca la RAL


def test_offer_contacts_for_email(client: TestClient, superuser_token_headers: dict[str, str], db: Session) -> None:
    from searchjob.contacts.models import Contact, ContactLink

    h = superuser_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Offerte contatti {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    app = _offer(db, pid)
    tag = uuid.uuid4().hex[:12]
    ok = Contact(profile_id=uuid.UUID(pid), name="Laura Finta", email=f"hr-{tag}@ditta-finta.it", phone="+393331112222")
    blocked = Contact(profile_id=uuid.UUID(pid), email=f"stop-{tag}@ditta-finta.it", status="do_not_contact")
    phone_only = Contact(profile_id=uuid.UUID(pid), phone="+393330000000")
    db.add_all([ok, blocked, phone_only])
    db.commit()
    for c in (ok, blocked, phone_only):
        db.add(ContactLink(contact_id=c.id, job_id=app.job_id, origin="annuncio"))
    db.commit()
    out = client.get(f"{API}/applications/{app.id}/offer/contacts", headers=h).json()
    assert [(c["name"], c["phone"]) for c in out] == [("Laura Finta", "+393331112222")]
    assert [c["email"] for c in out] == [ok.email]  # niente «Non contattare», niente contatti senza email


def test_contacts_also_for_an_interview(client: TestClient, superuser_token_headers: dict[str, str], db: Session) -> None:
    """La pagina del colloquio mostra «Chi chiama»: i contatti si leggono anche se la candidatura non è un'offerta."""
    from searchjob.contacts.models import Contact, ContactLink

    h = superuser_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Colloquio contatti {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    app = _offer(db, pid, status="colloquio")
    c = Contact(profile_id=uuid.UUID(pid), name="Anna Finta", email=f"anna-{uuid.uuid4().hex[:12]}@ditta-finta.it")
    db.add(c)
    db.commit()
    db.add(ContactLink(contact_id=c.id, application_id=app.id, origin="manuale"))
    db.commit()
    out = client.get(f"{API}/applications/{app.id}/offer/contacts", headers=h)
    assert out.status_code == 200 and [x["name"] for x in out.json()] == ["Anna Finta"]
