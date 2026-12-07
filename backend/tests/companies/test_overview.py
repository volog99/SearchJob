"""R10a, voce 22: panoramica per azienda (annunci, candidature, contatti per nome normalizzato), note, blocco.
Solo dati finti."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlmodel import Session

from searchjob.applications.models import Application
from searchjob.companies.models import Company, Outreach
from searchjob.contacts.models import Contact, ContactEvent
from searchjob.core.config import settings
from searchjob.jobs.models import Job, JobMatch

API = settings.API_V1_STR


def _profile(client: Any, h: dict[str, str]) -> uuid.UUID:
    return uuid.UUID(client.post(f"{API}/profiles/", json={"name": f"Az {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"])


def _job(db: Session, pid: uuid.UUID, company: str, status: str = "nuovo", url: str | None = None, **data: Any) -> Job:
    job = Job(profile_id=pid, status="pronto", data={"title": f"Posto da {company}", "company": company, **data}, url=url)
    db.add(job)
    db.flush()
    db.add(JobMatch(job_id=job.id, profile_id=pid, score=70, status=status))
    db.commit()
    return job


def _overview(client: Any, h: dict[str, str], pid: uuid.UUID) -> list[dict[str, Any]]:
    r = client.get(f"{API}/profiles/{pid}/companies/overview", headers=h)
    assert r.status_code == 200
    return r.json()


def test_overview_groups_jobs_applications_and_contacts_by_normalized_name(
        client: Any, superuser_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid = _profile(client, h)
    a = _job(db, pid, "Rossi Logistica S.r.l.")
    _job(db, pid, "ROSSI LOGISTICA")
    _job(db, pid, "Rossi Logistica", status="scartato")  # scartato: non è un annuncio aperto
    _job(db, pid, "Altra Ditta")
    sent = datetime.now(UTC) - timedelta(days=3)
    db.add(Application(profile_id=pid, job_id=a.id, status="inviata", sent_at=sent))
    contact = Contact(profile_id=pid, name="Elisa Finta", email="e@rossi.example", company_name="Rossi Logistica")
    db.add(contact)
    db.flush()
    event_at = datetime.now(UTC) - timedelta(days=1)
    db.add(ContactEvent(contact_id=contact.id, kind="chiamata", at=event_at))
    db.commit()
    rows = {r["name"].lower().split()[0]: r for r in _overview(client, h, pid)}
    rossi = rows["rossi"]
    assert len(rossi["jobs"]) == 2 and len(rossi["applications"]) == 1 and len(rossi["contacts"]) == 1
    assert rossi["applications"][0]["status"] == "inviata" and rossi["excluded"] is False
    assert rossi["last_contact"].startswith(event_at.date().isoformat())  # il più recente tra evento e invio
    assert {"Rossi Logistica S.r.l.", "ROSSI LOGISTICA", "Rossi Logistica"} <= set(rossi["aliases"])
    assert len(rows["altra"]["jobs"]) == 1 and rows["altra"]["contacts"] == []


def test_overview_is_empty_for_an_empty_profile_and_hides_idle_companies(
        client: Any, superuser_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid = _profile(client, h)
    assert _overview(client, h, pid) == []
    db.add(Company(profile_id=pid, name="Trovata Sola", name_norm="trovata sola"))  # nessuna attività
    db.commit()
    assert _overview(client, h, pid) == []


def test_last_contact_counts_outreach_sent_and_contact_linked_by_company_id(
        client: Any, superuser_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid = _profile(client, h)
    company = Company(profile_id=pid, name="Bianchi Trasporti", name_norm="bianchi trasporti")
    db.add(company)
    db.flush()
    sent = datetime.now(UTC) - timedelta(days=5)
    db.add(Outreach(company_id=company.id, profile_id=pid, status="sent", sent_at=sent))
    db.add(Contact(profile_id=pid, name="Luca Finto", email="l@bianchi.example", company_id=company.id))
    db.commit()
    [row] = _overview(client, h, pid)
    assert row["company_id"] == str(company.id) and len(row["contacts"]) == 1
    assert row["last_contact"].startswith(sent.date().isoformat())


def test_notes_and_exclusion_roundtrip_even_for_a_name_without_a_company_row(
        client: Any, superuser_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid = _profile(client, h)
    _job(db, pid, "Verdi Magazzini")
    [row] = _overview(client, h, pid)
    assert row["company_id"] is None
    made = client.post(f"{API}/profiles/{pid}/companies/ensure", headers=h, json={"name": "Verdi Magazzini"}).json()
    again = client.post(f"{API}/profiles/{pid}/companies/ensure", headers=h, json={"name": "VERDI magazzini"}).json()
    assert made["id"] == again["id"]  # stessa azienda, nome normalizzato
    note = client.put(f"{API}/companies/{made['id']}/notes", headers=h, json={"notes": "Chiamare dopo le 10"})
    assert note.status_code == 200
    assert client.post(f"{API}/companies/{made['id']}/block", headers=h, json={"reason": "blacklist"}).status_code == 200
    [row] = _overview(client, h, pid)
    assert row["notes"] == "Chiamare dopo le 10" and row["excluded"] is True and row["company_id"] == made["id"]
    back = client.delete(f"{API}/companies/{made['id']}/block", headers=h)
    assert back.status_code == 200
    [row] = _overview(client, h, pid)
    assert row["excluded"] is False and row["notes"] == "Chiamare dopo le 10"  # le note restano
    assert client.delete(f"{API}/companies/{made['id']}/block", headers=h).status_code == 200  # già libera: va bene


def test_other_users_get_404_and_empty_note_clears(client: Any, superuser_token_headers: dict[str, str],
                                                   normal_user_token_headers: dict[str, str], db: Session) -> None:
    pid = _profile(client, superuser_token_headers)
    assert client.get(f"{API}/profiles/{pid}/companies/overview", headers=normal_user_token_headers).status_code == 404
    made = client.post(f"{API}/profiles/{pid}/companies/ensure", headers=superuser_token_headers,
                       json={"name": "Grigi Spa"}).json()
    assert client.put(f"{API}/companies/{made['id']}/notes", headers=normal_user_token_headers,
                      json={"notes": "x"}).status_code == 404
    assert client.delete(f"{API}/companies/{made['id']}/block", headers=normal_user_token_headers).status_code == 404
    client.put(f"{API}/companies/{made['id']}/notes", headers=superuser_token_headers, json={"notes": "da cancellare"})
    cleared = client.put(f"{API}/companies/{made['id']}/notes", headers=superuser_token_headers, json={"notes": "  "})
    assert cleared.status_code == 200 and cleared.json()["notes"] is None
    assert client.post(f"{API}/profiles/{pid}/companies/ensure", headers=superuser_token_headers,
                       json={"name": "   "}).status_code == 422


def test_ats_system_is_read_from_the_job_link(client: Any, superuser_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid = _profile(client, h)
    _job(db, pid, "Emiliana Logistica", url="https://boards.greenhouse.io/logisticaemiliana/jobs/1")
    _job(db, pid, "Emiliana Logistica", url="https://www.example.com/lavora/2")
    [row] = _overview(client, h, pid)
    assert [(x["system"], x["tenant"]) for x in row["forms"]] == [("greenhouse", "logisticaemiliana")]
