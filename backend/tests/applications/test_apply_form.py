"""Candidatura via form nel flusso «Candidatura veloce» (finto ATS locale, nessun sito reale)."""

import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from sqlmodel import Session, select

from searchjob.applications.forms import run as form_run
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.applications.quick_apply import quick_apply
from searchjob.core import files, tasks
from searchjob.core.config import settings
from searchjob.core.vault import vault
from searchjob.jobs.models import Job, JobMatch
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.settings.service import get_settings, update_settings
from tests.applications.clicks import apply_and_send

pytestmark = pytest.mark.browser


@pytest.fixture()
def env(db: Session, server: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_URLS", True)  # il finto ATS è su 127.0.0.1
    monkeypatch.setattr(files, "FILES_DIR", tmp_path / "files")
    def fake_files(_session: Session, _profile: Profile, _job: Job) -> dict[str, str]:
        folder = Path(tempfile.mkdtemp(dir=tmp_path))  # come la vera: una cartella nuova a ogni chiamata
        (folder / "CV.pdf").write_bytes(b"%PDF-1.4 finto")
        return {"cv": str(folder / "CV.pdf")}

    monkeypatch.setattr(form_run, "prepare_files", fake_files)
    monkeypatch.setattr(form_run, "prepare_form_material", lambda s, p, j: (fake_files(s, p, j), ["Lettera finta."]))
    vault.reset()
    vault.setup("password-test")
    update_settings(db, {"daily_apply_cap": None, "min_apply_score": None})
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name="Lucia Verdi", apply_mode="manuale",  # type: ignore[union-attr]
                      sheet={"basics": {"name": "Lucia Verdi", "phone": "+39 333 0000000"}},
                      contacts={"email": "candidature.finte@example.com"})
    db.add(profile)
    db.commit()
    return {"db": db, "profile": profile, "server": server}


def _job(env: dict[str, Any], page: str, score: int = 80) -> Job:
    db = env["db"]
    url = page if page.startswith("http") else f"{env['server']}/{page}"
    job = Job(profile_id=env["profile"].id, source="ats", url=url,
              data={"title": "Magazziniere", "company": "Acme Finta", "apply_channel": "form", "apply_url": url})
    db.add(job)
    db.commit()
    db.add(JobMatch(job_id=job.id, profile_id=env["profile"].id, score=score))
    db.commit()
    return job


def _run_tasks(db: Session) -> None:
    tasks.run_pending(ignore_schedule=True)
    db.expire_all()


def test_form_channel_queues_task_and_sends(env: dict[str, Any]) -> None:
    db, profile = env["db"], env["profile"]
    preview = quick_apply(db, profile, _job(env, "greenhouse.html").id)
    assert preview.channel == "form" and preview.status == "anteprima"  # nessun browser prima di «Conferma»
    app = apply_and_send(db, profile, preview.job_id)
    assert app.status == "in_compilazione"
    _run_tasks(db)
    app = db.get(Application, app.id)
    assert app.status == "inviata" and app.sent_at is not None, app.reason  # type: ignore[union-attr]
    kinds = [e.kind for e in db.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id))]
    assert "inviata" in kinds and "invio_in_corso" in kinds


def test_portal_domain_needs_manual_send(env: dict[str, Any]) -> None:
    db, profile = env["db"], env["profile"]
    update_settings(db, {"portals": {"linkedin": True}})  # anche se attivato: in questa fase niente automazione
    app = quick_apply(db, profile, _job(env, "https://www.linkedin.com/jobs/view/123/").id)
    assert app.status == "serve_intervento" and "portale" in (app.reason or "").lower()
    update_settings(db, {"portals": None})


def test_approval_mode_ready_then_confirm(env: dict[str, Any]) -> None:
    db, profile = env["db"], env["profile"]
    profile.apply_mode = "approvazione"
    db.add(profile)
    db.commit()
    job = _job(env, "greenhouse.html")
    app = quick_apply(db, profile, job.id)
    _run_tasks(db)
    app = db.get(Application, app.id)
    assert app.status == "pronta" and app.sent_at is None  # type: ignore[union-attr]
    again = quick_apply(db, profile, job.id, confirmed=True)
    assert again.status == "in_compilazione"
    _run_tasks(db)
    assert db.get(Application, app.id).status == "inviata"  # type: ignore[union-attr]


def test_daily_cap_and_minimum_score(env: dict[str, Any]) -> None:
    db, profile = env["db"], env["profile"]
    db.add(Application(profile_id=profile.id, job_id=_job(env, "lever.html").id, status="inviata",
                       sent_at=datetime.now(UTC)))
    db.commit()
    update_settings(db, {"daily_apply_cap": 1})
    blocked = quick_apply(db, profile, _job(env, "greenhouse.html").id)
    assert blocked.status == "serve_intervento" and "limite" in (blocked.reason or "").lower()
    update_settings(db, {"daily_apply_cap": 100, "min_apply_score": 90})
    low = quick_apply(db, profile, _job(env, "multistep.html", score=60).id)
    assert low.status == "serve_intervento" and "punteggio" in (low.reason or "").lower()
    update_settings(db, {"daily_apply_cap": None, "min_apply_score": None})  # vuoto = i limiti di serie (§6.3, 2A)
    assert (get_settings(db).daily_apply_cap, get_settings(db).min_apply_score) == (3, 75)


