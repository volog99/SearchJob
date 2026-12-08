"""Il modulo chiama `gate.final` subito prima del clic (spec dell'invio §6.1): senza il sì non si clicca e non si
segna l'invio; «Da solo» lo chiama con `auto=True`. Browser finto: nessun Chromium, nessun sito."""

import contextlib
import json
import tempfile
import uuid
from pathlib import Path
from typing import Any

import pytest
from sqlmodel import Session, select

from searchjob.applications import gate, send
from searchjob.applications.forms import run as form_run
from searchjob.applications.forms.agent import FormResult
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.applications.stops import Block
from searchjob.core import files
from searchjob.core.vault import vault
from searchjob.jobs.models import Job, JobPosting
from searchjob.models import User
from searchjob.profiles.models import Profile

FILLED = [gate.Filled("telefono", "333 123 4567", "profilo", "profilo.telefono")]


# «Da solo» acceso come dopo I11 (fixture in conftest): i casi con auto=True arrivano al cancello
pytestmark = pytest.mark.usefixtures("auto_send_on")


@pytest.fixture()
def env(db: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.setattr(files, "FILES_DIR", tmp_path / "files")
    vault.reset()
    vault.setup("password-test")  # il CV inviato si salva cifrato (R10a)

    def fake_files(_s: Session, _p: Profile, _j: Job) -> dict[str, str]:
        folder = Path(tempfile.mkdtemp(dir=tmp_path))
        (folder / "CV.pdf").write_bytes(b"%PDF-1.4 finto")
        return {"cv": str(folder / "CV.pdf")}

    monkeypatch.setattr(form_run, "prepare_files", fake_files)

    class _Browser:
        def close(self) -> None: ...

    class _Page:
        def set_default_timeout(self, ms: int) -> None: ...

    monkeypatch.setattr("playwright.sync_api.sync_playwright", lambda: contextlib.nullcontext(object()))
    monkeypatch.setattr(form_run, "launch_chromium", lambda p: _Browser())
    monkeypatch.setattr(form_run, "new_page", lambda browser: _Page())
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name=f"Modulo {uuid.uuid4().hex[:12]}")  # type: ignore[union-attr]
    db.add(p)
    db.flush()
    job = Job(profile_id=p.id, status="pronto", data={"title": "Magazziniere", "company": "Ditta Finta",
                                                       "apply_channel": "form", "apply_url": "https://ats.example/1"})
    db.add(job)
    db.flush()
    app = Application(profile_id=p.id, job_id=job.id, channel="form", status="in_compilazione")
    db.add(app)
    db.commit()
    return {"db": db, "app": app}


def _clicks_if_allowed(monkeypatch: pytest.MonkeyPatch) -> list[bool]:
    clicked: list[bool] = []

    def open_and_fill(page: Any, url: str, builder: Any, *, files: dict, submit: bool, before_submit: Any,
                      before_advance: Any, **_k: Any) -> Any:  # noqa: ARG001 - il cancello prima di «Avanti» (I4b)
        if (block := before_submit(FILLED)) is not None:
            return FormResult("serve_intervento", block.reason, [], {}, code=block.code)
        clicked.append(True)
        return FormResult("inviata", None, [], {"CV": "cv"})

    monkeypatch.setattr(form_run, "open_and_fill", open_and_fill)
    return clicked


def _kinds(db: Session, app: Application) -> list[str]:
    return [e.kind for e in db.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id))]


