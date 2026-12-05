"""Stringhe-spia dall'inizio alla fine (spec del monitor, «Dati personali»): lavori veri con `tasks.run_pending`,
documento con nome e testo spia, tipo inventato dall'Analista, fonte con email, percorso e query nel nome e
nell'indirizzo, messaggi d'errore, fasi di `report`, risposta del provider finto, profilo, errore del server su un
indirizzo con la query. Si leggono `/monitor/stream` e `/monitor/status` via HTTP: nessuna spia compare.

Il test deve fallire se un campo non viene ripulito (prova con `scripts/mutate.sh` su `monitor/clean.py`)."""

import json
import uuid
from collections.abc import Generator
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete, select

from searchjob import monitor
from searchjob.ai import runner
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.api.routes import monitor as route
from searchjob.api.routes import tasks as tasks_route
from searchjob.companies import find as companies
from searchjob.companies.models import CompanyCandidate
from searchjob.core import tasks
from searchjob.core.config import settings
from searchjob.core.db import engine
from searchjob.documents.ingest import ingest_upload
from searchjob.jobs import find_sources
from searchjob.jobs import manual as _manual  # noqa: F401 - registra `job.import`
from searchjob.jobs.models import Source
from searchjob.jobs.sources import SearchQuery, fetch_source, register_adapter
from searchjob.jobs.sources.base import RawJob
from searchjob.main import app
from searchjob.models import User
from searchjob.privacy import consent_tokens
from searchjob.profiles import proposals  # noqa: F401 - registra `document.analyze`
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

API = settings.API_V1_STR
SPY = "zqspia"  # ogni spia contiene questa radice; si cerca senza maiuscole
PHONE = "3337654321"
# una parola semplice nel nome della fonte si vede: limite dichiarato dallo spec, qui non è una spia
SOURCE_NAME = f"Annunci {SPY}mail@posta.it 333 765 4321 https://portale.it/{SPY}percorso?q={SPY}query"


class _SpyAdapter:
    kind = "finta_spia"

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        raise RuntimeError(f"{SPY}errorefonte {source.config.get('url')}")


@pytest.fixture()
def env(db: Session, tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> Generator[dict[str, Any]]:
    from searchjob.core import files
    from searchjob.core.vault import vault

    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    monkeypatch.setattr(route, "STREAM_SECONDS", 0.3)
    monkeypatch.setattr(route, "POLL_SECONDS", 0.05)
    route.forget_ollama()
    vault.reset()
    vault.setup("password-test")
    consent_tokens.clear()
    db.exec(delete(tasks.Task))  # type: ignore[call-overload]
    for table in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    profile = Profile(owner_id=owner.id, name=f"{SPY}profilo", sheet={"basics": {
        "name": f"Mario {SPY}cognome", "email": f"{SPY}email@posta.it", "phone": PHONE}})
    db.add(profile)
    db.add(ProviderConnection(kind="api", provider="anthropic", label=f"{SPY}collegamento"))
    db.add(RoleSetting(role="lettore_foto", chosen_at=datetime.now(UTC)))
    db.commit()
    db.refresh(profile)
    register_adapter(_SpyAdapter())  # type: ignore[arg-type]
    source = Source(profile_id=profile.id, kind="finta_spia", name=SOURCE_NAME, status="attiva",
                    config={"url": f"https://portale.it/{SPY}indirizzo?utente={SPY}utente"})
    db.add(source)
    db.commit()
    answer = json.dumps({"doc_type": f"Lettera {SPY}tipo", "category": "lavoro", "expiry": None, "patches": [
        {"op": "add", "path": "skills", "value": {"name": f"{SPY}competenza"}}], "nota": f"{SPY}risposta"})
    fakes = {f"{SPY}collegamento": FakeProvider([answer] * 5)}
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fakes[conn.label])
    monitor.clear()
    yield {"db": db, "profile": profile, "source_id": source.id}
    monitor.clear()
    route.forget_ollama()
    db.rollback()
    for table in (tasks.Task, AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.commit()


def _spy_task(source_id: uuid.UUID) -> Any:
    def run(payload: dict) -> dict:
        tasks.report(30, f"Fase {payload['nota']} {SPY}report")
        with Session(engine) as session:
            source = session.get(Source, source_id)
            assert source is not None
            fetch_source(session, source, SearchQuery(roles=[f"{SPY}ruolo"]), httpx.Client())
        raise ValueError(f"{SPY}errorelavoro {SPY}mail@posta.it")

    return run


def _boom(*_a: Any) -> None:
    raise RuntimeError(f"{SPY}erroreserver")


def test_no_spy_reaches_the_stream_or_the_status(env: dict[str, Any], client: TestClient, monkeypatch: pytest.MonkeyPatch,
                                                 superuser_token_headers: dict[str, str]) -> None:
    ingest_upload(env["db"], env["profile"], f"{SPY}file-mario.txt",
                  f"Busta paga di Mario {SPY}testo, netto in busta".encode())
    tasks.register("t.monitor.spia", _spy_task(env["source_id"]))
    tasks.submit("t.monitor.spia", {"nota": f"{SPY}payload", "email": f"{SPY}payload@posta.it"})
    # URL aggiunto a mano, comune e nome azienda, link e testo importati
    monkeypatch.setattr(find_sources, "_classify", lambda *a: None)
    with pytest.raises(ValueError):
        find_sources.add_by_hand(env["db"], env["profile"], f"https://portale.it/{SPY}amano?q={SPY}mano@posta.it")
    monkeypatch.setattr(companies.web_finder, "find",
                        lambda *a: [CompanyCandidate(name=f"{SPY}azienda", found_by=["web"])])
    monkeypatch.setattr(companies.places, "api_key", lambda: None)
    monkeypatch.setattr(companies, "find_comune", lambda town: None)
    companies.find_companies(env["db"], env["profile"], sector="logistica", comune=f"{SPY}comune")
    tasks.submit("job.import", {"profile_id": str(env["profile"].id), "url": f"https://portale.it/{SPY}link",
                                "text": f"Cercasi {SPY}importato, scrivere a {SPY}hr@posta.it"})
    for _ in range(4):  # lettura del documento, lavoro spia, analisi del documento, importazione
        tasks.run_pending(ignore_schedule=True)
    monkeypatch.setattr(tasks_route, "_visible_task", _boom)
    failing = TestClient(app, raise_server_exceptions=False)
    assert failing.get(f"{API}/tasks/{uuid.uuid4()}?q={SPY}query", headers=superuser_token_headers).status_code == 500

    stream = client.get(f"{API}/monitor/stream", headers=superuser_token_headers)
    status = client.get(f"{API}/monitor/status", headers=superuser_token_headers)
    assert stream.status_code == 200 and status.status_code == 200
    # il test non è vuoto: ci sono gli eventi di ogni punto di emissione
    kinds = {json.loads(line[5:])["event"]["type"] for line in stream.text.splitlines() if line.startswith("data:")}
    assert {"attivita", "fonte", "ai", "documento", "errore_server", "scoperta", "aziende", "import"} <= kinds
    assert "portale.it" in stream.text  # dell'indirizzo resta solo l'host
    for body in (stream.text, status.text):
        lowered = body.lower()
        assert SPY not in lowered, lowered[max(0, lowered.find(SPY) - 200):lowered.find(SPY) + 80]
        assert PHONE not in body and "333 765 4321" not in body and "posta.it" not in lowered