def test_crash_midform_recoverable_no_double_send(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db, profile = env["db"], env["profile"]
    app = apply_and_send(db, profile, _job(env, "greenhouse.html").id)
    # il processo si era fermato dopo il clic su «Invia»: c'è l'evento ma non l'esito
    db.add(ApplicationEvent(application_id=app.id, kind="invio_in_corso"))
    db.commit()
    called: list[bool] = []
    monkeypatch.setattr(form_run, "fill_form", lambda *a, **k: called.append(True))
    _run_tasks(db)
    app = db.get(Application, app.id)
    assert called == [] and app.status == "serve_intervento"  # type: ignore[union-attr]
    assert "verifica" in (app.reason or "").lower()  # type: ignore[union-attr]


def test_stale_form_application_can_restart(env: dict[str, Any]) -> None:
    db, profile = env["db"], env["profile"]
    job = _job(env, "greenhouse.html")
    app = apply_and_send(db, profile, job.id)
    app.updated_at = datetime(2026, 1, 1, tzinfo=UTC)  # task perso da molto tempo
    db.add(app)
    db.commit()
    db.exec(__import__("sqlmodel").delete(tasks.Task))  # type: ignore[call-overload]
    db.commit()
    again = apply_and_send(db, profile, job.id)
    assert again.id == app.id and again.status == "in_compilazione"
    _run_tasks(db)
    assert db.get(Application, app.id).status == "inviata"  # type: ignore[union-attr]


def test_screenshots_saved_encrypted(env: dict[str, Any]) -> None:
    db, profile = env["db"], env["profile"]
    app = apply_and_send(db, profile, _job(env, "captcha.html").id)
    _run_tasks(db)
    shots = db.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id,
                                                   ApplicationEvent.screenshot != None)).all()  # noqa: E711
    assert shots
    raw = (files.FILES_DIR / shots[0].screenshot).read_bytes()  # type: ignore[operator]
    assert not raw.startswith(b"\x89PNG") and files.read_file(shots[0].screenshot)[:4] == b"\x89PNG"  # type: ignore[arg-type]
    assert db.get(Application, app.id).status == "serve_intervento"  # type: ignore[union-attr]
    apply_and_send(db, profile, app.job_id)  # nuovo tentativo: le immagini del primo restano
    _run_tasks(db)
    again = db.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id,
                                                   ApplicationEvent.screenshot != None)).all()  # noqa: E711
    assert len(again) > len(shots) and len({e.screenshot for e in again}) == len(again)
    assert uuid.UUID(str(app.id))


