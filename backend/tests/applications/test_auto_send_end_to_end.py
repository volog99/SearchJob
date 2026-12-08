"""Accensione dell'invio automatico (tappa I11, spec dell'invio §6.3 e §13): «Da solo» dall'inizio alla fine con i
pezzi veri, provider AI e ATS finti. Nessun pezzo né cancello sostituito: solo l'ora permessa (il test gira a
qualunque ora), il provider (nessun token), la posta (nessun invio) e i file del CV.

Nessun invio reale: il modulo è una pagina finta servita in locale, la posta un `FakeMailer`."""

import json
import tempfile
from pathlib import Path
from typing import Any

import pytest
from sqlmodel import Session, col, delete, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.ai.providers.base import Completion, Usage
from searchjob.applications import auto_apply, claims, gate
from searchjob.applications import mailer as mailer_mod
from searchjob.applications import quick_apply as qa
from searchjob.applications.forms import run as form_run
from searchjob.applications.forms.models import FormRecipe
from searchjob.applications.models import Application, ApplicationEvent, MailAccount
from searchjob.core import files, tasks
from searchjob.core.config import settings
from searchjob.core.vault import vault
from searchjob.jobs.models import Job, JobMatch
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.settings.service import update_settings
from tests.fakes.fake_mailer import FakeMailer
from tests.fakes.fake_provider import FakeProvider

pytestmark = pytest.mark.browser

NAME, PHONE, EMAIL = "Lucia Verdi", "+39 333 0000000", "candidature.finte@example.com"
SHEET = {"basics": {"name": NAME, "phone": PHONE, "email": EMAIL}, "patenti": [{"categorie": ["B"]}],
         "work": [{"name": "Logistica Nord", "position": "Carrellista", "startDate": "2022-03"}]}
# risposte per ruolo, riconosciuto dalla prima riga del suo `system.md`
ANSWERS = {
    "Sei il Selezionatore": {"voto": 9, "debolezze": [], "blocca": False},
    "Sei il Redattore CV": {"label": "Carrellista", "summary": "Carrellista con patente B.", "skills_order": [],
                            "highlights": {}},
    "Sei il Copywriter": {"paragraphs": ["Gentili responsabili,",
                                         "sono un carrellista con patente B. [[work[0]+patenti[0]]]"]},
}


class RoleProvider(FakeProvider):
    """Provider cloud finto che risponde secondo il ruolo; un ruolo non previsto fa fallire il test."""

    answers: dict[str, Any] = {}

    def complete(self, messages: list[dict], *, model: str, system: str | None = None,
                 json_schema: dict | None = None, max_tokens: int = 4096) -> Completion:
        self.calls.append({"messages": messages, "model": model, "system": system, "max_tokens": max_tokens})
        role = next((k for k in self.answers if k in (system or "")), None)
        assert role is not None, f"ruolo AI non previsto: {(system or '')[:300]}"
        return Completion(json.dumps(self.answers[role], ensure_ascii=False), Usage(100, 50), model)


