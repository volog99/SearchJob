"""Collaudo C0a e C0c: nessun invio verso terzi senza una conferma esplicita lato server.

Decisione del capo del 05/12/2026: «Candidatura veloce» prepara un'anteprima (destinatario, allegati, oggetto, testo)
e l'invio parte solo da «Conferma» (`POST /applications/{id}/send` con l'id di quell'anteprima). Vale per
l'email e per il modulo web in «manuale»; «approvazione» resta com'è; le spontanee in modalità C restano automatiche.
Provider, posta e invio finti (`tests/fakes/`): nessuna email né modulo partono davvero.
"""

import json
import uuid
from datetime import UTC, timedelta
from typing import Any

import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.applications import mailer as mailer_mod
from searchjob.applications import quick_apply as qa
from searchjob.applications.forms import run as form_run
from searchjob.applications.models import Application, MailAccount
from searchjob.companies import outreach as out_mod
from searchjob.companies.exclusions import save_companies
from searchjob.companies.letter import PreparedLetter
from searchjob.companies.models import CompanyCandidate, CompanyContact, Outreach
from searchjob.core import files
from searchjob.core.config import settings
from searchjob.core.vault import vault
from searchjob.insights.models import Experiment
from searchjob.jobs.models import Job, JobMatch
from searchjob.profiles.models import Profile
from searchjob.settings.models import AppSettings
from tests.fakes.fake_mailer import FakeMailer
from tests.fakes.fake_provider import FakeProvider

API = settings.API_V1_STR
SHEET = {"basics": {"name": "Marco Finto"}, "patenti": [{"categorie": ["B"]}],
         "work": [{"name": "Logistica Finta", "position": "Carrellista", "startDate": "2022-03"}]}
TAILOR = {"label": "Carrellista", "summary": "Carrellista con patente B.", "skills_order": [], "highlights": {}}
LETTER = {"paragraphs": ["Gentili responsabili,", "sono un carrellista con patente B."]}


def _ready(ok: bool, what: str) -> None:
    """Verifica della preparazione: con `pytest.fail` un guasto qui è un rosso vero, non passa come XFAIL."""
    if not ok:
        pytest.fail(f"preparazione del test non riuscita: {what}")


