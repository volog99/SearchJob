import json
import uuid
from typing import Any

import pytest
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.applications import quick_apply as qa
from searchjob.assistant.feedback import Feedback
from searchjob.core.config import settings
from searchjob.jobs.models import Job
from tests.fakes.fake_provider import FakeProvider

API = settings.API_V1_STR


def _events(body: str) -> list[tuple[str, dict]]:
    out = []
    for block in body.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines() if ": " in line)
        out.append((lines["event"], json.loads(lines["data"])))
    return out


@pytest.fixture()
def chat(client: Any, superuser_token_headers: dict[str, str], db: Session,
         monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    h = superuser_token_headers
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    db.commit()
    pid = client.post(f"{API}/profiles/", json={"name": f"Sse {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    cid = client.post(f"{API}/profiles/{pid}/conversations", json={}, headers=h).json()["id"]

    def answers(*items: dict) -> None:
        fake = FakeProvider([json.dumps(i, ensure_ascii=False) for i in items])
        monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    return {"h": h, "pid": pid, "cid": cid, "answers": answers}


def _say(client: Any, chat: dict[str, Any], text: str, headers: dict[str, str] | None = None) -> Any:
    return client.post(f"{API}/conversations/{chat['cid']}/messages", json={"text": text},
                       headers=headers or chat["h"])


def test_sse_stream_events(client: Any, chat: dict[str, Any], normal_user_token_headers: dict[str, str]) -> None:
    chat["answers"]({"strumento": "candidature", "argomenti": {}}, {"risposta": "Nessuna.", "proposta": None})
    r = _say(client, chat, "Ho candidature?")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    events = _events(r.text)
    assert [e for e, _ in events] == ["step", "message"] and events[1][1]["message"]["content"] == "Nessuna."
    assert _say(client, chat, "x", normal_user_token_headers).status_code == 404
    assert client.post(f"{API}/conversations/{chat['cid']}/messages", json={"text": ""},
                       headers=chat["h"]).status_code == 422


def test_confirm_once(client: Any, chat: dict[str, Any], db: Session, monkeypatch: pytest.MonkeyPatch,
                      normal_user_token_headers: dict[str, str]) -> None:
    job = Job(profile_id=uuid.UUID(chat["pid"]), data={"title": "Magazziniere", "apply_email": "hr@acmefinta.it"})
    db.add(job)
    db.commit()
    calls: list[uuid.UUID] = []
    real = qa.quick_apply

    def spy(session: Session, profile: Any, job_id: uuid.UUID, **kw: Any) -> Any:
        calls.append(job_id)
        return real(session, profile, job_id, **kw)
    monkeypatch.setattr("searchjob.api.routes.assistant.quick_apply", spy)
    chat["answers"]({"risposta": "Ti candido?", "proposta": {"tipo": "candidati", "etichetta": "Candidati",
                                                             "job_id": str(job.id)}})
    mid = _events(_say(client, chat, "Candidami").text)[-1][1]["message"]["id"]
    url = f"{API}/chat-messages/{mid}/confirm"
    assert client.post(url, headers=normal_user_token_headers).status_code == 404
    assert client.post(url, headers=chat["h"]).status_code == 200
    assert client.post(url, headers=chat["h"]).status_code == 409
    assert calls == [job.id]

    chat["answers"]({"risposta": "La invio.", "proposta": {"tipo": "segnalazione", "etichetta": "Invia",
                                                           "testo": "Il pulsante Salva non risponde"}})
    mid = _events(_say(client, chat, "Il pulsante Salva non va").text)[-1][1]["message"]["id"]
    client.post(f"{API}/chat-messages/{mid}/confirm", headers=chat["h"])
    client.post(f"{API}/chat-messages/{mid}/confirm", headers=chat["h"])
    found = db.exec(select(Feedback).where(Feedback.text == "Il pulsante Salva non risponde")).all()
    assert len(found) == 1
    listed = client.get(f"{API}/feedback", headers=chat["h"]).json()
    assert any(f["text"] == "Il pulsante Salva non risponde" for f in listed)
    assert client.get(f"{API}/feedback", headers=normal_user_token_headers).status_code == 403


def test_assistant_apply_only_prepares_the_preview(client: Any, chat: dict[str, Any], db: Session,
                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    """C0c: «Candidati» dall'Assistente non invia: prepara l'anteprima e dice dove premere «Conferma»."""
    from searchjob.applications.models import Application

    job = Job(profile_id=uuid.UUID(chat["pid"]), data={"title": "Magazziniere"})
    db.add(job)
    db.commit()
    ready = Application(profile_id=job.profile_id, job_id=job.id, status="anteprima")
    monkeypatch.setattr("searchjob.api.routes.assistant.quick_apply", lambda *a, **k: ready)
    chat["answers"]({"risposta": "Ti candido?", "proposta": {"tipo": "candidati", "etichetta": "Candidati",
                                                             "job_id": str(job.id)}})
    mid = _events(_say(client, chat, "Candidami").text)[-1][1]["message"]["id"]
    out = client.post(f"{API}/chat-messages/{mid}/confirm", headers=chat["h"]).json()
    assert out["esito"] == "anteprima" and "«Conferma»" in out["motivo"] and out["candidatura"] == str(ready.id)
    assert out["annuncio"] == str(job.id)  # C0d: la finestra dell'anteprima si apre nella stessa pagina


def test_message_without_proposal_cannot_be_confirmed(client: Any, chat: dict[str, Any]) -> None:
    chat["answers"]({"risposta": "Ciao.", "proposta": None})
    mid = _events(_say(client, chat, "Ciao").text)[-1][1]["message"]["id"]
    assert client.post(f"{API}/chat-messages/{mid}/confirm", headers=chat["h"]).status_code == 409


def test_confirm_atomic_against_concurrent_click(client: Any, chat: dict[str, Any], db: Session,
                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    """B18: se un altro clic conferma tra la lettura e il salvataggio, questa richiesta risponde 409."""
    from searchjob.api.routes import assistant as routes
    from searchjob.assistant.models import ChatMessage
    from searchjob.core.db import engine

    chat["answers"]({"risposta": "La invio.", "proposta": {"tipo": "segnalazione", "etichetta": "Invia",
                                                           "testo": "Doppio clic finto"}})
    mid = _events(_say(client, chat, "Segnala").text)[-1][1]["message"]["id"]
    real = routes.owned_conversation

    def racing(session: Session, user: Any, conv_id: uuid.UUID) -> Any:
        conv = real(session, user, conv_id)
        with Session(engine) as other:  # l'altro clic arriva qui e conferma per primo
            row = other.get(ChatMessage, uuid.UUID(mid))
            row.data = {**row.data, "confermata_il": "2026-11-11T10:00:00+00:00"}  # type: ignore[union-attr]
            other.add(row)
            other.commit()
        return conv

    monkeypatch.setattr(routes, "owned_conversation", racing)
    assert client.post(f"{API}/chat-messages/{mid}/confirm", headers=chat["h"]).status_code == 409
    assert db.exec(select(Feedback).where(Feedback.text == "Doppio clic finto")).all() == []
