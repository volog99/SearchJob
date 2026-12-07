"""Esito salvato di un invio (spec dell'invio automatico §4.6 «Modello»): `Application.outcome`, notifica di
«incerto», periodico dei 30 minuti con l'email di conferma e blocco di ogni nuovo invio automatico."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, cast

import pytest
from sqlmodel import Session, select

from searchjob.applications import gate, sent_outcome
from searchjob.applications.forms.outcome import Evidence
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.applications.stops import stop
from searchjob.core.config import settings
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.notifications.models import Notification
from searchjob.profiles.models import Profile

NOW = datetime(2026, 12, 7, 10, 0, tzinfo=UTC)


@pytest.fixture()
def profile(db: Session) -> Profile:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    row = Profile(owner_id=owner.id, name="", sheet={})  # profilo vuoto: l'esito non legge nulla del profilo
    db.add(row)
    db.commit()
    return row


def _sent(db: Session, profile: Profile, *, minutes_ago: float = 1, data: dict[str, Any] | None = None) -> Application:
    job = Job(profile_id=profile.id, source="ats", url="https://lavora.ditta-finta.example/candidati",
              data=data if data is not None else {"title": "Magazziniere", "company": "Ditta Finta"})
    db.add(job)
    db.commit()
    sent_at = NOW - timedelta(minutes=minutes_ago)
    app = Application(profile_id=profile.id, job_id=job.id, status="inviata", channel="form", sent_at=sent_at)
    db.add(app)
    db.commit()
    db.add(ApplicationEvent(application_id=app.id, kind="invio_in_corso", created_at=sent_at))
    db.commit()
    return app


def _notes(db: Session, app: Application) -> list[Notification]:
    return list(db.exec(select(Notification).where(Notification.link == f"/candidature?app={app.id}")))


@pytest.mark.parametrize(("page", "req", "expected"), [
    (True, True, "confermata"), (True, False, "in_attesa"), (False, True, "in_attesa"), (False, False, "incerto")])
def test_the_outcome_is_saved_on_the_application(db: Session, profile: Profile, page: bool, req: bool,
                                                 expected: str) -> None:
    app = _sent(db, profile, data={})  # annuncio senza titolo né azienda: nulla si rompe
    assert sent_outcome.record(db, app, Evidence(page=page, request=req, email=None)) == expected
    db.refresh(app)
    assert app.outcome == expected and app.status == "inviata" and app.sent_at is not None  # vale per tetto e ritmo
    assert bool(_notes(db, app)) is (expected == "incerto")  # solo «incerto» chiede al capo


def test_uncertain_notifies_in_italian_without_technical_words(db: Session, profile: Profile) -> None:
    app = _sent(db, profile)
    sent_outcome.record(db, app, Evidence(page=False, request=False, email=None))
    [note] = _notes(db, app)
    assert note.kind == "serve_intervento" and "verifica" in (note.body or "")
    assert not any(w in f"{note.title} {note.body}" for w in ("Error", "Exception", "incerto"))


def test_a_confirmation_email_after_the_click_confirms_at_once(db: Session, profile: Profile) -> None:
    app = _sent(db, profile)
    db.add(ApplicationEvent(application_id=app.id, kind="risposta_conferma", created_at=NOW))
    db.commit()
    assert sent_outcome.record(db, app, Evidence(page=False, request=False, email=None)) == "confermata"


def test_an_email_older_than_the_click_is_not_a_confirmation(db: Session, profile: Profile) -> None:
    """Falso positivo: la conferma di una candidatura di prima (stessa riga) non conferma l'invio nuovo."""
    app = _sent(db, profile)
    db.add(ApplicationEvent(application_id=app.id, kind="risposta_conferma", created_at=NOW - timedelta(days=3)))
    db.commit()
    assert sent_outcome.record(db, app, Evidence(page=True, request=False, email=None)) == "in_attesa"


def test_the_arrival_time_of_the_email_counts_not_when_it_is_read(db: Session, profile: Profile) -> None:
    """La posta si legge dopo (ogni ora): conta l'ora di arrivo della mail, che va salvata sull'evento."""
    from searchjob.mail import replies

    app = _sent(db, profile)
    sent_at = app.sent_at
    assert sent_at is not None
    replies._apply(db, app, "conferma", None, "Abbiamo ricevuto il tuo CV", received=sent_at - timedelta(hours=2))
    db.commit()
    assert not sent_outcome.email_arrived(db, app)  # arrivata prima del clic, letta dopo: non conferma
    replies._apply(db, app, "conferma", None, "Abbiamo ricevuto il tuo CV", received=sent_at + timedelta(minutes=3))
    db.commit()
    assert sent_outcome.email_arrived(db, app)
    later = _sent(db, profile)
    replies._apply(db, later, "conferma", None, "Conferma", received=datetime.now(UTC) + timedelta(days=30))
    db.commit()
    [event] = db.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == later.id,
                                                    ApplicationEvent.kind == "risposta_conferma")).all()
    assert sent_outcome._aware(event.created_at) <= datetime.now(UTC)  # una data nel futuro non vale


