import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.applications import followup
from searchjob.applications import mailer as mailer_mod
from searchjob.applications.models import Application, ApplicationEvent, MailAccount
from searchjob.core.config import settings
from searchjob.core.vault import vault
from searchjob.jobs.models import Job
from searchjob.profiles.models import Profile
from searchjob.settings.service import update_settings
from tests.fakes.fake_mailer import FakeMailer
from tests.fakes.fake_provider import FakeProvider

API = settings.API_V1_STR
DRAFT = {"paragraphs": ["Buongiorno, le scrivo in merito alla candidatura inviata per la posizione di Magazziniere.",
                        "Resto a disposizione per un colloquio. Cordiali saluti."]}


@pytest.fixture()
def env(client: Any, superuser_token_headers: dict[str, str], db: Session,
        monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    vault.reset()
    vault.setup("password-test")
    pid = client.post(f"{API}/profiles/", json={"name": f"Sollecito {uuid.uuid4().hex[:12]}"},
                      headers=superuser_token_headers).json()["id"]
    profile = db.get(Profile, uuid.UUID(pid))
    address = f"finto-{uuid.uuid4().hex[:12]}@example.com"
    vault.put_secret(f"smtp:{address}", "segreta")
    db.add_all([MailAccount(address=address, owner_id=profile.owner_id, smtp_host="smtp.example.com"),  # type: ignore[union-attr]
                ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    mail = FakeMailer()
    monkeypatch.setattr(mailer_mod, "mailer", mail)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: FakeProvider([json.dumps(DRAFT)] * 10))
    update_settings(db, {"followup_days": None})

    def app(days: int, status: str = "inviata", email: str | None = "hr@acmefinta.it",
            channel: str = "email") -> Application:
        job = Job(profile_id=profile.id, data={"title": "Magazziniere", "company": "Acme Finta",  # type: ignore[union-attr]
                                                "apply_email": email})
        db.add(job)
        db.commit()
        a = Application(profile_id=profile.id, job_id=job.id, status=status, channel=channel,  # type: ignore[union-attr]
                        sent_at=datetime.now(UTC) - timedelta(days=days))
        db.add(a)
        db.commit()
        return a

    return {"db": db, "profile": profile, "app": app, "mail": mail, "client": client, "h": superuser_token_headers}


def _due_ids(db: Session) -> set[uuid.UUID]:
    return {a.id for a in followup.due_followups(db, datetime.now(UTC))}


def test_due_after_configured_days(env: dict[str, Any]) -> None:
    db = env["db"]
    old, recent = env["app"](11), env["app"](9)
    assert old.id in _due_ids(db) and recent.id not in _due_ids(db)
    update_settings(db, {"followup_days": 5})
    assert recent.id in _due_ids(db)
    update_settings(db, {"followup_days": None})


def test_never_after_reply_or_rejection(env: dict[str, Any]) -> None:
    db = env["db"]
    ids = {env["app"](20, status).id for status in ("risposta", "colloquio", "rifiutata", "serve_intervento")}
    assert not ids & _due_ids(db)


def test_draft_only_never_auto_sent(env: dict[str, Any]) -> None:
    db = env["db"]
    a = env["app"](12)
    assert followup.prepare_due_drafts(db) >= 1
    db.refresh(a)
    assert a.followup_draft and "Magazziniere" in a.followup_draft and env["mail"].sent == []
    assert a.id not in _due_ids(db)  # bozza già pronta: non si rigenera


def test_draft_uses_sent_day_in_rome(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """Inviata alle 23:30 UTC del 14/01 = 00:30 del 15/01 a Roma (regola 57)."""
    fake = FakeProvider([json.dumps(DRAFT)] * 3)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    a = env["app"](12)
    a.sent_at = datetime(2026, 1, 14, 23, 30, tzinfo=UTC)
    followup.draft_followup(env["db"], env["profile"], a)
    assert "15/01/2026" in json.dumps(fake.calls)


def test_send_once_409_on_second(env: dict[str, Any]) -> None:
    db, client, h = env["db"], env["client"], env["h"]
    a = env["app"](12)
    followup.prepare_due_drafts(db)
    url = f"{API}/applications/{a.id}/followup/send"
    first = client.post(url, json={"text": "Buongiorno, le riscrivo per la candidatura. Cordiali saluti."}, headers=h)
    assert first.status_code == 200
    assert client.post(url, json={}, headers=h).status_code == 409
    assert len(env["mail"].sent) == 1 and env["mail"].sent[0]["to"] == "hr@acmefinta.it"
    assert env["mail"].sent[0]["body"].startswith("Buongiorno, le riscrivo")
    db.refresh(a)
    assert a.followup_sent_at is not None


def test_send_failure_can_retry(env: dict[str, Any]) -> None:
    db, client, h = env["db"], env["client"], env["h"]
    a = env["app"](12)
    followup.prepare_due_drafts(db)
    env["mail"].fail = OSError("smtp giù")
    assert client.post(f"{API}/applications/{a.id}/followup/send", json={}, headers=h).status_code == 502
    env["mail"].fail = None
    assert client.post(f"{API}/applications/{a.id}/followup/send", json={}, headers=h).status_code == 200


def test_form_channel_followup_manual_only(env: dict[str, Any]) -> None:
    db, client, h = env["db"], env["client"], env["h"]
    a = env["app"](12, email=None, channel="form")
    followup.prepare_due_drafts(db)
    db.refresh(a)
    assert a.followup_draft  # la bozza c'è, da copiare
    r = client.post(f"{API}/applications/{a.id}/followup/send", json={}, headers=h)
    assert r.status_code == 409 and "email" in r.json()["detail"].lower()
    assert env["mail"].sent == []
    assert db.exec(select(Application).where(Application.id == a.id)).one().followup_sent_at is None


def test_no_followup_after_reply_even_from_open_page(env: dict[str, Any]) -> None:
    db, client, h = env["db"], env["client"], env["h"]
    a = env["app"](12)
    followup.prepare_due_drafts(db)
    a.status = "rifiutata"  # la risposta è arrivata mentre la pagina era aperta
    db.add(a)
    db.commit()
    r = client.post(f"{API}/applications/{a.id}/followup/send", json={}, headers=h)
    assert r.status_code == 409 and env["mail"].sent == []
    db.refresh(a)
    assert a.followup_sent_at is None


def test_unfaithful_draft_retried_at_most_three_times(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db = env["db"]
    a = env["app"](12)
    bad = {"paragraphs": ["Ho 15 anni di esperienza e la patente C."]}  # fatti inventati: bozza scartata
    monkeypatch.setattr(runner, "provider_factory", lambda conn: FakeProvider([json.dumps(bad)] * 50))
    for _ in range(5):
        followup.prepare_due_drafts(db)
    # nel DB dei test ci sono altre candidature: si contano solo i tentativi di questa
    failed = db.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == a.id,
                                                    ApplicationEvent.kind == "sollecito_non_riuscito")).all()
    assert len(failed) == 3  # poi si smette di spendere token
    db.refresh(a)
    assert a.followup_draft is None


def test_followup_goes_to_contact_history(env: dict[str, Any]) -> None:
    from searchjob.contacts.models import Contact, ContactEvent

    db, client, h = env["db"], env["client"], env["h"]
    a = env["app"](12)
    followup.prepare_due_drafts(db)
    client.post(f"{API}/applications/{a.id}/followup/send", json={"text": "Buongiorno, le riscrivo."}, headers=h)
    contact = db.exec(select(Contact).where(Contact.profile_id == a.profile_id, Contact.email == "hr@acmefinta.it")).one()
    kinds = [e.kind for e in db.exec(select(ContactEvent).where(ContactEvent.contact_id == contact.id))]
    assert "email_inviata" in kinds


def test_followup_posting_cleaned_before_ai(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """Il sollecito non porta all'AI testo nascosto, referenti né l'email dell'azienda (analisi S2)."""
    from tests.fakes.hostile import HOSTILE, leaks

    fake = FakeProvider([json.dumps(DRAFT)] * 3)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    a = env["app"](12)
    job = env["db"].get(Job, a.job_id)
    job.data = {**job.data, "description": HOSTILE}
    env["db"].add(job)
    env["db"].commit()
    followup.draft_followup(env["db"], env["profile"], a)
    assert fake.calls and leaks(fake.calls) == []
    assert "hr@acmefinta.it" not in json.dumps(fake.calls)


def test_outside_applications_never_get_a_followup(env: dict[str, Any]) -> None:
    """R8: una candidatura fatta fuori da SearchJob (`fuori:<canale>`) non riceve solleciti automatici."""
    db = env["db"]
    outside, own = env["app"](30, channel="fuori:passaparola"), env["app"](30)
    ids = _due_ids(db)
    assert own.id in ids and outside.id not in ids
    from searchjob.applications.summary import weekly_summary
    steps = weekly_summary(db, env["profile"], datetime.now(UTC) - timedelta(days=60))["prossimi_passi"]
    assert not any("sollecitare" in s for s in steps)