@pytest.fixture()
def env(db: Session, server: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_URLS", True)  # il finto ATS è su 127.0.0.1
    monkeypatch.setattr(files, "FILES_DIR", tmp_path / "files")
    monkeypatch.setattr(gate, "in_hours", lambda limits, now=None: True)  # l'ora permessa: il test gira sempre

    def fake_files(_session: Session, _profile: Profile, _job: Job) -> dict[str, str]:
        folder = Path(tempfile.mkdtemp(dir=tmp_path))
        (folder / "CV.pdf").write_bytes(b"%PDF-1.4 finto")
        return {"cv": str(folder / "CV.pdf")}

    monkeypatch.setattr(form_run, "prepare_files", fake_files)
    monkeypatch.setattr(qa, "link_checker", lambda url: True)
    vault.reset()
    vault.setup("password-test")
    db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
    db.exec(delete(MailAccount))  # type: ignore[call-overload]
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    db.commit()
    ai = RoleProvider([])
    ai.answers = dict(ANSWERS)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: ai)
    mail = FakeMailer()
    monkeypatch.setattr(mailer_mod, "mailer", mail)
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    # le ricette dell'amministratore lasciate da altri file di test (stesso modulo finto): ogni prova parte da zero
    db.exec(delete(FormRecipe).where(col(FormRecipe.owner_id) == owner.id))  # type: ignore[call-overload]
    profile = Profile(owner_id=owner.id, name=NAME, sheet=SHEET, contacts={"email": EMAIL})
    db.add(profile)
    db.add(MailAccount(address=EMAIL, smtp_host="smtp.example.com", owner_id=owner.id))
    db.commit()
    vault.put_secret(f"smtp:{EMAIL}", "app-password")
    update_settings(db, {"auto_apply": None, "auto_apply_daily_cap": None, "auto_apply_min_vote": None}, log=False)
    yield {"db": db, "profile": profile, "server": server, "ai": ai, "mail": mail}
    update_settings(db, {"auto_apply": None}, log=False)
    db.exec(delete(FormRecipe).where(col(FormRecipe.owner_id) == owner.id))  # type: ignore[call-overload]
    db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
    db.exec(delete(MailAccount))  # type: ignore[call-overload]
    db.commit()


def _job(env: Any, company: str, **data: str) -> Job:
    db = env["db"]
    job = Job(profile_id=env["profile"].id, status="pronto", raw_text="Cercasi carrellista con patente B.",
              url=data.get("apply_url"), data={"title": "Carrellista", "company": company, **data})
    db.add(job)
    db.flush()
    db.add(JobMatch(job_id=job.id, profile_id=env["profile"].id, score=85))  # voto 9
    db.commit()
    return job


def _kinds(db: Session, app: Application) -> list[str]:
    return [e.kind for e in db.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id))]


def _nothing_personal_left_the_pc(ai: RoleProvider) -> None:
    sent = ai.sent_text()
    assert ai.calls, "il Selezionatore deve aver letto la candidatura"
    for value in (NAME, "Lucia", "Verdi", PHONE, "333 0000000", EMAIL):
        assert value not in sent  # tutto il testo verso il cloud passa da `privacy.pseudonymize()`


def test_switch_off_by_default_sends_nothing(env: Any) -> None:
    db = env["db"]
    _job(env, "Ditta Spenta", apply_channel="email", apply_email="hr@ditta-spenta.example")
    assert gate.missing_pieces() == frozenset()  # I11: tutti i pezzi ci sono
    assert gate.auto_send_enabled(db) is False  # ma l'interruttore del capo è spento di serie
    assert auto_apply.send_due(db, env["profile"]) == []
    assert env["mail"].sent == [] and env["ai"].calls == []
    assert db.exec(select(Application).where(Application.profile_id == env["profile"].id)).all() == []


def test_switched_on_sends_one_email_by_itself_and_never_twice(env: Any) -> None:
    db, profile, mail = env["db"], env["profile"], env["mail"]
    _job(env, "Ditta Posta", apply_channel="email", apply_email="hr@ditta-posta.example")
    update_settings(db, {"auto_apply": True}, log=False)
    out = auto_apply.send_due(db, profile)
    assert [a.status for a in out] == ["inviata"], [a.reason for a in out]
    assert out[0].sent_by == "da_solo" and len(mail.sent) == 1 and mail.sent[0]["to"] == "hr@ditta-posta.example"
    _nothing_personal_left_the_pc(env["ai"])
    assert auto_apply.send_due(db, profile) == [] and len(mail.sent) == 1  # un secondo giro non ripete


