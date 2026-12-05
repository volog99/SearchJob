"""Azioni rapide della rubrica (spec Contatti §7–8): bozza dell'AI senza dati del contatto, invio, chiamata,
promemoria in «Da fare oggi» (giorno italiano). Provider e mailer finti."""

import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.applications import mailer as mailer_mod
from searchjob.applications.models import MailAccount
from searchjob.contacts.models import ContactEvent, ContactReminder
from searchjob.contacts.service import ContactIn, LinkIn, upsert_contact
from searchjob.core.config import settings
from searchjob.core.vault import vault
from searchjob.dashboard.service import dashboard
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_mailer import FakeMailer
from tests.fakes.fake_provider import FakeProvider

API = settings.API_V1_STR
DRAFT = {"paragraphs": ["vi scrivo per proporre la mia candidatura come magazziniere.", "Cordiali saluti."]}


@pytest.fixture()
def env(client: Any, superuser_token_headers: dict[str, str], db: Session,
        monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    vault.reset()
    vault.setup("password-test")
    db.exec(delete(MailAccount))  # type: ignore[call-overload]  # account condivisi tra i test (regola 37)
    db.commit()
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Azioni {uuid.uuid4().hex[:12]}", sheet={"basics": {"name": "Luca Finto"}})
    address = f"finto-{uuid.uuid4().hex[:12]}@example.com"
    vault.put_secret(f"smtp:{address}", "segreta")
    db.add_all([p, MailAccount(address=address, owner_id=owner.id, smtp_host="smtp.example.com"),
                ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    mail, fake = FakeMailer(), FakeProvider([json.dumps(DRAFT)] * 5)
    monkeypatch.setattr(mailer_mod, "mailer", mail)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    email = f"hr@ditta-{uuid.uuid4().hex[:12]}.it"  # dominio unico: i blocchi valgono per tutta la casella
    contact = upsert_contact(db, p.id, ContactIn(name="Mario Finto", role="Responsabile HR", email=email,
                                                 phone=f"333 {uuid.uuid4().int % 10_000_000:07d}",
                                                 company_name="Ditta Finta"),
                             LinkIn(origin="manuale"))
    yield {"db": db, "p": p, "c": contact, "email": email, "mail": mail, "fake": fake, "h": superuser_token_headers, "client": client}
    vault.reset()


def test_draft_without_contact_data(env: dict[str, Any]) -> None:
    r = env["client"].post(f"{API}/contacts/{env['c'].id}/draft", headers=env["h"], json={"motivo": "candidatura"})
    assert r.status_code == 200 and r.json()["text"].startswith("Gentile Mario Finto,")
    sent = env["fake"].calls[0]["messages"][-1]["content"]
    phone = env["c"].phone.removeprefix("+39")
    assert "Mario Finto" not in sent and env["email"] not in sent and phone not in sent
    assert '"compito": "email_contatto"' in sent  # azienda e ruolo arrivano pseudonimizzati


def test_send_and_blocked(env: dict[str, Any]) -> None:
    client, h, c, db = env["client"], env["h"], env["c"], env["db"]
    r = client.post(f"{API}/contacts/{c.id}/email", headers=h, json={"subject": "Candidatura", "body": "Testo"})
    assert r.status_code == 200, r.text
    assert env["mail"].sent[0]["to"] == env["email"]
    kinds = [e.kind for e in db.exec(select(ContactEvent).where(ContactEvent.contact_id == c.id))]
    assert kinds == ["email_inviata"]
    client.patch(f"{API}/contacts/{c.id}", headers=h, json={"status": "do_not_contact"})
    blocked = client.post(f"{API}/contacts/{c.id}/email", headers=h, json={"subject": "Di nuovo", "body": "Testo"})
    assert blocked.status_code == 409 and "non essere contattato" in blocked.text and len(env["mail"].sent) == 1


def test_bounced_email_still_allowed(env: dict[str, Any]) -> None:
    c, db = env["c"], env["db"]
    c.email_bounced = True
    db.add(c)
    db.commit()
    r = env["client"].post(f"{API}/contacts/{c.id}/email", headers=env["h"], json={"subject": "Prova", "body": "Testo"})
    assert r.status_code == 200
    detail = env["client"].get(f"{API}/contacts/{c.id}", headers=env["h"]).json()
    assert detail["contact"]["email_bounced"] is True


def test_call_and_reminders(env: dict[str, Any]) -> None:
    client, h, c, db = env["client"], env["h"], env["c"], env["db"]
    assert client.post(f"{API}/contacts/{c.id}/call", headers=h, json={"esito": "Richiamare lunedì"}).status_code == 200
    [ev] = db.exec(select(ContactEvent).where(ContactEvent.contact_id == c.id)).all()
    assert ev.kind == "chiamata" and ev.summary == "Richiamare lunedì"
    r = client.post(f"{API}/contacts/{c.id}/reminders", headers=h,
                    json={"due_at": "2026-11-09T23:30:00Z", "text": "Richiamare"})
    rid = r.json()["id"]
    p = env["p"]
    today = dashboard(db, p, days=30, pertinent_only=False, now=datetime(2026, 11, 9, 12, tzinfo=UTC))
    assert not [t for t in today.todo if t.kind == "promemoria"]  # 23:30 UTC è già il 10 in Italia
    tomorrow = dashboard(db, p, days=30, pertinent_only=False, now=datetime(2026, 11, 10, 8, tzinfo=UTC))
    [item] = [t for t in tomorrow.todo if t.kind == "promemoria"]
    assert "Richiamare" in item.text and item.link == f"/contatti?c={c.id}"
    client.patch(f"{API}/reminders/{rid}", headers=h, json={"done": True})
    again = dashboard(db, p, days=30, pertinent_only=False, now=datetime(2026, 11, 10, 8, tzinfo=UTC))
    assert not [t for t in again.todo if t.kind == "promemoria"]
    assert client.delete(f"{API}/reminders/{rid}", headers=h).status_code == 200
    assert db.get(ContactReminder, uuid.UUID(rid)) is None
    _ = timedelta
