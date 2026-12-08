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
    env["profile"].sheet = {"basics": {"name": "Lucia Finta"}, "work": [{"name": "Logistica Nord"}]}  # non vuoto
    env["db"].add(env["profile"])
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
    read: list[Any] = []
    monkeypatch.setattr(replies, "fetch_inbox", lambda *a: read.append(a) or [])
    monkeypatch.setattr(gate, "REGISTERED_PIECES", frozenset())
    assert _run(env) == [] and read == []  # spento: nemmeno la posta si legge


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
    skill = f"Carrello {uuid.uuid4().hex[:12]}"
    profile.sheet = {"skills": [{"name": skill}], "basics": {
        "name": "Lucia Finta", "email": "lucia.finta@example.com", "phone": "+39 333 1234567",
        "location": {"address": "Via Inventata 12", "city": "Lecco"}}}
    profile.contacts = {"email": "contatto.lucia@example.com", "phone": "+39 347 7654321"}
    followup.draft_followup(env["db"], profile, _app(env))
    sent = json.dumps(fake.calls, ensure_ascii=False)
    assert fake.calls and skill in sent
    for value in ("lucia.finta@example.com", "333 1234567", "Via Inventata", "contatto.lucia@example.com",
                  "347 7654321"):
        assert value not in sent


def test_at_most_three_per_round(env: dict[str, Any]) -> None:
    for i in range(5):
        _app(env, email=f"hr@ditta{i}.it")
    assert len(_run(env)) == followup.AUTO_PER_ROUND


def test_pace_per_site(env: dict[str, Any]) -> None:
    _app(env, email="hr@stessosito.it")
    _app(env, email="selezione@stessosito.it")
    assert len(_run(env)) == 1
    assert len(_run(env)) == 1  # il secondo aspetta il suo turno anche al giro dopo


@pytest.mark.parametrize("change", ["preferita", "truffa"])
def test_preferred_and_scam_rechecked_right_before_sending(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch,
                                                           change: str) -> None:
    """§6.6: l'azienda può diventare preferita (o l'annuncio sospetto) mentre si scrive la bozza."""
    from searchjob import companies
    from searchjob.jobs.models import JobMatch

    app = _app(env)

    def draft(session: Session, profile: Any, current: Application) -> str:
        if change == "preferita":
            monkeypatch.setattr(companies, "preferred", lambda *a: True)
        else:
            session.add(JobMatch(job_id=app.job_id, profile_id=app.profile_id, score=80, scam_flags=["iban"]))
            session.commit()
        return "Buongiorno, le scrivo per la candidatura."

    monkeypatch.setattr(followup, "draft_followup", draft)
    assert _run(env) == []
    env["db"].refresh(app)
    assert app.followup_draft and app.followup_sent_at is None  # resta il clic del capo


def test_switched_off_while_drafting_sends_nothing(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """Revisione I11: il capo spegne «Da solo» da un'altra richiesta mentre l'AI scrive la bozza: il sollecito non
    parte, la bozza resta per il clic del capo."""
    from searchjob.core.db import engine

    app = _app(env)

    def draft(session: Session, profile: Any, current: Application) -> str:
        with Session(engine) as other:
            update_settings(other, {"auto_apply": False}, log=False)
        return "Buongiorno, le scrivo per la candidatura."

    monkeypatch.setattr(followup, "draft_followup", draft)
    assert _run(env) == []
    env["db"].refresh(app)
    assert app.followup_draft and app.followup_sent_at is None


def test_empty_profile_sends_no_followup_by_itself(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """§13: con il profilo vuoto «Da solo» non scrive (niente token) e non invia; il clic del capo resta com'era."""
    db, profile = env["db"], env["profile"]
    profile.sheet = {}
    db.add(profile)
    db.commit()
    app = _app(env)
    drafted: list[Any] = []
    monkeypatch.setattr(followup, "draft_followup", lambda *a: drafted.append(a) or "Buongiorno")
    assert _run(env) == [] and drafted == []
    followup.send_followup(db, app, "Buongiorno, le scrivo per la candidatura.")  # a mano: parte
    assert [m["to"] for m in env["mail"].sent] == ["hr@acmefinta.it"]


def test_no_draft_for_who_must_not_be_written(env: dict[str, Any]) -> None:
    db = env["db"]
    app = _app(env)
    db.add(CompanyBlock(profile_id=env["profile"].id, name_norm="acme finta", reason="blacklist"))
    db.commit()
    assert followup.prepare_due_drafts(db) == 0
    db.refresh(app)
    assert app.followup_draft is None and "sollecito_non_riuscito" not in _kinds(db, app)
