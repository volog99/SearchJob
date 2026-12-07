"""Sollecito unico col cancello (spec dell'invio §7). Solo provider, posta e casella finti."""

import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlmodel import Session, delete, select

from searchjob.applications import followup, gate
from searchjob.applications import mailer as mailer_mod
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.companies.models import CompanyBlock
from searchjob.contacts.models import Contact
from searchjob.mail import replies
from searchjob.settings.service import update_settings
from tests.applications import test_followup as _manual

env = _manual.env
NOW = datetime(2026, 12, 16, 10, tzinfo=UTC)  # mercoledì mattina


@pytest.fixture(autouse=True)
def _auto(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    monkeypatch.setattr(gate, "REGISTERED_PIECES", gate.REQUIRED_PIECES)
    monkeypatch.setattr(replies, "fetch_inbox", lambda *a: [])
    update_settings(env["db"], {"auto_apply": True}, log=False)
    env["db"].exec(delete(Application))  # il giro guarda tutte le candidature: solo quelle di questo test
    env["db"].commit()
    yield
    update_settings(env["db"], {"auto_apply": None}, log=False)
    for model in (Contact, CompanyBlock):  # il blocco vale per tutti i profili dello stesso utente
        env["db"].exec(delete(model))
    env["db"].commit()


def _app(env: dict[str, Any], days: int = 10, **kwargs: Any) -> Application:
    """Inviata `days` giorni di calendario prima di `NOW`; ogni test usa un'azienda sua."""
    app = env["app"](0, **kwargs)
    app.sent_at = NOW - timedelta(days=days)
    env["db"].add(app)
    env["db"].commit()
    return app


def _run(env: dict[str, Any]) -> list[str]:
    followup.send_due_followups(env["db"], NOW)
    return [m["to"] for m in env["mail"].sent]


def _kinds(db: Session, app: Application) -> list[str]:
    return [e.kind for e in db.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id))]


def test_workdays_skip_weekends() -> None:
    assert followup.workdays_since(datetime(2026, 12, 7, 10, tzinfo=UTC), NOW) == 7
    assert followup.workdays_since(datetime(2026, 12, 8, 10, tzinfo=UTC), NOW) == 6


def test_sends_once_without_attachments(env: dict[str, Any]) -> None:
    app = _app(env, days=9)
    assert _run(env) == ["hr@acmefinta.it"] and env["mail"].sent[0]["attachments"] == []
    assert _run(env) == ["hr@acmefinta.it"]  # mai un secondo
    assert "sollecito_inviato" in _kinds(env["db"], app)


def test_waits_seven_working_days_and_ignores_old_ones(env: dict[str, Any]) -> None:
    _app(env, days=8)
    _app(env, days=45)
    assert _run(env) == []


def test_uses_the_address_of_the_send(env: dict[str, Any]) -> None:
    app = _app(env)
    env["db"].add(ApplicationEvent(application_id=app.id, kind="inviata", detail="Email a mario@acmefinta.it"))
    env["db"].commit()
    assert _run(env) == ["mario@acmefinta.it"]


@pytest.mark.parametrize("kwargs", [{"channel": "form"}, {"status": "risposta"}])
def test_only_email_without_reply(env: dict[str, Any], kwargs: dict[str, str]) -> None:
    _app(env, **kwargs)
    assert _run(env) == []


def test_form_application_with_email_in_the_ad_never_sends(env: dict[str, Any]) -> None:
    """«Solo dove c'è un'email del canale»: l'indirizzo dell'annuncio non basta se è partita dal modulo."""
    app = _app(env, channel="form")
    with pytest.raises(followup.FollowupError):
        followup.send_followup(env["db"], app, "Buongiorno")
    assert env["mail"].sent == []


def test_switch_off_sends_nothing(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    _app(env)
    monkeypatch.setattr(gate, "REGISTERED_PIECES", frozenset())
    assert _run(env) == []


def test_asks_not_to_contact_blocks_manual_and_auto(env: dict[str, Any]) -> None:
    app = _app(env)
    env["db"].add(ApplicationEvent(application_id=app.id, kind="risposta_conferma",
                                   detail="Ricevuto: vi preghiamo di non contattarci più."))
    env["db"].commit()
    assert _run(env) == []
    with pytest.raises(followup.FollowupError):
        followup.send_followup(env["db"], app, "Buongiorno")
    assert env["mail"].sent == []


def test_automatic_confirmation_is_not_a_reply(env: dict[str, Any]) -> None:
    app = _app(env)
    env["db"].add(ApplicationEvent(application_id=app.id, kind="risposta_conferma",
                                   detail="Candidatura ricevuta. Non rispondere a questa email."))
    env["db"].commit()
    assert _run(env) == ["hr@acmefinta.it"]


def test_excluded_company_and_blocked_contact(env: dict[str, Any]) -> None:
    db, profile = env["db"], env["profile"]
    _app(env)
    block = CompanyBlock(profile_id=profile.id, name_norm="acme finta", reason="blacklist")
    db.add(block)
    db.commit()
    assert _run(env) == []
    db.delete(block)
    db.add(Contact(profile_id=profile.id, email="hr@acmefinta.it", status="do_not_contact"))
    db.commit()
    assert _run(env) == []


def test_uncertain_delivery_is_never_repeated(env: dict[str, Any]) -> None:
    app = _app(env)
    env["mail"].fail = mailer_mod.DeliveryUncertain()
    assert _run(env) == []
    env["mail"].fail = None
    assert _run(env) == []
    env["db"].refresh(app)
    assert app.followup_sent_at is not None and "sollecito_incerto" in _kinds(env["db"], app)


def test_unreadable_inbox_sends_nothing(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    def down(*a: Any) -> Any:
        raise OSError("imap giù")

    _app(env)
    monkeypatch.setattr(replies, "fetch_inbox", down)
    assert _run(env) == []


def test_payload_has_facts_without_contacts(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.ai import runner
    from tests.fakes.fake_provider import FakeProvider

    fake = FakeProvider([json.dumps(_manual.DRAFT)] * 3)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    profile = env["profile"]
    profile.sheet = {"skills": [{"name": f"Carrello {uuid.uuid4().hex[:4]}"}]}
    followup.draft_followup(env["db"], profile, _app(env))
    assert "Carrello" in json.dumps(fake.calls)