def test_no_from_the_gate_means_no_click_and_no_submit_mark(env: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    clicked = _clicks_if_allowed(monkeypatch)
    asked: list[tuple[list[gate.Filled], bool]] = []

    def final(session: Session, app: Application, filled: list[gate.Filled], *, auto: bool) -> Block | None:
        asked.append((filled, auto))
        return Block("selezionatore", "Il Selezionatore ferma l'invio (voto 5/10): risposta vaga")

    monkeypatch.setattr(form_run.gate, "final", final)
    app = form_run.run_form(env["db"], env["app"], True)
    assert clicked == [] and asked == [(FILLED, False)]
    assert app.status == "serve_intervento" and "Selezionatore" in (app.reason or "")
    assert "invio_in_corso" not in _kinds(env["db"], app)  # niente segno d'invio: si può riprovare


def test_yes_from_the_gate_marks_and_clicks(env: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    clicked = _clicks_if_allowed(monkeypatch)
    monkeypatch.setattr(form_run.gate, "final", lambda session, app, filled, *, auto: None)
    app = form_run.run_form(env["db"], env["app"], True)
    assert clicked == [True] and app.status == "inviata"
    assert "invio_in_corso" in _kinds(env["db"], app)


def test_auto_send_reaches_the_gate_as_auto(env: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    _clicks_if_allowed(monkeypatch)
    seen: list[bool] = []
    monkeypatch.setattr(form_run.gate, "final", lambda session, app, filled, *, auto: seen.append(auto))
    queued: list[dict] = []
    monkeypatch.setattr(form_run.tasks, "submit", lambda name, payload: queued.append(payload))
    db, app = env["db"], env["app"]
    job = db.get(Job, app.job_id)
    form_run.start_form_application(db, app, job, submit=True, auto=True)
    assert queued[-1]["auto"] is True
    app.status = "in_compilazione"
    db.add(app)
    db.commit()
    form_run.run_form_task(queued[-1])
    assert seen == [True]


@pytest.mark.parametrize(("payload_auto", "expected"), [({}, True), ({"auto": False}, False), ({"auto": True}, True)])
def test_a_task_that_does_not_say_who_sends_is_treated_as_auto(env: Any, monkeypatch: pytest.MonkeyPatch,
                                                               payload_auto: dict, expected: bool) -> None:
    """Nel dubbio (lavoro accodato senza `auto`, per esempio prima di questa versione) vale il cancello più severo."""
    _clicks_if_allowed(monkeypatch)
    seen: list[bool] = []
    monkeypatch.setattr(form_run.gate, "final", lambda session, app, filled, *, auto: seen.append(auto))
    app = env["app"]
    form_run.run_form_task({"application_id": str(app.id), "submit": True, "url": None, **payload_auto})
    assert seen == [expected]


def test_manual_start_says_it_is_not_auto(env: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    queued: list[dict] = []
    monkeypatch.setattr(form_run.tasks, "submit", lambda name, payload: queued.append(payload))
    db, app = env["db"], env["app"]
    form_run.start_form_application(db, app, db.get(Job, app.job_id), submit=True)
    assert queued[-1]["auto"] is False  # «Conferma» o approvazione: il capo ha deciso


@pytest.mark.parametrize(("user", "expected"), [(send.AUTO_USER, True), ("capo@example.com", False)])
def test_send_preview_carries_who_sends_into_the_form_task(env: Any, monkeypatch: pytest.MonkeyPatch, user: str,
                                                           expected: bool) -> None:
    """Dalla «Conferma» (o da «Da solo») fino al payload del lavoro del modulo, che `gate.final` legge."""
    from searchjob.applications import preview as preview_mod

    queued: list[dict] = []
    monkeypatch.setattr(form_run.tasks, "submit", lambda name, payload: queued.append(payload))
    monkeypatch.setattr(send, "_limit_reason", lambda *a, **k: None)  # i limiti del giorno hanno i loro test
    db, app = env["db"], env["app"]
    app.status = preview_mod.KIND
    preview_mod.save(db, app, channel="form", recipient="https://ats.example/1", subject=None, body="Lettera.",
                     attachments=["CV.pdf"], kinds=["cv"])
    db.add(app)
    db.commit()
    shown = preview_mod.latest(db, app)
    assert shown is not None
    out = send.send_preview(db, db.get(Profile, app.profile_id), app, shown.id, user_email=user)
    assert out.status == "in_compilazione" and queued and queued[-1]["auto"] is expected


def test_only_da_solo_is_auto() -> None:
    assert send.AUTO_USER == "Da solo"
    assert send.is_auto("Da solo") and not send.is_auto("capo@example.com") and not send.is_auto("")


def test_rewritten_letter_replaces_only_the_letter_file(env: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """Lettera rifatta dopo il Selezionatore (§4.7), canale modulo: stesso CV, PDF della lettera nuovo e cifrato."""
    db, app = env["db"], env["app"]
    db.add(ApplicationEvent(application_id=app.id, kind="file_approvati",
                            detail=json.dumps({"cv": ["forms/x/cv-CV.pdf", "CV.pdf"],
                                               "lettera": ["forms/x/lettera-Lettera.pdf", "Lettera.pdf"]})))
    db.commit()
    monkeypatch.setattr(form_run, "html_to_pdf", lambda html: b"%PDF-1.4 finto")
    from searchjob.core.vault import vault

    vault.reset()
    vault.setup("password-test")  # i file della candidatura sono cifrati
    form_run.replace_letter(db, db.get(Profile, app.profile_id), app,
                            JobPosting(title="Magazziniere", company="Ditta Finta"),
                            ["Gentili responsabili,", "lettera rifatta."])
    latest = json.loads(form_run._approved_event(db, app).detail)  # type: ignore[union-attr]
    assert latest["cv"] == ["forms/x/cv-CV.pdf", "CV.pdf"] and latest["lettera"][1] == "Lettera.pdf"
    assert latest["lettera"][0] != "forms/x/lettera-Lettera.pdf"
    assert files.read_file(latest["lettera"][0]) == b"%PDF-1.4 finto"


def test_rewritten_letter_without_a_letter_file_changes_nothing(env: Any) -> None:
    db, app = env["db"], env["app"]
    form_run.replace_letter(db, db.get(Profile, app.profile_id), app, JobPosting(title="X"), ["Testo."])
    assert form_run._approved_event(db, app) is None