def test_switched_on_fills_and_sends_a_form_by_itself(env: Any) -> None:
    db, profile = env["db"], env["profile"]
    url = f"{env['server']}/greenhouse.html"
    job = _job(env, "Acme Finta", apply_channel="form", apply_url=url)
    update_settings(db, {"auto_apply": True}, log=False)
    out = auto_apply.send_due(db, profile)
    assert [a.status for a in out] == ["in_compilazione"], [a.reason for a in out]
    tasks.run_pending(ignore_schedule=True)  # il task del modulo, come lo lancia il server
    db.expire_all()
    app = db.exec(select(Application).where(Application.job_id == job.id)).one()
    assert app.status == "inviata" and app.sent_by == "da_solo", app.reason
    kinds = _kinds(db, app)
    assert "invio_in_corso" in kinds and kinds.count("inviata") == 1
    assert db.exec(select(FormRecipe).where(FormRecipe.owner_id == profile.owner_id)).first() is not None  # imparata
    _nothing_personal_left_the_pc(env["ai"])
    assert env["mail"].sent == []  # il modulo non passa dalla posta
    assert auto_apply.send_due(db, profile) == []  # un secondo giro non ripete


def test_switched_on_replays_the_learned_recipe_with_its_privacy_consent(env: Any,
                                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    """Il secondo modulo dello stesso sito riparte dalla ricetta imparata: il consenso privacy obbligatorio è una
    regola fissa (come alla prima corsa), non una domanda per il capo."""
    db, profile = env["db"], env["profile"]
    monkeypatch.setattr(claims, "pace_wait", lambda *a, **k: None)  # il ritmo per sito ha i suoi test
    url = f"{env['server']}/greenhouse.html"
    sent: list[Application] = []
    update_settings(db, {"auto_apply": True}, log=False)
    for company in ("Acme Prima", "Acme Seconda"):
        job = _job(env, company, apply_channel="form", apply_url=url)
        assert [a.status for a in auto_apply.send_due(db, profile)] == ["in_compilazione"]
        tasks.run_pending(ignore_schedule=True)
        db.expire_all()
        sent.append(db.exec(select(Application).where(Application.job_id == job.id)).one())
    assert [(a.status, a.sent_by) for a in sent] == [("inviata", "da_solo")] * 2, [a.reason for a in sent]
    recipe = db.exec(select(FormRecipe).where(FormRecipe.owner_id == profile.owner_id)).all()
    assert len(recipe) == 1  # nessuna seconda ricetta imparata
    used = db.exec(select(ApplicationEvent).where(
        ApplicationEvent.kind == "ricetta", col(ApplicationEvent.application_id).in_([a.id for a in sent]))).all()
    assert [e.application_id for e in used] == [sent[1].id]  # solo la seconda corsa ha rieseguito la ricetta


def test_switched_on_with_an_empty_profile_prepares_and_sends_nothing(env: Any) -> None:
    """Profilo vuoto (§13, nessun campo obbligatorio): nessun errore, e la regola del profilo vuoto del cancello
    ferma «Da solo» prima di preparare, su entrambi i canali: nessun token, nessuna candidatura nel tetto, nessuna
    notifica per annuncio: una sola notifica con il motivo (revisione I11). Anche se l'AI scrivesse una lettera senza fatti, non partirebbe nulla."""
    from searchjob.notifications.models import Notification

    db, profile = env["db"], env["profile"]
    profile.sheet, profile.contacts = {}, {}
    db.add(profile)
    db.commit()
    env["ai"].answers["Sei il Copywriter"] = {"paragraphs": ["Gentili responsabili,",
                                                             "mi candido per la posizione di carrellista."]}
    env["ai"].answers["Sei il Redattore CV"] = {"label": "", "summary": "", "skills_order": [], "highlights": {}}
    url = f"{env['server']}/greenhouse.html"
    _job(env, "Ditta Vuota", apply_channel="form", apply_url=url)
    _job(env, "Ditta Vuota Posta", apply_channel="email", apply_email="hr@ditta-vuota.example")
    update_settings(db, {"auto_apply": True}, log=False)
    auto_apply.send_due(db, profile)  # nessun errore
    tasks.run_pending(ignore_schedule=True)
    db.expire_all()
    assert db.exec(select(Application).where(Application.profile_id == profile.id)).all() == []
    notes = db.exec(select(Notification).where(Notification.profile_id == profile.id)).all()
    assert [n.body for n in notes] == [gate.EMPTY_PROFILE]  # un esito visibile, uno solo (§13)
    assert env["mail"].sent == [] and env["ai"].calls == []  # nessun token speso
