"""Candidatura via form come task in background: prepara CV e lettera, compila con Playwright, salva gli
screenshot cifrati. I portali (LinkedIn, Indeed, InfoJobs) restano sempre a invio manuale in questa fase."""

import json
import shutil
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from sqlmodel import Session, col, select

from searchjob.ai.runner import AllModelsFailed
from searchjob.applications.forms.agent import fill_form
from searchjob.applications.forms.fields import FillPlan, FormField, plan_fill
from searchjob.applications.letter import write_letter
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.core import tasks
from searchjob.core.browser import launch_chromium
from searchjob.core.db import engine
from searchjob.core.files import read_file, save_file
from searchjob.core.vault import VaultLocked
from searchjob.cv.fidelity import FidelityError
from searchjob.cv.privacy_clause import needs_clause
from searchjob.cv.render import generate_cv, html_to_pdf, render_letter_html
from searchjob.cv.tailor import tailor_cv
from searchjob.cv.translate import is_english, translate_sheet
from searchjob.documents.models import Document
from searchjob.jobs.models import Job, JobPosting
from searchjob.jobs.webpolicy import host, never_read, private
from searchjob.notifications.service import notify
from searchjob.profiles.answers import add_pending_question
from searchjob.profiles.contacts import effective_contacts
from searchjob.profiles.models import Profile
from searchjob.settings.service import get_settings

PORTALS = {"linkedin.com": "linkedin", "indeed.com": "indeed", "indeed.it": "indeed", "infojobs.it": "infojobs"}
PAGE_TIMEOUT_MS = 30_000


def portal_of(url: str | None) -> str | None:
    name = host(url or "")
    return next((p for d, p in PORTALS.items() if name == d or name.endswith("." + d)), None)


def _event(session: Session, app: Application, kind: str, detail: str | None = None,
           screenshot: str | None = None) -> None:
    session.add(ApplicationEvent(application_id=app.id, kind=kind, detail=detail, screenshot=screenshot))


def _set(session: Session, app: Application, status: str, reason: str | None) -> Application:
    app.status, app.reason, app.updated_at = status, reason, datetime.now(UTC)
    if status == "inviata":
        app.sent_at = app.updated_at
    _event(session, app, status, reason)
    if status in ("serve_intervento", "pronta"):
        notify(session, app.profile_id, status,
               "Una candidatura ha bisogno di te" if status == "serve_intervento" else "Modulo pronto da confermare",
               reason, link=f"/candidature?app={app.id}")
    session.add(app)
    session.commit()
    session.refresh(app)
    return app


def start_form_application(session: Session, app: Application, job: Job, *, submit: bool) -> Application:
    """Controlli prima del browser, poi il task `application.form`."""
    posting = JobPosting.model_validate(job.data)
    url = posting.apply_url or job.url or ""
    app.channel = "form"
    if portal_of(url):
        return _set(session, app, "serve_intervento",
                    "Candidatura su un portale (LinkedIn, Indeed, InfoJobs): invia dal portale, SearchJob non lo "
                    "automatizza. Apri il link dell'annuncio")
    if not url or never_read(url):
        return _set(session, app, "serve_intervento", "Indirizzo del modulo non utilizzabile: candidati dal link")
    app = _set(session, app, "in_compilazione", None)
    tasks.submit("application.form", {"application_id": str(app.id), "submit": submit})
    return app


def guard_requests(page: Any, start_url: str) -> None:
    """Il browser resta su Internet: niente rete di casa (redirect, iframe, script) né portali vietati."""
    start, cache = host(start_url), {}

    def allowed(url: str, navigation: bool) -> bool:
        if urlsplit(url).scheme in ("data", "blob", "about"):
            return True
        name = host(url)
        if name == start:
            return True
        if (name, navigation) not in cache:
            cache[(name, navigation)] = not (never_read(url) if navigation else private(url))
        return cache[(name, navigation)]

    def handle(route: Any) -> None:
        request = route.request
        navigation = request.is_navigation_request() and request.frame == page.main_frame
        if allowed(request.url, navigation):
            route.continue_()
        else:
            route.abort("blockedbyclient")

    page.route("**/*", handle)


def _keep_approved(session: Session, app: Application, files: dict[str, str]) -> None:
    """In approvazione si conservano (cifrati) CV e lettera mostrati: alla conferma si invia proprio quelli."""
    stored = {key: [save_file(f"forms/{app.id}/{key}-{Path(path).name}", Path(path).read_bytes(), encrypted=True),
                    Path(path).name] for key, path in files.items()}
    _event(session, app, "file_approvati", json.dumps(stored, ensure_ascii=False))


def _approved_files(session: Session, app: Application) -> dict[str, str] | None:
    event = session.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id,
                                                        ApplicationEvent.kind == "file_approvati")
                         .order_by(col(ApplicationEvent.created_at).desc())).first()
    if event is None or not event.detail:
        return None
    folder = Path(tempfile.mkdtemp(prefix="searchjob-form-"))
    out = {}
    for key, (stored, name) in json.loads(event.detail).items():
        (folder / name).write_bytes(read_file(stored))
        out[key] = str(folder / name)
    return out


