"""Contatti come CRM (spec connettori e carriera §2.6): forza del legame, «risentirsi ogni N settimane» in
«Da fare oggi», «Chi conosco in questa azienda» e bozza di richiesta di segnalazione (mai inviata dall'AI).
Provider e mailer finti; campi vuoti provati."""

import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.applications import mailer as mailer_mod
from searchjob.companies.models import Company
from searchjob.contacts.crm import last_contacts
from searchjob.contacts.models import Contact, ContactEvent
from searchjob.contacts.service import ContactIn, LinkIn, merge, upsert_contact
from searchjob.core.config import settings
from searchjob.dashboard.service import dashboard
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_mailer import FakeMailer
from tests.fakes.fake_provider import FakeProvider

API = settings.API_V1_STR
DRAFT = {"paragraphs": ["ho visto che la vostra azienda cerca un magazziniere.", "Grazie e cordiali saluti."]}
NOW = datetime(2026, 12, 3, 9, tzinfo=UTC)


def _contact(db: Session, p: Profile, company: str | None, origin: str = "manuale", **extra: Any) -> Contact:
    c = upsert_contact(db, p.id, ContactIn(name=extra.pop("name", "Mario Finto"), role="Magazziniere",
                                           email=f"m-{uuid.uuid4().hex[:12]}@example.com", company_name=company),
                       LinkIn(origin=origin))
    for key, value in extra.items():
        setattr(c, key, value)
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


