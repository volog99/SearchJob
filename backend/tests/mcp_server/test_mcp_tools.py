"""Server MCP (spec connettori C §2.3 e §5): strumenti chiamati in processo, invii solo con conferma."""

import json
import uuid
from datetime import UTC, datetime
from typing import Any

import anyio
import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.api.mcp_server.context import WHO, McpError, pick_profile
from searchjob.api.mcp_server.server import build
from searchjob.api.routes.mcp_config import entry
from searchjob.applications import mailer as mailer_mod
from searchjob.applications import quick_apply as qa
from searchjob.applications.models import Application, ApplicationEvent, MailAccount
from searchjob.core import files
from searchjob.core.audit import Audit
from searchjob.core.db import engine
from searchjob.core.vault import vault
from searchjob.documents.models import Document
from searchjob.jobs.models import Job, JobMatch
from searchjob.models import User
from searchjob.notes.models import Note
from searchjob.profiles.models import Profile
from tests.fakes.fake_mailer import FakeMailer
from tests.fakes.fake_provider import FakeProvider

SHEET = {"basics": {"name": "Marco Bianchi", "email": "marco@mail.it", "phone": "+39 333 1234567"},
         "patenti": [{"categorie": ["B"]}],
         "work": [{"name": "Logistica Nord", "position": "Carrellista", "startDate": "2022-03"}]}
TAILOR = {"label": "Carrellista", "summary": "Carrellista con patente B.", "skills_order": [], "highlights": {}}
LETTER = {"paragraphs": ["Gentili responsabili,", "sono un carrellista con patente B."]}
PII = ("Marco", "Bianchi", "marco@mail.it", "333 1234567", "hr@azienda.it")
SERVER = build()


def call(name: str, **args: Any) -> dict[str, Any]:
    async def go() -> Any:
        return await SERVER.call_tool(name, args)

    text = anyio.run(go).content[0].text
    assert not any(v in text for v in PII), text  # ogni uscita mascherata
    return json.loads(text)


def provider(monkeypatch, *responses: dict[str, Any]) -> None:  # type: ignore[no-untyped-def]
    fake = FakeProvider([json.dumps(r) for r in responses] * 3)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)


@pytest.fixture()
def env(db: Session, tmp_path, monkeypatch):  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    db.exec(delete(MailAccount))  # type: ignore[call-overload]
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    owner = db.exec(select(User)).first()
    assert owner is not None
    profile = Profile(owner_id=owner.id, name="Marco Bianchi", sheet=SHEET,
                      contacts={"email": "marco@mail.it", "phone": "+39 333 1234567"})
    db.add(profile)
    db.commit()
    job = Job(profile_id=profile.id, status="pronto", url="https://lavoro.example/1",
              raw_text="Cercasi carrellista. Inviare CV a hr@azienda.it",
              data={"title": "Carrellista", "company": "Azienda", "apply_channel": "email",
                    "apply_email": "hr@azienda.it",
                    "description": "Cercasi carrellista. Scrivere a hr@azienda.it o a marco@mail.it"})
    db.add(job)
    db.flush()
    db.add(JobMatch(job_id=job.id, profile_id=profile.id, score=80))
    db.add(MailAccount(address="marco@mail.it", smtp_host="smtp.mail.it", owner_id=owner.id))
    db.commit()
    vault.put_secret("smtp:marco@mail.it", "app-password")
    provider(monkeypatch, TAILOR, LETTER)
    mail = FakeMailer()
    monkeypatch.setattr(mailer_mod, "mailer", mail)
    monkeypatch.setattr(qa, "link_checker", lambda url: True)
    return {"profile": profile, "job": job, "mail": mail, "p": str(profile.id), "j": str(job.id)}


def _app(job_id: uuid.UUID) -> Application | None:
    with Session(engine) as s:
        return s.exec(select(Application).where(Application.job_id == job_id)).first()


def _events(app_id: uuid.UUID) -> list[str]:
    with Session(engine) as s:
        return [e.kind for e in s.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app_id))]


# invio della candidatura