def prepare_files(session: Session, profile: Any, job: Job) -> dict[str, str]:
    """CV adattato e lettera in PDF in una cartella temporanea (le verifiche di fedeltà restano attive)."""
    posting = JobPosting.model_validate(job.data)
    ad_text = posting.description or job.raw_text or ""
    tailored = tailor_cv(session, profile, ad_text)
    lang = "en" if is_english(ad_text) else "it"  # annuncio in inglese → CV in inglese, verificato
    cv_sheet = translate_sheet(session, profile, tailored.sheet) if lang == "en" else tailored.sheet
    cv = generate_cv(session, profile, "moderno", lang, sheet=cv_sheet, job_id=job.id,
                         report=tailored.report, privacy=needs_clause(ad_text, get_settings(session).privacy_clause))
    cv_doc = session.get(Document, cv.pdf_document_id)
    assert cv_doc is not None
    letter = write_letter(session, profile, posting)  # può fallire (fedeltà, AI): prima di scrivere su disco
    content = {"cv": read_file(cv_doc.storage_path),
               "lettera": html_to_pdf(render_letter_html(tailored.sheet, effective_contacts(profile), letter, posting.company))}
    folder = Path(tempfile.mkdtemp(prefix="searchjob-form-"))
    paths = {"cv": folder / (cv_doc.archive_name or "CV.pdf"), "lettera": folder / "Lettera.pdf"}
    try:
        for key, path in paths.items():
            path.write_bytes(content[key])
    except OSError:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return {k: str(v) for k, v in paths.items()}


def _builder(session: Session, profile: Any) -> Any:
    def build(fields: list[FormField]) -> FillPlan:
        plan = plan_fill(session, profile, fields)
        for f in plan.open:  # domanda nuova: in coda nella banca risposte, mai inventata
            add_pending_question(session, profile.id, f.label)
        return plan
    return build


def _submit_started(session: Session, app: Application) -> bool:
    events = session.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id)
                          .order_by(col(ApplicationEvent.created_at))).all()
    started = [e.created_at for e in events if e.kind == "in_compilazione"]
    return any(e.kind == "invio_in_corso" and (not started or e.created_at >= started[-1]) for e in events)


def run_form(session: Session, app: Application, submit: bool) -> Application:
    profile, job = session.get(Profile, app.profile_id), session.get(Job, app.job_id)
    if profile is None or job is None:
        return _set(session, app, "serve_intervento", "Annuncio o profilo non più disponibili")
    if _submit_started(session, app):
        return _set(session, app, "serve_intervento", "SearchJob si è interrotto durante l'invio: verifica sul "
                                                      "sito se la candidatura è arrivata prima di riprovare")
    try:
        files = _approved_files(session, app) or prepare_files(session, profile, job)
    except VaultLocked:
        return _set(session, app, "serve_intervento", "Sblocca la cassaforte per preparare CV e lettera")
    except FidelityError:
        return _set(session, app, "serve_intervento", "CV o lettera non hanno superato la verifica di fedeltà")
    except AllModelsFailed as exc:
        return _set(session, app, "serve_intervento", f"AI non disponibile: {str(exc)[:200]}")
    url = JobPosting.model_validate(job.data).apply_url or job.url or ""

    def mark_submit() -> None:
        _event(session, app, "invio_in_corso")
        session.commit()

    from playwright.sync_api import sync_playwright

    try:
        with sync_playwright() as p:
            browser = launch_chromium(p)
            try:
                page = browser.new_page()
                page.set_default_timeout(PAGE_TIMEOUT_MS)
                guard_requests(page, url)
                page.goto(url, timeout=PAGE_TIMEOUT_MS)
                result = fill_form(page, _builder(session, profile), files=files, submit=submit,
                                   before_submit=mark_submit)
            finally:
                browser.close()  # sempre chiuso, anche dopo un errore
        if result.status == "pronta":
            _keep_approved(session, app, files)
    finally:
        for folder in {Path(f).parent for f in files.values()}:  # CV e lettera in chiaro: mai lasciati sul disco
            shutil.rmtree(folder, ignore_errors=True)
    attempt = uuid.uuid4().hex[:8]  # un tentativo nuovo non sovrascrive le immagini dei precedenti
    for i, shot in enumerate(result.screenshots):
        path = save_file(f"screenshots/{app.id}/{attempt}-{i:02d}.png", shot, encrypted=True)
        _event(session, app, "screenshot", None, path)
    if result.status == "inviata":
        app.attachments = sorted(v for v in result.filled.values() if v in ("cv", "lettera"))
        return _set(session, app, "inviata", None)
    if result.status == "pronta":
        return _set(session, app, "pronta", "Modulo compilato: controlla e conferma l'invio")
    return _set(session, app, "serve_intervento", result.reason)


def run_form_task(payload: dict) -> dict:
    with Session(engine) as session:
        app = session.get(Application, uuid.UUID(payload["application_id"]))
        if app is None or app.status != "in_compilazione":
            return {"saltata": True}
        try:
            app = run_form(session, app, bool(payload.get("submit")))
        except Exception as exc:  # noqa: BLE001 - la candidatura resta gestibile, mai bloccata
            session.rollback()
            app = _set(session, app, "serve_intervento", f"Errore durante la compilazione: {type(exc).__name__}")
        return {"status": app.status}


tasks.register("application.form", run_form_task, lane="interactive")