def _profile(client: Any, h: dict[str, str], db: Session) -> Profile:
    pid = client.post(f"{API}/profiles/", json={"name": f"Collaudo {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    profile = db.get(Profile, uuid.UUID(pid))
    _ready(profile is not None and profile.apply_mode == "manuale", "profilo nuovo con la modalità di serie")
    assert profile is not None  # solo per i tipi: il caso è già fermato da `_ready`
    return profile


def _job(db: Session, profile: Profile, data: dict[str, str]) -> Job:
    job = Job(profile_id=profile.id, status="pronto", raw_text="Cercasi carrellista.", url=data.get("apply_url"),
              data={"title": "Carrellista", "company": "Azienda Finta", **data})
    db.add(job)
    db.flush()
    db.add(JobMatch(job_id=job.id, profile_id=profile.id, score=80))
    db.commit()
    return job


@pytest.fixture()
def mail(db: Session, tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> FakeMailer:
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    db.exec(delete(MailAccount))  # type: ignore[call-overload]
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    db.commit()
    fake = FakeProvider([json.dumps(TAILOR), json.dumps(LETTER)] * 3)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    sent = FakeMailer()
    monkeypatch.setattr(mailer_mod, "mailer", sent)
    monkeypatch.setattr(qa, "link_checker", lambda url: True)
    return sent


def test_a_apply_route_never_sends_the_email_without_a_confirmation(
        client: Any, superuser_token_headers: dict[str, str], db: Session, mail: FakeMailer) -> None:
    """(a) `POST /profiles/{p}/jobs/{j}/apply`: il primo clic prepara, l'email parte solo da una conferma."""
    h = superuser_token_headers
    account = client.put(f"{API}/settings/mail", headers=h, json={"address": "candidature.finte@example.com",
                                                                  "smtp_host": "smtp.example.com",
                                                                  "password": "app-finta"})
    _ready(account.status_code == 200, f"account email finto: {account.text}")
    profile = _profile(client, h, db)
    profile.sheet = SHEET  # serve un'esperienza: la verifica di fedeltà ferma un CV vuoto prima dell'invio
    db.add(profile)
    db.commit()
    job = _job(db, profile, {"apply_channel": "email", "apply_email": "hr@azienda-finta.example"})
    r = client.post(f"{API}/profiles/{profile.id}/jobs/{job.id}/apply", headers=h)
    _ready(r.status_code == 200, r.text)
    out = r.json()
    assert [m["to"] for m in mail.sent] == []
    assert out["status"] == "anteprima" and out["sent_at"] is None
    preview = out["preview"]
    assert preview["channel"] == "email" and preview["recipient"] == "hr@azienda-finta.example"
    assert "Carrellista" in preview["subject"] and "sono un carrellista con patente B." in preview["body"]
    assert len(preview["attachments"]) == 1 and preview["attachments"][0].endswith(".pdf")
    # C0d: la candidatura completa, con ruolo e tipo di ogni allegato; il CV si apre dall'archivio
    [cv] = preview["files"]
    assert (cv["name"], cv["kind"], cv["mime"]) == (preview["attachments"][0], "cv", "application/pdf")
    opened = client.get(f"{API}/documents/{cv['document_id']}/download", headers=h)
    assert opened.status_code == 200 and opened.content.startswith(b"%PDF")
    assert preview["fields"] == []  # i campi compilati valgono solo per il modulo web
    # «Riprova», «Invia comunque» e un secondo clic non inviano: l'anteprima resta quella
    again = client.post(f"{API}/applications/{out['id']}/confirm", headers=h, json={"accept_risk": True})
    assert again.json()["status"] == "anteprima" and again.json()["preview"]["id"] == preview["id"]
    assert client.post(f"{API}/profiles/{profile.id}/jobs/{job.id}/apply", headers=h).json()["status"] == "anteprima"
    assert mail.sent == []
    # «Conferma» invia proprio quell'anteprima, una volta sola
    sent = client.post(f"{API}/applications/{out['id']}/send", headers=h, json={"preview_id": preview["id"]})
    assert sent.status_code == 200 and sent.json()["status"] == "inviata", sent.text
    assert [(m["to"], m["subject"], m["body"], m["attachments"]) for m in mail.sent] == [
        (preview["recipient"], preview["subject"], preview["body"], preview["attachments"])]
    twice = client.post(f"{API}/applications/{out['id']}/send", headers=h, json={"preview_id": preview["id"]})
    assert twice.status_code == 200 and twice.json()["status"] == "inviata" and len(mail.sent) == 1


def test_a_send_needs_the_preview_that_was_shown(
        client: Any, superuser_token_headers: dict[str, str], normal_user_token_headers: dict[str, str],
        db: Session, mail: FakeMailer) -> None:
    """Un id d'anteprima diverso (o un altro utente) non invia nulla: parte solo ciò che si è visto."""
    h = superuser_token_headers
    client.put(f"{API}/settings/mail", headers=h, json={"address": "candidature.finte@example.com",
                                                       "smtp_host": "smtp.example.com", "password": "app-finta"})
    profile = _profile(client, h, db)
    profile.sheet = SHEET
    db.add(profile)
    db.commit()
    job = _job(db, profile, {"apply_channel": "email", "apply_email": "hr@azienda-finta.example"})
    out = client.post(f"{API}/profiles/{profile.id}/jobs/{job.id}/apply", headers=h).json()
    _ready(out["status"] == "anteprima", str(out))
    wrong = client.post(f"{API}/applications/{out['id']}/send", headers=h, json={"preview_id": str(uuid.uuid4())})
    assert wrong.status_code == 409 and "anteprima" in wrong.json()["detail"]
    other = client.post(f"{API}/applications/{out['id']}/send", headers=normal_user_token_headers,
                        json={"preview_id": out["preview"]["id"]})
    assert other.status_code == 404
    assert mail.sent == []


@pytest.fixture()
def form_urls() -> list[str | None]:
    return []


@pytest.fixture()
def form_calls(monkeypatch: pytest.MonkeyPatch, tmp_path: Any, form_urls: list[str | None]) -> list[bool]:
    """Il modulo non si apre: si guarda solo se `quick_apply` chiederebbe di inviarlo (`submit`) e a quale pagina."""
    calls: list[bool] = []

    def fake_start(session: Session, app: Application, job: Job, *, submit: bool,
                   url: str | None = None, auto: bool = False) -> Application:
        assert auto is False  # «Conferma» del capo: mai il cancello di «Da solo» (spec dell'invio §6.1)
        calls.append(submit)
        form_urls.append(url)
        return app

    def fake_material(session: Session, profile: Profile, job: Job) -> tuple[dict[str, str], list[str]]:
        folder = tmp_path / uuid.uuid4().hex
        folder.mkdir()
        (folder / "CV.pdf").write_bytes(b"%PDF-1.4 finto")
        return {"cv": str(folder / "CV.pdf")}, ["Gentili responsabili,", "lettera finta per il modulo."]

    monkeypatch.setattr(form_run, "start_form_application", fake_start)
    monkeypatch.setattr(form_run, "prepare_form_material", fake_material)
    return calls


def test_b_default_manual_mode_never_submits_the_form_without_a_confirmation(
        client: Any, superuser_token_headers: dict[str, str], db: Session, mail: FakeMailer,
        form_calls: list[bool]) -> None:
    """(b) Con `apply_mode` di serie («manuale») il modulo web si compila e aspetta la conferma."""
    profile = _profile(client, superuser_token_headers, db)
    job = _job(db, profile, {"apply_channel": "form", "apply_url": "https://lavora.azienda-finta.example/candidati"})
    h = superuser_token_headers
    r = client.post(f"{API}/profiles/{profile.id}/jobs/{job.id}/apply", headers=h)
    _ready(r.status_code == 200, r.text)
    assert True not in form_calls
    out = r.json()
    assert out["status"] == "anteprima" and out["channel"] == "form"
    preview = out["preview"]
    assert preview["recipient"] == "https://lavora.azienda-finta.example/candidati" and preview["subject"] is None
    assert "lettera finta per il modulo." in preview["body"] and preview["attachments"] == ["CV.pdf"]
    # C0d: cosa verrà caricato (ruolo e tipo) e compilato; profilo vuoto: nessun dato da compilare, niente rotto
    assert [(f["name"], f["kind"], f["mime"]) for f in preview["files"]] == [("CV.pdf", "cv", "application/pdf")]
    assert [f["label"] for f in preview["fields"]] == ["Nome", "Cognome"]  # dal nome del profilo, il resto è vuoto
    sent = client.post(f"{API}/applications/{out['id']}/send", headers=h, json={"preview_id": preview["id"]})
    assert sent.status_code == 200, sent.text
    assert form_calls == [True]  # solo «Conferma» compila e invia


def test_b_send_opens_the_form_page_shown_in_the_preview(
        client: Any, superuser_token_headers: dict[str, str], db: Session, mail: FakeMailer,
        form_calls: list[bool], form_urls: list[str | None]) -> None:
    """Revisione #130: l'annuncio riletto dopo l'anteprima con un altro indirizzo del modulo non cambia la pagina
    che «Conferma» compila: si apre quella mostrata nella finestra."""
    h = superuser_token_headers
    profile = _profile(client, h, db)
    shown_url = "https://lavora.azienda-finta.example/candidati"
    job = _job(db, profile, {"apply_channel": "form", "apply_url": shown_url})
    out = client.post(f"{API}/profiles/{profile.id}/jobs/{job.id}/apply", headers=h).json()
    _ready(out["status"] == "anteprima", str(out))
    job.data = {**job.data, "apply_url": "https://altro-sito-finto.example/modulo"}  # annuncio riletto
    db.add(job)
    db.commit()
    sent = client.post(f"{API}/applications/{out['id']}/send", headers=h, json={"preview_id": out["preview"]["id"]})
    assert sent.status_code == 200, sent.text
    assert form_calls == [True] and form_urls == [shown_url]


def test_b_form_task_opens_the_url_it_was_given(db: Session, monkeypatch: pytest.MonkeyPatch,
                                                client: Any, superuser_token_headers: dict[str, str]) -> None:
    """Il lavoro del modulo apre la pagina ricevuta da «Conferma», non quella attuale dell'annuncio."""
    import sys
    import types
    from contextlib import nullcontext

    from searchjob.applications.forms.agent import FormResult

    profile = _profile(client, superuser_token_headers, db)
    job = _job(db, profile, {"apply_channel": "form", "apply_url": "https://altro-sito-finto.example/modulo"})
    app = Application(profile_id=profile.id, job_id=job.id, channel="form", status="in_compilazione")
    db.add(app)
    db.commit()
    opened: list[str] = []
    fake_api = types.ModuleType("playwright.sync_api")
    fake_api.sync_playwright = lambda: nullcontext(object())  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "playwright.sync_api", fake_api)
    browser = types.SimpleNamespace(close=lambda: None)
    monkeypatch.setattr(form_run, "launch_chromium", lambda p: browser)
    monkeypatch.setattr(form_run, "new_page", lambda b: types.SimpleNamespace(set_default_timeout=lambda ms: None))
    monkeypatch.setattr(form_run, "prepare_files", lambda s, p, j: {})

    def fake_fill(page: Any, url: str, builder: Any, **kw: Any) -> FormResult:
        opened.append(url)
        return FormResult("serve_intervento", "modulo finto")

    monkeypatch.setattr(form_run, "open_and_fill", fake_fill)
    form_run.run_form_task({"application_id": str(app.id), "submit": True, "auto": False,  # da «Conferma»
                            "url": "https://lavora.azienda-finta.example/candidati"})
    assert opened == ["https://lavora.azienda-finta.example/candidati"]


def test_b_approval_mode_already_waits_for_the_confirmation(
        client: Any, superuser_token_headers: dict[str, str], db: Session, mail: FakeMailer,
        form_calls: list[bool]) -> None:
    """Falso positivo del test (b): in «approvazione» il controllo esiste già e il modulo non si invia."""
    profile = _profile(client, superuser_token_headers, db)
    profile.apply_mode = "approvazione"
    db.add(profile)
    db.commit()
    job = _job(db, profile, {"apply_channel": "form", "apply_url": "https://lavora.azienda-finta.example/candidati"})
    client.post(f"{API}/profiles/{profile.id}/jobs/{job.id}/apply", headers=superuser_token_headers)
    assert form_calls == [False]


@pytest.fixture()
def outreach_env(db: Session, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    db.exec(delete(AppSettings))  # type: ignore[call-overload]
    db.exec(delete(Outreach))  # type: ignore[call-overload]  # coda condivisa tra i test (regola 37)
    db.exec(delete(Experiment))  # type: ignore[call-overload]
    db.commit()
    monkeypatch.setattr(out_mod, "prepare_letter", lambda session, profile, company: PreparedLetter(
        f"Lettera per {company.name}", uuid.uuid4(), True))
    sent: list[str] = []
    monkeypatch.setattr(out_mod, "default_send", lambda session, profile, item, to: sent.append(to))
    return sent


def test_c_mode_c_queue_sends_by_itself_as_the_spec_says(
        client: Any, superuser_token_headers: dict[str, str], db: Session, outreach_env: list[str]) -> None:
    """(c) Spontanee in modalità C: «Prepara selezionate» mette in coda e `poll_outreach` spedisce da solo
    all'orario previsto, senza conferma per singolo invio (spec spontanee §2.2, confermato dal capo il 05/12/2026)."""
    profile = _profile(client, superuser_token_headers, db)
    company = save_companies(db, profile, [CompanyCandidate(name="Ditta Finta", domain="ditta-finta.example",
                                                            found_by=["web"])])[0]
    db.add(CompanyContact(company_id=company.id, kind="email", value="hr@ditta-finta.example"))
    db.commit()
    r = client.post(f"{API}/profiles/{profile.id}/outreach", headers=superuser_token_headers,
                    json={"company_ids": [str(company.id)], "mode": "C"})
    _ready(r.status_code == 200 and r.json()[0]["status"] == "queued", r.text)
    item = db.exec(select(Outreach).where(Outreach.profile_id == profile.id)).one()
    planned = item.scheduled_time
    _ready(planned is not None, "orario previsto dell'invio")
    assert planned is not None  # solo per i tipi: il caso è già fermato da `_ready`
    # il giro di `poll_outreach` dopo l'orario previsto (SQLite rende le date senza fuso)
    out_mod.send_due(db, now=planned.replace(tzinfo=planned.tzinfo or UTC) + timedelta(minutes=1))
    assert outreach_env == ["hr@ditta-finta.example"]