def test_send_without_confirm_returns_summary_and_sends_nothing(env) -> None:  # type: ignore[no-untyped-def]
    out = call("invia_candidatura", annuncio=env["j"])
    assert out["inviato"] is False and "confirm: true" in out["istruzioni"]
    assert out["destinatario"].startswith("<EMAIL_") and out["annuncio"] == "Carrellista"
    assert "identità" in out["documenti_identità"]
    assert env["mail"].sent == [] and _app(env["job"].id) is None


def test_confirmed_send_goes_once_and_is_logged(env) -> None:  # type: ignore[no-untyped-def]
    out = call("invia_candidatura", annuncio=env["j"], confirm=True)
    assert out["inviato"] is True and out["stato"] == "inviata", out
    again = call("invia_candidatura", annuncio=env["j"], confirm=True)
    assert again["stato"] == "inviata" and len(env["mail"].sent) == 1  # mai un secondo invio
    app = _app(env["job"].id)
    assert app is not None and "mcp" in _events(app.id)
    with Session(engine) as s:
        assert s.exec(select(Audit).where(Audit.who == WHO, Audit.what == "mcp_invia_candidatura")).first()


def test_failed_fidelity_blocks_send(env, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    provider(monkeypatch, {**TAILOR, "summary": "Carrellista con 30 anni di esperienza."}, LETTER)
    out = call("invia_candidatura", annuncio=env["j"], confirm=True)
    assert out["inviato"] is False and out["stato"] == "serve_intervento" and "fedeltà" in out["motivo"]
    assert env["mail"].sent == []


def test_identity_document_never_attached(env, db: Session) -> None:  # type: ignore[no-untyped-def]
    job = db.get(Job, env["job"].id)
    assert job is not None
    job.raw_text = "Inviare CV e copia del documento d'identità a hr@azienda.it"
    db.add(Document(profile_id=env["profile"].id, original_name="carta_identita_vera.pdf", mime="application/pdf",
                    storage_path="x.enc", sha256=uuid.uuid4().hex, size=1, category="identita"))
    db.commit()
    out = call("invia_candidatura", annuncio=env["j"], confirm=True)
    assert out["inviato"] is False and "documento d'identità" in out["motivo"] and env["mail"].sent == []
    app = _app(env["job"].id)
    assert app is not None
    text = json.dumps([call("leggi_candidatura", candidatura=str(app.id)), call("leggi_annuncio", annuncio=env["j"])])
    assert "carta_identita_vera" not in text


def test_locked_vault_blocks_send(env) -> None:  # type: ignore[no-untyped-def]
    vault.lock()
    out = call("invia_candidatura", annuncio=env["j"], confirm=True)
    assert "cassaforte" in out["errore"] and env["mail"].sent == [] and _app(env["job"].id) is None


def test_scam_risk_never_accepted_for_the_user(env, db: Session) -> None:  # type: ignore[no-untyped-def]
    match = db.get(JobMatch, env["job"].id)
    assert match is not None
    match.scam_flags = ["chiede soldi"]
    db.add(match)
    db.commit()
    assert call("invia_candidatura", annuncio=env["j"])["rischi"] == ["chiede soldi"]
    out = call("invia_candidatura", annuncio=env["j"], confirm=True)
    assert out["stato"] == "serve_intervento" and env["mail"].sent == []


# sollecito


def _sent_app(env, draft: str | None = None) -> str:  # type: ignore[no-untyped-def]
    with Session(engine) as s:
        app = Application(profile_id=env["profile"].id, job_id=env["job"].id, status="inviata", channel="email",
                          sent_at=datetime.now(UTC), followup_draft=draft)
        s.add(app)
        s.commit()
        return str(app.id)


def test_followup_prepared_then_sent_only_with_confirm(env, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    provider(monkeypatch, {"paragraphs": ["Gentili responsabili,", "vi scrivo per la candidatura da carrellista."]})
    app_id = _sent_app(env)
    draft = call("prepara_sollecito", candidatura=app_id)
    assert "carrellista" in draft["bozza"]
    summary = call("invia_sollecito", candidatura=app_id)
    assert summary["inviato"] is False and env["mail"].sent == []
    assert call("invia_sollecito", candidatura=app_id, confirm=True)["inviato"] is True
    assert len(env["mail"].sent) == 1
    assert {"sollecito_proposto", "sollecito_inviato", "mcp"} <= set(_events(uuid.UUID(app_id)))


def test_unfaithful_followup_draft_never_sent(env) -> None:  # type: ignore[no-untyped-def]
    app_id = _sent_app(env, "Ho 30 anni di esperienza come carrellista.")
    for confirm in (False, True):
        assert "fedeltà" in call("invia_sollecito", candidatura=app_id, confirm=confirm)["errore"]
    assert env["mail"].sent == []


# lettura e modifiche


def test_notes_need_confirm_and_are_masked(env, db: Session) -> None:  # type: ignore[no-untyped-def]
    db.add(Note(profile_id=env["profile"].id, content="Richiamare Rossi, scrivere da marco@mail.it"))
    db.commit()
    closed = call("appunti", profilo=env["p"])
    assert closed["letti"] is False and "testo" not in closed
    opened = call("appunti", profilo=env["p"], confirm=True)
    assert opened["letti"] is True and "Richiamare" in opened["testo"]


def test_job_reads_are_masked_and_searchable(env) -> None:  # type: ignore[no-untyped-def]
    found = call("cerca_annunci", profilo=env["p"], testo="carrel")
    assert [j["id"] for j in found] == [env["j"]]
    assert "Cercasi carrellista" in call("leggi_annuncio", annuncio=env["j"])["descrizione"]


def test_save_and_discard_job(env) -> None:  # type: ignore[no-untyped-def]
    assert call("salva_annuncio", annuncio=env["j"])["stato"] == "salvato"
    assert call("scarta_annuncio", annuncio=env["j"], motivo="stipendio")["stato"] == "scartato"
    assert call("cerca_annunci", profilo=env["p"], stato="scartato")[0]["id"] == env["j"]


def test_bad_ids_and_missing_items_are_explained(env) -> None:  # type: ignore[no-untyped-def]
    assert "non valido" in call("leggi_annuncio", annuncio="abc")["errore"]
    assert "non trovato" in call("leggi_annuncio", annuncio=str(uuid.uuid4()))["errore"]
    assert "non trovata" in call("invia_sollecito", candidatura=str(uuid.uuid4()))["errore"]


def test_empty_profile_breaks_nothing(env, db: Session) -> None:  # type: ignore[no-untyped-def]
    owner = db.exec(select(User)).first()
    assert owner is not None
    empty = Profile(owner_id=owner.id, name="")
    db.add(empty)
    db.commit()
    job = Job(profile_id=empty.id, status="pronto", data={})
    db.add(job)
    db.commit()
    p = str(empty.id)
    assert call("cerca_annunci", profilo=p) == [{"id": str(job.id), "titolo": None, "azienda": None, "luogo": None,
                                                  "punteggio": None, "stato": "nuovo", "attivo": True}]
    assert call("candidature", profilo=p) == [] and call("aziende", profilo=p) == []
    assert call("contatti", profilo=p) == [] and call("appunti", profilo=p, confirm=True)["letti"] is True
    out = call("invia_candidatura", annuncio=str(job.id), confirm=True)
    assert out["inviato"] is False and env["mail"].sent == []


def test_profile_choice() -> None:
    one, two = Profile(owner_id=uuid.uuid4(), name="A"), Profile(owner_id=uuid.uuid4(), name="B")
    assert pick_profile([one], None) is one
    assert pick_profile([one, two], str(two.id)) is two
    for profiles, wanted, msg in (([], None, "Nessun profilo"), ([one, two], None, "più profili"),
                                  ([one], str(uuid.uuid4()), "non trovato")):
        with pytest.raises(McpError, match=msg):
            pick_profile(profiles, wanted)


def test_desktop_config_entry_runs_the_module() -> None:
    assert entry("C:/sj/python.exe") == {"mcpServers": {"searchjob": {
        "command": "C:/sj/python.exe", "args": ["-m", "searchjob", "mcp"]}}}


def test_cli_rejects_unknown_command(capsys) -> None:  # type: ignore[no-untyped-def]
    from searchjob.__main__ import main

    assert main(["altro"]) == 2 and "mcp" in capsys.readouterr().err