def test_temp_files_deleted_after_form(env: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db, profile = env["db"], env["profile"]
    folder = tmp_path / "temporanea"
    folder.mkdir()
    (folder / "CV.pdf").write_bytes(b"%PDF-1.4 finto")
    monkeypatch.setattr(form_run, "prepare_form_material", lambda session, p, job: ({"cv": str(folder / "CV.pdf")}, ["Lettera finta."]))
    apply_and_send(db, profile, _job(env, "greenhouse.html").id)
    _run_tasks(db)
    assert not folder.exists()  # CV e lettera in chiaro non restano sul disco


def test_events_and_screenshot_api(client, superuser_token_headers, normal_user_token_headers, db: Session,  # type: ignore[no-untyped-def]
                                   tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(files, "FILES_DIR", tmp_path / "files")
    vault.reset()
    vault.setup("password-test")
    h = superuser_token_headers
    pid = client.post(f"{settings.API_V1_STR}/profiles/", json={"name": f"Registro {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    job = Job(profile_id=uuid.UUID(pid), data={"title": "X"})
    db.add(job)
    db.commit()
    app = Application(profile_id=uuid.UUID(pid), job_id=job.id, status="pronta", followup_draft="Bozza")
    db.add(app)
    db.commit()
    path = files.save_file(f"screenshots/{app.id}/00.png", b"\x89PNG finto", encrypted=True)
    event = ApplicationEvent(application_id=app.id, kind="screenshot", screenshot=path)
    db.add_all([event, ApplicationEvent(application_id=app.id, kind="pronta", detail="Modulo compilato")])
    db.commit()
    api = settings.API_V1_STR
    events = client.get(f"{api}/applications/{app.id}/events", headers=h).json()
    assert {e["kind"] for e in events} == {"screenshot", "pronta"} and "screenshot" in events[0]
    shot = client.get(f"{api}/application-events/{event.id}/screenshot", headers=h)
    assert shot.status_code == 200 and shot.content == b"\x89PNG finto" and shot.headers["content-type"] == "image/png"
    assert shot.headers["cache-control"] == "no-store"  # dati personali: mai nella cache del browser
    assert client.get(f"{api}/application-events/{event.id}/screenshot", headers=normal_user_token_headers).status_code == 404
    listed = client.get(f"{api}/profiles/{pid}/applications", headers=h).json()[0]
    assert listed["followup_draft"] == "Bozza" and "interview_at" in listed and "status_manual" in listed


def test_prepare_files_leaves_nothing_when_letter_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace

    from searchjob.cv.fidelity import FidelityError

    def letter_fails(*a: Any, **k: Any) -> Any:
        raise FidelityError([])
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(form_run, "tailor_cv", lambda *a, **k: SimpleNamespace(sheet={}, report={}))
    monkeypatch.setattr(form_run, "get_settings", lambda session: SimpleNamespace(privacy_clause="automatica"))
    monkeypatch.setattr(form_run, "generate_cv", lambda *a, **k: SimpleNamespace(pdf_document_id="d"))
    monkeypatch.setattr(form_run, "read_file", lambda path: b"%PDF-1.4 finto")
    monkeypatch.setattr(form_run, "write_letter", letter_fails)
    monkeypatch.setattr(form_run, "_variants", lambda *a: {})
    session = SimpleNamespace(get=lambda model, key: SimpleNamespace(archive_name="CV.pdf", storage_path="x"))
    job = SimpleNamespace(data={"title": "Magazziniere"}, raw_text="", id=uuid.uuid4())
    with pytest.raises(FidelityError):
        form_run.prepare_files(session, SimpleNamespace(), job)  # type: ignore[arg-type]
    assert list(tmp_path.iterdir()) == []  # nessun CV in chiaro rimasto sul disco


def test_approval_sends_approved_files_and_risk_still_reviewed(env: dict[str, Any], tmp_path: Path,
                                                                monkeypatch: pytest.MonkeyPatch) -> None:
    db, profile = env["db"], env["profile"]
    profile.apply_mode = "approvazione"
    db.add(profile)
    db.commit()
    made: list[int] = []

    def versioned(_s: Session, _p: Profile, _j: Job) -> dict[str, str]:
        made.append(1)
        folder = Path(tempfile.mkdtemp(dir=tmp_path))
        (folder / "CV.pdf").write_bytes(f"%PDF-1.4 versione {len(made)}".encode())
        return {"cv": str(folder / "CV.pdf")}
    used: list[bytes] = []
    real_fill = form_run.fill_form

    def spy(page: Any, builder: Any, *, files: dict[str, str], **kw: Any) -> Any:
        used.append(Path(files["cv"]).read_bytes())
        return real_fill(page, builder, files=files, **kw)
    monkeypatch.setattr(form_run, "prepare_files", versioned)
    monkeypatch.setattr(form_run, "fill_form", spy)
    job = _job(env, "greenhouse.html")
    app = quick_apply(db, profile, job.id)
    _run_tasks(db)
    quick_apply(db, profile, job.id, confirmed=True)
    _run_tasks(db)
    assert db.get(Application, app.id).status == "inviata"  # type: ignore[union-attr]
    assert len(made) == 1 and used == [b"%PDF-1.4 versione 1"] * 2  # si invia ciò che è stato approvato

    risky = _job(env, "lever.html")
    match = db.get(JobMatch, risky.id)
    match.scam_flags = ["pagamento richiesto"]  # type: ignore[union-attr]
    db.add(match)
    db.commit()
    first = quick_apply(db, profile, risky.id)
    assert first.status == "serve_intervento"
    quick_apply(db, profile, risky.id, accept_risk=True, confirmed=True)
    _run_tasks(db)
    assert db.get(Application, first.id).status != "inviata"  # type: ignore[union-attr]  # prima la revisione «pronta»


def test_temp_files_deleted_even_without_browser(env: dict[str, Any], tmp_path: Path,
                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    """Senza Playwright il tentativo fallisce, ma CV e lettera in chiaro non restano sul disco (analisi S17)."""
    import sys

    db, profile = env["db"], env["profile"]
    folder = tmp_path / "temporanea"
    folder.mkdir()
    (folder / "CV.pdf").write_bytes(b"%PDF-1.4 finto")
    monkeypatch.setattr(form_run, "prepare_form_material", lambda session, p, job: ({"cv": str(folder / "CV.pdf")}, ["Lettera finta."]))
    monkeypatch.setitem(sys.modules, "playwright.sync_api", None)  # l'import fallisce come se mancasse
    apply_and_send(db, profile, _job(env, "greenhouse.html").id)
    _run_tasks(db)
    assert not folder.exists()


def test_closed_portal_stops_application_with_clear_message() -> None:
    from searchjob.applications.forms.run import _blocked

    reason = _blocked("https://www.infojobs.it/bergamo/mulettista/of-i7a1b2c")
    assert reason == "InfoJobs Italia ha chiuso a fine 2025: candidatura non possibile"
    assert _blocked("https://azienda.example/lavora") is None
