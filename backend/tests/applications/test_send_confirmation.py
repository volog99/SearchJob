"""Collaudo C0a: nessun invio verso terzi senza una conferma esplicita lato server.

Provider, posta e invio finti (`tests/fakes/`): nessuna email né modulo partono davvero. I test `xfail(strict=True)`
descrivono il comportamento giusto e oggi falliscono (voci in `docs/ottimizzazione/errori-collaudo.md`): quando il
codice si corregge diventano rossi «XPASS» e il segno `xfail` si toglie.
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
NO_CONFIRM = "collaudo: invio senza conferma, vedi errori-collaudo.md"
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


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=NO_CONFIRM)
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
    assert [m["to"] for m in mail.sent] == []  # oggi l'email parte subito: XFAIL
    assert r.json()["status"] != "inviata" and r.json()["sent_at"] is None


@pytest.fixture()
def form_calls(monkeypatch: pytest.MonkeyPatch) -> list[bool]:
    """Il modulo non si apre: si guarda solo se `quick_apply` chiederebbe di inviarlo (`submit`)."""
    calls: list[bool] = []

    def fake_start(session: Session, app: Application, job: Job, *, submit: bool) -> Application:
        calls.append(submit)
        return app

    monkeypatch.setattr(form_run, "start_form_application", fake_start)
    return calls


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=NO_CONFIRM)
def test_b_default_manual_mode_never_submits_the_form_without_a_confirmation(
        client: Any, superuser_token_headers: dict[str, str], db: Session, mail: FakeMailer,
        form_calls: list[bool]) -> None:
    """(b) Con `apply_mode` di serie («manuale») il modulo web si compila e aspetta la conferma."""
    profile = _profile(client, superuser_token_headers, db)
    job = _job(db, profile, {"apply_channel": "form", "apply_url": "https://lavora.azienda-finta.example/candidati"})
    r = client.post(f"{API}/profiles/{profile.id}/jobs/{job.id}/apply", headers=superuser_token_headers)
    _ready(r.status_code == 200, r.text)
    assert form_calls == [False]  # oggi `submit=True`: XFAIL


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


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=NO_CONFIRM)
def test_c_mode_c_queue_never_sends_without_a_confirmation_per_send(
        client: Any, superuser_token_headers: dict[str, str], db: Session, outreach_env: list[str]) -> None:
    """(c) Spontanee in modalità C: «Prepara selezionate» mette in coda, ma `poll_outreach` non spedisce nulla
    finché l'utente non conferma quel singolo invio."""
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
    assert outreach_env == []  # oggi parte senza conferma: XFAIL
