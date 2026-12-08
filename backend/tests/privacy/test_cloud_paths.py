"""Tappa I0 (spec invio automatico avanzato §6.4, §11, §13): su ogni percorso che manda il profilo al cloud, il
provider finto non riceve né i campi di `CLOUD_EXCLUDED_BASICS` né i valori noti del profilo (data di nascita nei
4 formati, URL, città, CAP, indirizzo, telefono, provincia, albo), né i codici con forma o etichetta."""

import contextlib
import json
import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlmodel import Session, delete, select

from searchjob.agent_errors.models import AgentError
from searchjob.ai import runner
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.applications.models import Application
from searchjob.assistant.models import Conversation
from searchjob.companies.models import Company
from searchjob.contacts.models import Contact
from searchjob.jobs.models import Job, JobPosting
from searchjob.models import User
from searchjob.profiles import Sheet
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

ROLES_DIR = Path(__file__).parents[3] / "roles"
LEAKS = ("1987-04-03", "03/04/1987", "03-04-1987", "03.04.1987", "3/4/1987", "3 aprile 1987", "03/04/87", "Utopiana",
         "PF-4471", "Tigli", "20199", "Borgoliveto", "Valdinera", "giulia-finta-77", "giuliafinta77", "555 0199",
         "5550199", "RSSMRA80A01H501X", "AB12345")
FREE_TEXT = ("Badge del 03.04.1987 (rinnovo 03-04-1987, archivio 1987-04-03, nata il 3 aprile 1987, scadenza 03/04/87). "
             "Profilo linkedin.com/in/giulia-finta-77 e github.com/giuliafinta77. Sede a Borgoliveto, provincia di "
             "Valdinera, CAP 20199, Via dei Tigli 14, tel. 347 5550199. Cittadinanza: Utopiana. Iscritta all'Albo dei "
             "Periti Finti n. PF-4471, CF RSSMRA80A01H501X, matricola: AB12345.")
# La scheda come la salva l'app (`Sheet`): cittadinanza, albi e profili social esistono solo nel testo libero
SHEET = Sheet.model_validate({
    "basics": {"name": "Giulia Ferrandi", "label": "Magazziniera", "phone": "+39 347 555 0199",
               "url": "https://www.linkedin.com/in/giulia-finta-77/", "birthDate": "1987-04-03",
               "summary": f"Nata il 03/04/1987. {FREE_TEXT}",
               "location": {"address": "Via dei Tigli 14", "postalCode": "20199", "city": "Borgoliveto",
                            "region": "Valdinera"}},
    "work": [{"name": "Logistica Finta S.r.l.", "position": "Magazziniera", "location": "Borgoliveto",
              "startDate": "2015-01", "endDate": "2024-06", "summary": FREE_TEXT,
              "highlights": ["Gestione di 3 linee di carico", FREE_TEXT]}],
    "skills": [{"name": "Carrello elevatore"}]}).model_dump(mode="json", exclude_none=True)
POSTING = {"title": "Magazziniere", "company": "Acme Finta", "location": "Altrove", "description": "Turni su 3 linee."}


@pytest.fixture()
def env(monkeypatch: pytest.MonkeyPatch, db: Session) -> Iterator[dict[str, Any]]:
    for table in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name=f"I0 percorsi {uuid.uuid4().hex[:12]}", sheet=SHEET)  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    job = Job(profile_id=profile.id, data=POSTING, raw_text="Magazziniere a turni.")
    db.add(job)
    db.commit()
    app = Application(profile_id=profile.id, job_id=job.id, status="inviata", channel="email",
                      sent_at=datetime.now(UTC) - timedelta(days=10))
    contact = Contact(profile_id=profile.id, name="Paolo Finto", role="HR", company_name="Acme Finta",
                      email="paolo@acmefinta.example", tie_strength=2)
    company = Company(profile_id=profile.id, name="Acme Finta", domain="acmefinta.example")
    db.add_all([app, contact, company])
    db.commit()
    conv = Conversation(profile_id=profile.id)
    db.add(conv)
    db.commit()
    fake = FakeProvider([])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    yield {"db": db, "profile": profile, "job": job, "app": app, "contact": contact, "company": company,
           "conv": conv, "fake": fake}
    # le risposte finte non valide lasciano «output_fallito» per ogni ruolo: il database è condiviso dalla parte
    # di suite, e un test di un altro file che conta gli errori del suo ruolo li troverebbe (errori-i1a, I1a-8)
    db.rollback()
    db.exec(delete(AgentError))  # type: ignore[call-overload]
    db.commit()


def _letter(e: dict[str, Any]) -> Any:
    from searchjob.applications.letter import write_letter
    return write_letter(e["db"], e["profile"], JobPosting(**POSTING))


def _profile_letter(e: dict[str, Any]) -> Any:
    from searchjob.applications.profile_letter import write_general
    return write_general(e["db"], e["profile"])


def _interview(e: dict[str, Any]) -> Any:
    from searchjob.applications.interview import prepare_interview
    return prepare_interview(e["db"], e["profile"], e["app"])


def _stories(e: dict[str, Any]) -> Any:
    from searchjob.applications.stories import propose_stories
    return propose_stories(e["db"], e["profile"])