def test_a_generic_email_from_the_company_is_not_a_confirmation(db: Session, profile: Profile) -> None:
    app = _sent(db, profile)
    db.add(ApplicationEvent(application_id=app.id, kind="risposta_altro", created_at=NOW))
    db.commit()
    assert sent_outcome.record(db, app, Evidence(page=True, request=False, email=None)) == "in_attesa"


def test_the_periodic_settles_waiting_sends_after_30_minutes(db: Session, profile: Profile) -> None:
    fresh, late, mailed = (_sent(db, profile, minutes_ago=m) for m in (10, 31, 31))
    for app in (fresh, late, mailed):
        sent_outcome.record(db, app, Evidence(page=True, request=False, email=None))
    db.add(ApplicationEvent(application_id=mailed.id, kind="risposta_conferma", created_at=NOW - timedelta(minutes=5)))
    db.commit()
    sent_outcome.settle(db, now=NOW)
    for app in (fresh, late, mailed):
        db.refresh(app)
    assert (fresh.outcome, late.outcome, mailed.outcome) == ("in_attesa", "incerto", "confermata")
    assert _notes(db, late) and not _notes(db, fresh) and not _notes(db, mailed)
    sent_outcome.settle(db, now=NOW + timedelta(minutes=30))  # il secondo giro non cambia ciò che è deciso
    db.refresh(mailed)
    db.refresh(late)
    assert (late.outcome, mailed.outcome) == ("incerto", "confermata")


def test_an_error_on_one_send_does_not_stop_the_others(db: Session, profile: Profile,
                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    broken, fine = _sent(db, profile, minutes_ago=31), _sent(db, profile, minutes_ago=31)
    for app in (broken, fine):
        sent_outcome.record(db, app, Evidence(page=True, request=False, email=None))
    real = sent_outcome.email_arrived

    def flaky(session: Session, app: Application) -> bool:
        if app.id == broken.id:
            raise RuntimeError("guasto finto")
        return real(session, app)

    monkeypatch.setattr(sent_outcome, "email_arrived", flaky)
    sent_outcome.settle(db, now=NOW)
    db.refresh(broken)
    db.refresh(fine)
    assert (broken.outcome, fine.outcome) == ("in_attesa", "incerto")


def test_an_email_before_30_minutes_confirms_on_the_next_round(db: Session, profile: Profile) -> None:
    app = _sent(db, profile, minutes_ago=5)
    sent_outcome.record(db, app, Evidence(page=False, request=True, email=None))
    db.add(ApplicationEvent(application_id=app.id, kind="risposta_conferma", created_at=NOW))
    db.commit()
    sent_outcome.settle(db, now=NOW)
    db.refresh(app)
    assert app.outcome == "confermata"


def test_a_stop_for_an_uncertain_outcome_marks_the_application(db: Session, profile: Profile) -> None:
    """Crash o clic dubbio (`stop(…, "esito_incerto", …)`, anche il canale email dopo il DATA): esito incerto."""
    app = _sent(db, profile)
    app = stop(db, app, "esito_incerto", "Verifica sul sito se la candidatura è arrivata")
    assert app.outcome == "incerto" and sent_outcome.blocks_auto(app)
    other = stop(db, _sent(db, profile), "captcha", "Il modulo ha un CAPTCHA: completalo tu")
    assert other.outcome is None and not sent_outcome.blocks_auto(other)


def test_uncertain_blocks_every_new_automatic_send(db: Session, profile: Profile,
                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gate, "REGISTERED_PIECES", gate.REQUIRED_PIECES)  # come dopo I11
    app = _sent(db, profile)
    sent_outcome.record(db, app, Evidence(page=False, request=False, email=None))
    block = gate.final(db, app, [], auto=True)
    assert block is not None and block.code == "esito_incerto" and "decidi tu" in block.reason
    before = gate.pre(db, profile, app, cast(Any, None))  # prima dell'anteprima: nessuna lettura, nessun claim
    assert not gate.may_send(before) and before.code == "esito_incerto"


def test_an_application_without_outcome_is_not_blocked() -> None:
    assert not sent_outcome.blocks_auto(Application(profile_id=uuid.uuid4(), job_id=uuid.uuid4()))
