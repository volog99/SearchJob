import json
import uuid
from typing import Any

import pytest
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.applications.models import Application
from searchjob.assistant import chat
from searchjob.assistant.models import ChatMessage, Conversation
from searchjob.jobs.models import Job, JobMatch
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

SHEET = {"basics": {"name": "Lucia Verdi", "phone": "+39 333 1234567", "email": "lucia.finta@example.com"},
         "work": [{"name": "Logistica Finta", "position": "Magazziniere"}]}


@pytest.fixture()
def env(db: Session, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name="Lucia Verdi", sheet=SHEET)  # type: ignore[union-attr]
    db.add_all([profile, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    job = Job(profile_id=profile.id, data={"title": "Carrellista", "company": "Acme Finta"})
    db.add(job)
    db.commit()
    db.add_all([JobMatch(job_id=job.id, profile_id=profile.id, score=82),
                Application(profile_id=profile.id, job_id=job.id, status="inviata")])
    conv = Conversation(profile_id=profile.id)
    db.add(conv)
    db.commit()

    def answers(*items: dict) -> FakeProvider:
        fake = FakeProvider([json.dumps(i, ensure_ascii=False) for i in items])
        monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
        return fake
    return {"db": db, "profile": profile, "conv": conv, "job": job, "answers": answers}


def _turn(env: dict[str, Any], text: str) -> list[dict]:
    return list(chat.chat_turn(env["db"], env["profile"], env["conv"], text))


def test_tool_loop_and_final_answer(env: dict[str, Any]) -> None:
    env["answers"]({"strumento": "candidature", "argomenti": {}},
                   {"risposta": "Hai 1 candidatura inviata.", "proposta": None})
    events = _turn(env, "Quante candidature ho?")
    assert [e["type"] for e in events] == ["step", "message"]
    assert events[0]["label"] == "Consulto le candidature…"
    msgs = env["db"].exec(select(ChatMessage).where(ChatMessage.conversation_id == env["conv"].id)).all()
    assert [m.role for m in msgs] == ["user", "assistant"] and msgs[1].content == "Hai 1 candidatura inviata."


def test_tools_scoped_to_profile(env: dict[str, Any]) -> None:
    db = env["db"]
    other = Profile(owner_id=env["profile"].owner_id, name="Altro")
    db.add(other)
    db.commit()
    secret = Job(profile_id=other.id, data={"title": "Posizione Segretissima", "company": "Zeta"})
    db.add(secret)
    db.commit()
    fake = env["answers"]({"strumento": "annuncio", "argomenti": {"id": str(secret.id)}},
                          {"strumento": "annuncio", "argomenti": {"id": "non-un-uuid"}},
                          {"risposta": "Non trovato.", "proposta": None})
    _turn(env, "Dimmi di quell'annuncio")
    sent = json.dumps(fake.calls, ensure_ascii=False)
    assert "Segretissima" not in sent and sent.count("non trovato") >= 2


def test_step_limit_and_invalid_output(env: dict[str, Any]) -> None:
    env["answers"](*[{"strumento": "profilo", "argomenti": {}}] * 10)
    events = _turn(env, "Ciclo infinito")
    assert [e["type"] for e in events].count("step") == chat.MAX_STEPS
    assert events[-1]["type"] == "message" and events[-1]["message"]["content"] == chat.FALLBACK
    env["answers"]("non è json", "nemmeno questo")
    events = _turn(env, "Rotto")
    assert events[-1]["type"] == "error" and "output non valido" in events[-1]["label"]


def test_privacy_tool_results_pseudonymized(env: dict[str, Any]) -> None:
    fake = env["answers"]({"strumento": "profilo", "argomenti": {}},
                          {"risposta": "Ciao <NOME_1>, ho letto la scheda.", "proposta": None})
    events = _turn(env, "Chi sono? Sono Lucia Verdi")
    sent = json.dumps(fake.calls, ensure_ascii=False)
    assert "Lucia Verdi" not in sent and "333 1234567" not in sent and "lucia.finta@example.com" not in sent
    assert "Magazziniere" in sent  # i fatti utili restano (i nomi propri possono essere mascherati per prudenza)
    assert "Lucia Verdi" in events[-1]["message"]["content"]


def test_empty_profile_no_crash(db: Session, env: dict[str, Any]) -> None:
    empty = Profile(owner_id=env["profile"].owner_id, name="Vuoto")
    db.add(empty)
    db.commit()
    conv = Conversation(profile_id=empty.id)
    db.add(conv)
    db.commit()
    env["answers"](*[{"strumento": n, "argomenti": {}} for n in ("profilo", "preferenze", "annunci", "candidature")],
                   {"risposta": "Il profilo è vuoto.", "proposta": None})
    events = list(chat.chat_turn(db, empty, conv, "Che cosa ho?"))
    assert events[-1]["type"] == "message"


def test_guide_and_settings_tools(env: dict[str, Any]) -> None:
    fake = env["answers"]({"strumento": "guida", "argomenti": {"argomento": "cassaforte"}},
                          {"strumento": "impostazioni", "argomenti": {}},
                          {"risposta": "Ecco.", "proposta": None})
    _turn(env, "Come sblocco la cassaforte?")
    sent = json.dumps(fake.calls, ensure_ascii=False)
    assert "master password" in sent.lower() and "score_threshold" in sent
    assert uuid  # import usato


def test_settings_tool_with_dates_is_json(env: dict[str, Any]) -> None:
    """B4: lo strumento «impostazioni» funziona anche con date nelle impostazioni."""
    from datetime import UTC, datetime

    from searchjob.assistant.tools import _settings
    from searchjob.settings.service import update_settings

    db = env["db"]
    update_settings(db, {"spont_paused_until": datetime(2026, 11, 12, 9, tzinfo=UTC)})
    try:
        assert "2026-11-12" in json.dumps(_settings(db, None, {}))  # type: ignore[arg-type]
    finally:
        update_settings(db, {"spont_paused_until": None})
