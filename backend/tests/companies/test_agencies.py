"""R10a, voce 23: iscrizione alle agenzie, referente, richiamo ogni N giorni (anche nella lista «Da fare»)."""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlmodel import Session, select

from searchjob.companies.agency import next_recall, today
from searchjob.companies.models import AgencyEnrollment
from searchjob.contacts.models import Contact, ContactEvent
from searchjob.core.config import settings
from searchjob.dashboard.service import dashboard
from searchjob.profiles.models import Profile

API = settings.API_V1_STR


def _profile(client: Any, h: dict[str, str]) -> uuid.UUID:
    return uuid.UUID(client.post(f"{API}/profiles/", json={"name": f"Ag {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"])


def test_create_edit_and_delete_an_enrollment_with_empty_fields(client: Any, superuser_token_headers: dict[str, str],
                                                                 db: Session) -> None:
    h = superuser_token_headers
    pid = _profile(client, h)
    made = client.post(f"{API}/profiles/{pid}/agencies", headers=h, json={"name": "Gi Group, filiale di Bologna"})
    assert made.status_code == 200
    body = made.json()
    assert body["recall_every_days"] == 14 and body["next_recall_on"] is None and body["overdue"] is False
    again = client.post(f"{API}/profiles/{pid}/agencies", headers=h, json={"name": "gi group, filiale di bologna"})
    assert again.status_code == 409  # già iscritta: si modifica quella
    edited = client.patch(f"{API}/agencies/{body['id']}", headers=h,
                          json={"enrolled_on": "2026-11-12", "enrolled_how": "in filiale", "missions": "nessuna"})
    assert edited.status_code == 200 and edited.json()["next_recall_on"] == "2026-11-26"
    over = client.get(f"{API}/profiles/{pid}/companies/overview", headers=h).json()
    assert over[0]["agency"]["enrolled_how"] == "in filiale"  # l'agenzia compare tra le aziende anche senza annunci
    assert client.delete(f"{API}/agencies/{body['id']}", headers=h).status_code == 200
    assert db.exec(select(AgencyEnrollment)).all() == []


def test_called_today_moves_the_recall_and_logs_the_call_for_the_referent(
        client: Any, superuser_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid = _profile(client, h)
    contact = Contact(profile_id=pid, name="Sara Finta", email="s@agenzia.example")
    db.add(contact)
    db.commit()
    ag = client.post(f"{API}/profiles/{pid}/agencies", headers=h,
                     json={"name": "Randstad Finta", "referent_contact_id": str(contact.id)}).json()
    done = client.post(f"{API}/agencies/{ag['id']}/called", headers=h)
    assert done.status_code == 200 and done.json()["last_call_on"] == today(datetime.now(UTC)).isoformat()
    assert done.json()["next_recall_on"] is not None and done.json()["overdue"] is False
    events = db.exec(select(ContactEvent).where(ContactEvent.contact_id == contact.id)).all()
    assert [e.kind for e in events] == ["chiamata"]
    foreign = client.patch(f"{API}/agencies/{ag['id']}", headers=h, json={"referent_contact_id": str(uuid.uuid4())})
    assert foreign.status_code == 422  # un referente che non è nella tua rubrica


def test_other_users_get_404(client: Any, superuser_token_headers: dict[str, str],
                             normal_user_token_headers: dict[str, str]) -> None:
    pid = _profile(client, superuser_token_headers)
    ag = client.post(f"{API}/profiles/{pid}/agencies", headers=superuser_token_headers, json={"name": "Ditta"}).json()
    assert client.post(f"{API}/profiles/{pid}/agencies", headers=normal_user_token_headers,
                       json={"name": "X"}).status_code == 404
    other, url = normal_user_token_headers, f"{API}/agencies/{ag['id']}"
    assert client.patch(url, headers=other, json={}).status_code == 404
    assert client.delete(url, headers=other).status_code == 404
    assert client.post(f"{url}/called", headers=other).status_code == 404


def test_next_recall_counts_from_the_last_call_or_the_enrollment() -> None:
    row = AgencyEnrollment(profile_id=uuid.uuid4(), company_id=uuid.uuid4(), recall_every_days=14)
    assert next_recall(row) is None
    row.enrolled_on = date(2026, 11, 3)
    assert next_recall(row) == date(2026, 11, 17)
    row.last_call_on = date(2026, 11, 25)
    assert next_recall(row) == date(2026, 12, 9)


def test_overdue_recall_shows_in_the_todo_list_and_a_future_one_does_not(
        client: Any, superuser_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid = _profile(client, h)
    old = (datetime.now(UTC) - timedelta(days=20)).date().isoformat()
    soon = datetime.now(UTC).date().isoformat()
    late = client.post(f"{API}/profiles/{pid}/agencies", headers=h,
                       json={"name": "Agenzia In Ritardo", "last_call_on": old}).json()
    client.post(f"{API}/profiles/{pid}/agencies", headers=h, json={"name": "Agenzia In Regola", "last_call_on": soon})
    profile = db.get(Profile, pid)
    assert profile is not None
    todo = [t for t in dashboard(db, profile, days=30, pertinent_only=False, now=datetime.now(UTC)).todo
            if t.kind == "agenzia"]
    assert len(todo) == 1 and "Agenzia In Ritardo" in todo[0].text and todo[0].link == f"/aziende?c={late['company_id']}"


def test_referent_of_another_profile_is_refused(client: Any, superuser_token_headers: dict[str, str],
                                                db: Session) -> None:
    h = superuser_token_headers
    mine, other = _profile(client, h), _profile(client, h)
    stranger = Contact(profile_id=other, name="Altro Profilo", email="x@altro.example")
    db.add(stranger)
    db.commit()
    refused = client.post(f"{API}/profiles/{mine}/agencies", headers=h,
                          json={"name": "Agenzia Mia", "referent_contact_id": str(stranger.id)})
    assert refused.status_code == 422
    ag = client.post(f"{API}/profiles/{mine}/agencies", headers=h, json={"name": "Agenzia Mia"}).json()
    again = client.patch(f"{API}/agencies/{ag['id']}", headers=h, json={"referent_contact_id": str(stranger.id)})
    assert again.status_code == 422