@pytest.fixture()
def env(client: Any, superuser_token_headers: dict[str, str], db: Session,
        monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"CRM {uuid.uuid4().hex[:12]}", sheet={"basics": {"name": "Luca Finto"}})
    db.add_all([p, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    job = Job(profile_id=p.id, status="pronto", data={"title": "Magazziniere", "company": "Ditta Finta S.r.l."})
    db.add(job)
    db.commit()
    mail, fake = FakeMailer(), FakeProvider([json.dumps(DRAFT)] * 5)
    monkeypatch.setattr(mailer_mod, "mailer", mail)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    return {"db": db, "p": p, "job": job, "mail": mail, "fake": fake, "h": superuser_token_headers, "client": client}


def test_crm_fields_optional_and_validated(env: dict[str, Any]) -> None:
    client, h, db = env["client"], env["h"], env["db"]
    c = _contact(db, env["p"], None)
    assert c.tie_strength is None and c.recontact_weeks is None  # campi vuoti: nulla di obbligatorio
    r = client.patch(f"{API}/contacts/{c.id}", headers=h, json={"tie_strength": 2, "recontact_weeks": 4})
    assert r.status_code == 200 and r.json()["tie_strength"] == 2 and r.json()["recontact_weeks"] == 4
    assert client.patch(f"{API}/contacts/{c.id}", headers=h, json={"tie_strength": 4}).status_code == 422
    assert client.patch(f"{API}/contacts/{c.id}", headers=h, json={"recontact_weeks": 0}).status_code == 422
    cleared = client.patch(f"{API}/contacts/{c.id}", headers=h, json={"tie_strength": None, "recontact_weeks": None})
    assert cleared.json()["tie_strength"] is None and cleared.json()["recontact_weeks"] is None
    other = client.patch(f"{API}/contacts/{c.id}", headers=h, json={"notes": "Conosciuto al corso"})
    assert other.status_code == 200 and other.json()["tie_strength"] is None


def _recontact(env: dict[str, Any]) -> list:
    return [t for t in dashboard(env["db"], env["p"], days=30, pertinent_only=False, now=NOW).todo
            if t.kind == "risentirsi"]


def test_recontact_in_today(env: dict[str, Any]) -> None:
    db, p = env["db"], env["p"]
    due = _contact(db, p, "Ditta Finta", name="Anna Finta", recontact_weeks=2)
    db.add(ContactEvent(contact_id=due.id, kind="chiamata", at=NOW - timedelta(weeks=3)))
    recent = _contact(db, p, "Ditta Finta", name="Bruno Finto", recontact_weeks=2)
    db.add(ContactEvent(contact_id=recent.id, kind="email_inviata", at=NOW - timedelta(weeks=1)))
    _contact(db, p, None, name="Carla Finta")  # senza frequenza: mai in elenco
    _contact(db, p, None, name="Dario Finto", recontact_weeks=1, status="do_not_contact")
    never = _contact(db, p, None, name="Elena Finta", recontact_weeks=1, created_at=NOW - timedelta(days=10))
    db.commit()
    items = _recontact(env)
    assert {i.link for i in items} == {f"/contatti?c={due.id}", f"/contatti?c={never.id}"}
    assert any("Anna Finta" in i.text for i in items)


def test_known_contacts_for_job(env: dict[str, Any]) -> None:
    client, h, db, p, job = env["client"], env["h"], env["db"], env["p"], env["job"]
    strong = _contact(db, p, "DITTA FINTA SPA", name="Anna Finta", tie_strength=3)
    weak = _contact(db, p, "Ditta Finta", name="Bruno Finto", tie_strength=1)
    _contact(db, p, "Ditta Finta", name="Recruiter Finto", origin="annuncio")  # solo dall'annuncio: non lo conosco
    _contact(db, p, "Ditta Finta", name="Dario Finto", status="do_not_contact")
    _contact(db, p, "Altra Ditta", name="Elena Finta", tie_strength=3)
    _contact(db, p, None, name="Franco Finto", tie_strength=3)  # azienda vuota
    r = client.get(f"{API}/profiles/{p.id}/jobs/{job.id}/known-contacts", headers=h)
    assert r.status_code == 200, r.text
    assert [row["id"] for row in r.json()] == [str(strong.id), str(weak.id)]  # legame più forte prima
    assert r.json()[0]["tie_strength"] == 3 and "last_contact" in r.json()[0]
    blank = Job(profile_id=p.id, status="pronto", data={"title": "Senza azienda"})
    db.add(blank)
    db.commit()
    assert client.get(f"{API}/profiles/{p.id}/jobs/{blank.id}/known-contacts", headers=h).json() == []


def test_referral_draft_private_and_not_sent(env: dict[str, Any]) -> None:
    client, h, db, p, job = env["client"], env["h"], env["db"], env["p"], env["job"]
    c = _contact(db, p, "Ditta Finta", name="Anna Finta", tie_strength=2)
    r = client.post(f"{API}/contacts/{c.id}/referral-draft", headers=h, json={"job_id": str(job.id)})
    assert r.status_code == 200, r.text
    assert r.json()["text"].startswith("Gentile Anna Finta,") and "magazziniere" in r.json()["text"]
    sent = env["fake"].calls[0]["messages"][-1]["content"]
    assert "Anna Finta" not in sent and c.email not in sent
    assert '"compito": "richiesta_segnalazione"' in sent
    assert env["mail"].sent == []  # solo bozza: l'invio lo fa l'utente
    blank = _contact(db, p, None, name=None)
    ok = client.post(f"{API}/contacts/{blank.id}/referral-draft", headers=h, json={"job_id": str(job.id)})
    assert ok.status_code == 200 and ok.json()["text"].startswith("Buongiorno,")
    missing = client.post(f"{API}/contacts/{c.id}/referral-draft", headers=h, json={"job_id": str(uuid.uuid4())})
    assert missing.status_code == 404


def test_referral_draft_unfaithful(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    bad = {"paragraphs": ["ho 10 anni di esperienza come magazziniere.", "Saluti."]}
    monkeypatch.setattr(runner, "provider_factory", lambda conn: FakeProvider([json.dumps(bad)] * 5))
    c = _contact(env["db"], env["p"], "Ditta Finta", tie_strength=1)
    r = env["client"].post(f"{API}/contacts/{c.id}/referral-draft", headers=env["h"],
                           json={"job_id": str(env["job"].id)})
    assert r.status_code == 422 and "fedele" in r.text


def test_referral_blocked_contact(env: dict[str, Any]) -> None:
    c = _contact(env["db"], env["p"], "Ditta Finta", status="do_not_contact")
    r = env["client"].post(f"{API}/contacts/{c.id}/referral-draft", headers=env["h"],
                           json={"job_id": str(env["job"].id)})
    assert r.status_code == 409


def test_merge_keeps_crm_fields(env: dict[str, Any]) -> None:
    """Unione: frequenza e legame del contatto eliminato non si perdono se quello tenuto li ha vuoti (rev. PR #18)."""
    db, p = env["db"], env["p"]
    a = _contact(db, p, "Ditta Finta", name="Anna Finta")
    b = _contact(db, p, "Ditta Finta", name="Anna Finta", recontact_weeks=4, tie_strength=3)
    kept = merge(db, a, b)
    assert kept.recontact_weeks == 4 and kept.tie_strength == 3
    c = _contact(db, p, "Ditta Finta", name="Bruno Finto", tie_strength=1)
    d = _contact(db, p, "Ditta Finta", name="Bruno Finto", tie_strength=3, recontact_weeks=2)
    kept = merge(db, c, d)
    assert kept.tie_strength == 1 and kept.recontact_weeks == 2  # i valori di chi resta vincono


def test_last_contact_ignores_future_events(env: dict[str, Any]) -> None:
    """«Sentito il» non conta un colloquio fissato nel futuro."""
    db, p = env["db"], env["p"]
    c = _contact(db, p, "Ditta Finta", name="Anna Finta", tie_strength=2)
    past = datetime.now(UTC) - timedelta(days=5)
    db.add_all([ContactEvent(contact_id=c.id, kind="chiamata", at=past),
                ContactEvent(contact_id=c.id, kind="colloquio", at=datetime.now(UTC) + timedelta(days=7))])
    db.commit()
    got = last_contacts(db, [c.id])[c.id]
    assert got.replace(tzinfo=None) == past.replace(tzinfo=None)


def test_known_contacts_company_record_and_fixed_queries(env: dict[str, Any]) -> None:
    """Il nome dell'azienda collegata vale come quello scritto; le query non crescono con i contatti."""
    from sqlalchemy import event

    from searchjob.core.db import engine

    client, h, db, p, job = env["client"], env["h"], env["db"], env["p"], env["job"]
    company = Company(profile_id=p.id, name="Ditta Finta SRL")
    db.add(company)
    db.commit()
    linked = _contact(db, p, None, name="Gino Finto", tie_strength=2, company_id=company.id)
    url = f"{API}/profiles/{p.id}/jobs/{job.id}/known-contacts"

    def count_queries() -> int:
        queries: list[str] = []

        def count(*args: Any) -> None:
            queries.append(args[2])

        event.listen(engine, "before_cursor_execute", count)
        try:
            r = client.get(url, headers=h)
        finally:
            event.remove(engine, "before_cursor_execute", count)
        assert r.status_code == 200, r.text
        return len(queries)

    few = count_queries()
    assert str(linked.id) in [row["id"] for row in client.get(url, headers=h).json()]
    for i in range(12):
        other = Company(profile_id=p.id, name=f"Ditta Finta {i}")
        db.add(other)
        db.commit()
        _contact(db, p, "Ditta Finta", name=f"Finto {i}", tie_strength=1)
        _contact(db, p, None, name=f"Altro {i}", tie_strength=1, company_id=other.id)
    assert count_queries() == few
    assert len(client.get(url, headers=h).json()) == 13
