"""Spec dell'invio §6.6 e §13: in «Da solo», con tutti i pezzi accesi, un'azienda preferita non parte mai senza la
conferma del capo, su nessun canale (modulo, email, referente, spontanea, sollecito). Solo dati finti."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlmodel import Session, select

from searchjob.applications import auto_apply, followup, gate, preview
from searchjob.applications.forms import run as form_run
from searchjob.applications.models import Application
from searchjob.applications.send import send_preview
from searchjob.companies.outreach import approve, enqueue, send_due
from searchjob.companies.preferred import add
from searchjob.notifications.models import Notification
from searchjob.settings.service import update_settings
from tests.applications import test_auto_apply as _auto
from tests.companies import test_outreach as _out

env = _auto.env
_restore_settings = _auto._restore_settings
_engine_on = _auto._engine_on
profile = _out.profile
LATER = _out.NOW + timedelta(hours=1)


@pytest.mark.parametrize("recipient", ["hr@azienda.it", "anna.finta@azienda.it"], ids=["email", "referente"])
def test_email_waits_for_the_boss_then_leaves_on_confirm(env, recipient):  # type: ignore[no-untyped-def]
    db, profile, mail = _auto._ready(env)
    env["job"].data = {**env["job"].data, "apply_email": recipient}
    db.add(env["job"])
    db.commit()
    add(db, profile, name="Azienda S.r.l.")
    [app] = auto_apply.send_due(db, profile)
    assert (app.status, app.reason, mail.sent) == (preview.KIND, gate.PREFERRED, [])
    note = db.exec(select(Notification).where(Notification.profile_id == profile.id)).one()
    assert (note.kind, note.title) == ("pronta", "Candidatura pronta: serve la tua conferma")
    assert "invio_non_riuscito" not in _auto._kinds(db, app)  # non è un errore
    assert auto_apply.send_due(db, profile) == [] and mail.sent == []  # il giro dopo non la manda
    shown = preview.latest(db, app)
    assert shown is not None
    assert send_preview(db, profile, app, shown.id, user_email="capo@example.com").status == "inviata"
    assert len(mail.sent) == 1


def test_waiting_does_not_use_the_daily_cap(env):  # type: ignore[no-untyped-def]
    db, profile, mail = _auto._ready(env)
    update_settings(db, {"auto_apply_daily_cap": 1, "auto_apply_min_vote": 7})
    add(db, profile, name="Azienda")
    other = _auto._job(db, profile, 76)  # dopo la preferita (voto 80) nella coda
    out = {a.job_id: a for a in auto_apply.send_due(db, profile)}
    assert out[env["job"].id].status == preview.KIND and out[other.id].status == "inviata" and len(mail.sent) == 1


def test_after_the_confirm_it_counts_in_the_daily_cap(env):  # type: ignore[no-untyped-def]
    db, profile, mail = _auto._ready(env)
    update_settings(db, {"auto_apply_daily_cap": 1, "auto_apply_min_vote": 7})
    add(db, profile, name="Azienda")
    [app] = auto_apply.send_due(db, profile)
    shown = preview.latest(db, app)
    assert shown is not None
    assert send_preview(db, profile, app, shown.id, user_email="capo@example.com").status == "inviata"
    other = _auto._job(db, profile, 90)
    assert auto_apply.send_due(db, profile) == [] and len(mail.sent) == 1  # tetto di 1 già usato oggi
    assert db.exec(select(Application).where(Application.job_id == other.id)).first() is None


def test_pre_itself_asks_for_the_boss(env):  # type: ignore[no-untyped-def]
    db, profile, _mail = _auto._ready(env)
    add(db, profile, name="Azienda")
    app = Application(profile_id=profile.id, job_id=env["job"].id, channel="email", status=preview.KIND)
    db.add(app)
    db.commit()
    shown = preview.Preview(id=app.id, channel="email", recipient="hr@azienda.it", subject="x", body="x",
                            attachments=["CV.pdf"])
    verdict = gate.pre(db, profile, app, shown)
    assert (verdict.needs_confirmation, gate.may_send(verdict)) == (True, False)


def test_form_is_never_compiled(env, monkeypatch):  # type: ignore[no-untyped-def]
    db, profile, mail = _auto._ready(env)
    env["job"].data = {**env["job"].data, "apply_channel": "form", "apply_url": "https://ats.example/candidati"}
    db.add(env["job"])
    db.commit()
    add(db, profile, name="Azienda")
    calls: list[str] = []

    def _preview(session: Session, prof, app: Application, job):  # type: ignore[no-untyped-def]
        preview.save(session, app, channel="form", recipient="https://ats.example/candidati", subject=None,
                     body="Lettera", attachments=["CV.pdf"], kinds=["cv"])
        return form_run._set(session, app, preview.KIND, None)

    monkeypatch.setattr(form_run, "form_preview", _preview)
    monkeypatch.setattr(form_run, "start_form_application", lambda *a, **kw: calls.append("modulo"))
    [app] = auto_apply.send_due(db, profile)
    assert (app.status, app.reason, calls, mail.sent) == (preview.KIND, gate.PREFERRED, [], [])
    block = gate.final(db, app, [], auto=True)  # ricontrollo subito prima del clic
    assert block is not None and (block.code, block.reason) == ("azienda_preferita", gate.PREFERRED)
    manual = gate.final(db, app, [], auto=False)  # il capo che conferma non è fermato dalle preferite
    assert manual is None  # con I1b, senza campi da controllare, il clic del capo passa


def test_added_after_preparation_does_not_leave(env, monkeypatch):  # type: ignore[no-untyped-def]
    db, profile, mail = _auto._ready(env)
    prepare = auto_apply.quick_apply

    def _then_add(*args, **kwargs):  # type: ignore[no-untyped-def]
        app = prepare(*args, **kwargs)
        add(db, profile, name="Azienda")
        return app

    monkeypatch.setattr(auto_apply, "quick_apply", _then_add)
    [app] = auto_apply.send_due(db, profile)
    assert (app.status, app.reason, mail.sent) == (preview.KIND, gate.PREFERRED, [])


def test_excluded_wins_over_preferred(env):  # type: ignore[no-untyped-def]
    db, profile, mail = _auto._ready(env)
    profile.preferences = {"companies_excluded": ["Azienda"]}
    db.add(profile)
    db.commit()
    add(db, profile, name="Azienda")
    assert auto_apply.send_due(db, profile) == [] and mail.sent == []


def test_empty_list_changes_nothing(env):  # type: ignore[no-untyped-def]
    db, profile, mail = _auto._ready(env)
    [app] = auto_apply.send_due(db, profile)
    assert app.status == "inviata" and len(mail.sent) == 1


@pytest.mark.parametrize("when", ["before", "after"])
def test_spontaneous_by_itself_waits_for_the_boss(db: Session, profile, when):  # type: ignore[no-untyped-def]
    """Modalità C: accodata da sola, anche se l'azienda entra nell'elenco dopo la preparazione."""
    [company] = _out._companies(db, profile, 1)
    if when == "before":
        add(db, profile, company=company)
    [item] = enqueue(db, profile, [company.id], "C", now=_out.NOW)
    if when == "after":
        add(db, profile, company=company)
    sender = _out._Sender()
    assert send_due(db, LATER, send=sender) == 0 and sender.sent == []
    db.refresh(item)
    assert (item.status, item.claimed_at, item.sent_at) == ("draft", None, None)  # fuori dal tetto del giorno
    assert db.exec(select(Notification).where(Notification.profile_id == profile.id)).one().kind == "pronta"
    approve(db, profile, [item.id], now=LATER)  # la conferma del capo
    assert send_due(db, LATER + timedelta(hours=1), send=sender) == 1 and len(sender.sent) == 1


def test_spontaneous_with_empty_list_leaves(db: Session, profile):  # type: ignore[no-untyped-def]
    [company] = _out._companies(db, profile, 1)
    enqueue(db, profile, [company.id], "C", now=_out.NOW)
    assert send_due(db, LATER, send=_out._Sender()) == 1


def test_followup_is_never_sent_alone(env, monkeypatch):  # type: ignore[no-untyped-def]
    db, profile, mail = _auto._ready(env)
    add(db, profile, name="Azienda")
    app = Application(profile_id=profile.id, job_id=env["job"].id, channel="email", status="inviata",
                      sent_at=datetime.now(UTC) - timedelta(days=60))
    db.add(app)
    db.commit()
    monkeypatch.setattr(followup, "draft_followup", lambda s, p, a: "Bozza finta")
    monkeypatch.setattr(followup, "due_followups", lambda s, now: [app])
    assert followup.prepare_due_drafts(db) == 1 and mail.sent == []
