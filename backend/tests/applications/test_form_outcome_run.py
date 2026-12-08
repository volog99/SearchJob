"""Esito collegato a `run_form` (spec dell'invio automatico §4.6, §6.2): verdetto salvato al clic, «incerto» avvisa
e non lascia mai partire un secondo tentativo automatico. Browser finti di `test_form_run_replay.py`."""

from typing import Any

import pytest
from sqlmodel import Session, select

from searchjob.applications import gate
from searchjob.applications.forms import outcome
from searchjob.applications.forms import run as form_run
from searchjob.applications.forms.agent import FormResult
from searchjob.applications.forms.replay import ReplayResult
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.notifications.models import Notification
from tests.applications import test_form_run_replay as base
from tests.applications.test_form_run_replay import _app, _claim_active, _kinds

env = base.env  # la fixture del file vicino: browser e ricetta finti

NONE = outcome.Evidence(page=False, request=False, email=None)
PAGE = outcome.Evidence(page=True, request=False, email=None)


def _replays(evidence: outcome.Evidence | None, *, code: str | None = None, reason: str | None = None) -> Any:
    def run(**hooks: Any) -> ReplayResult:
        hooks["on_advance"](0, True)
        assert hooks["before_submit"]([]) is None  # scrive `invio_in_corso`: il clic parte
        return ReplayResult(submitted=True, step=2, reason=reason, code=code, evidence=evidence)  # type: ignore[arg-type]
    return run


def _fills(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch, result: FormResult) -> None:
    def fill(*_a: Any, before_submit: Any, **_k: Any) -> FormResult:
        env["fake"].fills += 1
        assert before_submit([]) is None
        return result
    monkeypatch.setattr(form_run, "open_and_fill", fill)


def _again(db: Session, app: Application) -> Application:
    """Un task nuovo sulla stessa candidatura (riaccodato, «Riprova» del task): ricomincia la compilazione."""
    app.status = "in_compilazione"
    db.add(app)
    db.add(ApplicationEvent(application_id=app.id, kind="in_compilazione"))
    db.commit()
    return app


def _noted(db: Session, app: Application) -> bool:
    return db.exec(select(Notification).where(Notification.link == f"/candidature?app={app.id}",
                                              Notification.title == "Invio da verificare")).first() is not None


def test_one_signal_is_sent_and_waits_for_the_email(env: dict[str, Any]) -> None:
    db, fake = env["db"], env["fake"]
    fake.replay_does = _replays(PAGE)
    app = form_run.run_form(db, _app(env), True, auto=True)
    assert app.status == "inviata" and app.sent_at is not None and app.outcome == "in_attesa"
    assert app.sent_by == "da_solo" and not _noted(db, app)


def test_no_signal_after_the_click_is_uncertain_and_never_retried(env: dict[str, Any]) -> None:
    """Il sito rifiuta dopo il clic (v3, controllo invisibile): incerto, avviso, mai un secondo tentativo da solo."""
    db, fake = env["db"], env["fake"]
    fake.replay_does = _replays(NONE)
    app = form_run.run_form(db, _app(env), True, auto=True)
    assert app.status == "inviata" and app.outcome == "incerto" and _noted(db, app)
    assert _claim_active(db, app)  # forse arrivata: l'azienda resta occupata
    again = form_run.run_form(db, _again(db, app), True, auto=True)
    assert (fake.launched, fake.prepared, fake.replays) == (1, 1, 1)  # nessun browser, nessun file, nessuna corsa
    assert again.status == "serve_intervento" and again.outcome == "incerto"


def test_the_filled_form_saves_the_outcome_too(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """Il modulo compilato senza ricetta (anche l'invio confermato dal capo): stesso esito, mai dal solo testo."""
    db, fake = env["db"], env["fake"]
    _fills(env, monkeypatch, FormResult("inviata", clicked=True, evidence=NONE))
    app = form_run.run_form(db, _app(env), True, auto=False)
    assert app.status == "inviata" and app.outcome == "incerto" and _noted(db, app) and app.sent_by == "capo"
    form_run.run_form(db, _again(db, app), True, auto=True)
    assert fake.fills == 1 and fake.launched == 1


def test_a_filled_form_without_evidence_is_uncertain(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    _fills(env, monkeypatch, FormResult("inviata", clicked=True))
    app = form_run.run_form(env["db"], _app(env), True, auto=False)
    assert app.outcome == "incerto"


@pytest.mark.parametrize("path", ["replay", "fill"])
def test_a_challenge_opened_by_the_click_is_uncertain(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch,
                                                     path: str) -> None:
    db, fake = env["db"], env["fake"]
    reason = "Il modulo ha un CAPTCHA: completalo tu"
    if path == "replay":
        fake.replay_does = _replays(NONE, code="captcha", reason=reason)
    else:
        monkeypatch.setattr(gate, "auto_send_enabled", lambda _s: False)  # senza ricetta: modulo compilato
        _fills(env, monkeypatch, FormResult("serve_intervento", reason, clicked=True, code="captcha", evidence=NONE))
    app = form_run.run_form(db, _app(env), True, auto=True)
    assert app.status == "serve_intervento" and app.outcome == "incerto" and (app.reason or "").startswith(reason)
    assert app.sent_at is not None  # il clic è partito: conta nel tetto del giorno e nel ritmo
    assert (app.sent_by, app.stop_code) == ("da_solo", "captcha")  # chi ha cliccato e perché si è fermata
    assert "verifica sul sito" in (app.reason or "") and _claim_active(db, app)
    form_run.run_form(db, _again(db, app), True, auto=True)
    assert fake.launched == 1  # mai un secondo tentativo


def test_a_crash_after_the_click_is_uncertain(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db = env["db"]

    def boom(*_a: Any, before_submit: Any, **_k: Any) -> FormResult:
        assert before_submit([]) is None
        raise RuntimeError("guasto finto")

    monkeypatch.setattr(form_run, "open_and_fill", boom)
    app = _app(env)
    payload = {"application_id": str(app.id), "submit": True, "url": None, "auto": False}
    assert form_run.run_form_task(payload) == {"status": "serve_intervento"}
    db.expire_all()
    stored = db.get(Application, app.id)
    assert stored is not None and stored.outcome == "incerto" and "RuntimeError" not in (stored.reason or "")
    assert stored.sent_at is not None  # dopo `invio_in_corso`: conta nel tetto
    assert (stored.sent_by, stored.stop_code) == ("capo", "esito_incerto")


def test_a_crash_after_a_committing_advance_without_click_keeps_sent_at_empty(env: dict[str, Any]) -> None:
    """Falso positivo: un «Avanti» prudente senza clic su «Invia» è incerto, ma non è un invio per il tetto."""
    db = env["db"]
    app = _app(env)
    db.add(ApplicationEvent(application_id=app.id, kind="percorso_avviato"))
    db.commit()
    form_run.run_form_task({"application_id": str(app.id), "submit": True, "url": None, "auto": True})
    db.expire_all()
    stored = db.get(Application, app.id)
    assert stored is not None and stored.outcome == "incerto" and stored.sent_at is None and stored.sent_by is None


def test_a_stop_before_the_click_leaves_no_outcome(env: dict[str, Any]) -> None:
    """Falso positivo: fermato dal cancello prima del clic → nessun esito, l'invio automatico resta possibile."""
    db = env["db"]
    app = form_run.run_form(db, _app(env), True, auto=False)  # il modulo finto si ferma: campi a mano
    assert app.status == "serve_intervento" and app.outcome is None and "esito" not in _kinds(db, app)
    assert app.sent_by is None and app.stop_code is not None  # fermata prima del clic: nessuno l'ha inviata