def _followup(e: dict[str, Any]) -> Any:
    from searchjob.applications.followup import draft_followup
    return draft_followup(e["db"], e["profile"], e["app"])


def _interview_sim(e: dict[str, Any]) -> Any:
    from searchjob.assistant.interview_sim import start_simulation
    return start_simulation(e["db"], e["profile"], e["app"])


def _chat_with_profile_tool(e: dict[str, Any]) -> Any:
    """`assistant/chat.py:50` con lo strumento «profilo» (`assistant/tools.py:54-58`): la scheda grezza, con i campi
    fuori schema (cittadinanza, albi), torna al modello nei «risultati»."""
    from searchjob.assistant.chat import chat_turn
    e["fake"].responses[:] = [json.dumps({"strumento": "profilo"}), json.dumps({"risposta": "ok"})]
    return list(chat_turn(e["db"], e["profile"], e["conv"], "Cosa c'è nel mio profilo?"))


def _checks(e: dict[str, Any]) -> Any:
    from searchjob.checks.rules import _ai_findings
    return _ai_findings(e["db"], e["profile"], Sheet.model_validate(SHEET))


def _company_letter(e: dict[str, Any]) -> Any:
    from searchjob.companies.letter import prepare_letter
    return prepare_letter(e["db"], e["profile"], e["company"], fetch=lambda url: "")


def _tailor(e: dict[str, Any]) -> Any:
    """Al posto di `cv/refresh.py:33` citato dallo spec (lì non c'è una chiamata all'AI): il Redattore del CV."""
    from searchjob.cv.tailor import tailor_cv
    return tailor_cv(e["db"], e["profile"], "Magazziniere a turni")


def _manual(e: dict[str, Any]) -> Any:
    from searchjob.jobs.manual import import_manual
    return import_manual(e["db"], e["profile"], None, "Cerchiamo magazziniere a turni, sede Altrove.")


def _score(e: dict[str, Any]) -> Any:
    from searchjob.jobs.score import score_batch
    return score_batch(e["db"], e["profile"], [e["job"]])


def _contact_email(e: dict[str, Any]) -> Any:
    from searchjob.contacts.actions import draft_email
    return draft_email(e["db"], e["profile"], e["contact"], "Chiedere un consiglio")


def _referral(e: dict[str, Any]) -> Any:
    from searchjob.contacts.crm import referral_draft
    return referral_draft(e["db"], e["profile"], e["contact"], e["job"])


PATHS: dict[str, Callable[[dict[str, Any]], Any]] = {
    "applications/letter.py:22": _letter, "profile_letter.py:101": _profile_letter,
    "interview.py:46": _interview, "stories.py:50": _stories, "followup.py:66": _followup,
    "assistant/interview_sim.py:76": _interview_sim, "assistant/chat.py:50+tools.py:54": _chat_with_profile_tool,
    "checks/rules.py:118": _checks, "companies/letter.py:95": _company_letter, "cv/tailor.py:38": _tailor,
    "jobs/manual.py:242": _manual, "jobs/score.py:104": _score, "contacts/actions.py:36": _contact_email,
    "contacts/crm.py:75": _referral,
}


def _assert_no_leak(fake: FakeProvider) -> None:
    assert fake.calls, "il percorso non ha chiamato il provider: il test non proverebbe nulla"
    # il testo così come l'ha ricevuto il modello: in `json.dumps(calls)` il payload è una stringa JSON con le
    # virgolette protette, e un controllo sulle chiavi («"birthDate"») passerebbe sempre
    sent = fake.sent_text()
    leaked = [v for v in LEAKS if v in sent]
    assert not leaked, leaked
    payloads = "\n".join(str(m.get("content")) for call in fake.calls for m in call["messages"])  # il system no:
    for key in ("birthDate", "cittadinanza", "postalCode", "address"):  # descrive lo schema delle risposte
        assert f'"{key}"' not in payloads, key


@pytest.mark.parametrize("path", PATHS, ids=list(PATHS))
def test_no_excluded_or_known_value_reaches_the_cloud(env: dict[str, Any], path: str) -> None:
    with contextlib.suppress(Exception):  # risposta finta non valida: conta solo che cosa è partito
        PATHS[path](env)
    if path.startswith("assistant/chat"):  # la seconda chiamata porta la scheda letta dallo strumento
        assert len(env["fake"].calls) == 2 and "Logistica Finta" in env["fake"].sent_text()
    _assert_no_leak(env["fake"])


ROLES = sorted(p.name for p in ROLES_DIR.iterdir() if (p / "role.yaml").exists() and not p.name.startswith("_"))
ON_PC = {"lettore_foto"}  # senza la scelta iniziale resta sul PC: non chiama il provider in cloud


@pytest.mark.parametrize("role", [r for r in ROLES if r not in ON_PC])
def test_every_role_gets_the_payload_filtered(env: dict[str, Any], role: str) -> None:
    """Il filtro sta in `run_role`: vale per ogni ruolo, a qualunque profondità del payload."""
    payload = {"profilo": SHEET, "risultati": [{"risultato": {"basics": {"cittadinanza": "Utopiana"}}}],
               "testo": FREE_TEXT}
    with contextlib.suppress(Exception):
        runner.run_role(role, payload, profile_id=env["profile"].id, session=env["db"])
    _assert_no_leak(env["fake"])
