import json
import threading
import time
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlmodel import Session, col, delete, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.core import tasks
from searchjob.jobs import search
from searchjob.jobs.models import Job, JobMatch, SearchRun, Source
from searchjob.jobs.sources import SearchQuery, register_adapter
from searchjob.jobs.sources.base import RawJob
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider


class _FakeAdapter:
    def __init__(self, kind: str, jobs: list[dict[str, Any]] | Exception, delay: float = 0) -> None:
        self.kind, self.jobs, self.delay, self.calls = kind, jobs, delay, 0

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        self.calls += 1
        time.sleep(self.delay)
        if isinstance(self.jobs, Exception):
            raise self.jobs
        now = datetime.now(UTC)
        return [RawJob(source_kind=self.kind, fetched_at=now, **j) for j in self.jobs]


class _Scorer:
    """Valutatore finto: fit 90 per i magazzinieri, 40 per gli altri; conta le chiamate."""

    is_local, name = False, "anthropic"

    def __init__(self) -> None:
        self.calls: list[str] = []

    def complete(self, messages: list[dict], *, model: str, system: str | None = None, **_: Any) -> Any:
        from searchjob.ai.providers.base import Completion, Usage

        payload = json.loads(messages[0]["content"])
        if "annunci" in payload:
            self.calls.append("lotto")
            results = [{"id": a["id"], "fit": 90 if "agazzin" in (a.get("title") or "") else 40,
                        "pros": [], "gaps": [], "scam_flags": []} for a in payload["annunci"]]
            return Completion(json.dumps({"results": results}), Usage(10, 10), model)
        self.calls.append("approfondita")
        return Completion(json.dumps({"posting": {}, "fit": 92, "pros": ["ok"], "gaps": [], "scam_flags": []}),
                          Usage(10, 10), model)

    def list_models(self) -> list[str]:
        return []


JOBS = [{"title": "Magazziniere", "company": "Alfa Srl", "location": "Bergamo", "url": "https://alfa.it/j/1"},
        {"title": "Contabile", "company": "Beta Srl", "location": "Bergamo", "url": "https://beta.it/j/2"},
        {"title": "Saldatore", "company": "Gamma Srl", "location": "Bergamo", "url": "https://gamma.it/j/3"}]


@pytest.fixture()
def env(db: Session, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    owner = db.exec(select(User)).first()
    assert owner is not None
    profile = Profile(owner_id=owner.id, name="Ricerca",
                      preferences={"roles_wanted": ["Magazziniere"], "zone": "Bergamo", "radius_km": 30,
                                   "roles_excluded": ["Saldatore"]})
    db.add_all([profile, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    scorer = _Scorer()
    monkeypatch.setattr(runner, "provider_factory", lambda conn: scorer)
    monkeypatch.setattr(search, "link_dead", lambda url, client=None: False)
    return {"profile": profile, "scorer": scorer, "db": db}


def _source(db: Session, profile: Profile, kind: str, status: str = "attiva") -> Source:
    source = Source(profile_id=profile.id, kind=kind, status=status)
    db.add(source)
    db.commit()
    return source


def test_pipeline_counts_and_threshold(env: dict[str, Any]) -> None:
    db, profile, scorer = env["db"], env["profile"], env["scorer"]
    register_adapter(_FakeAdapter("t_uno", JOBS))
    register_adapter(_FakeAdapter("t_due", [JOBS[0]]))  # lo stesso annuncio da un'altra fonte
    _source(db, profile, "t_uno")
    _source(db, profile, "t_due")
    _source(db, profile, "t_spenta", status="disattiva")
    run = search.run_search(db, profile)
    assert (run.collected, run.new, run.merged, run.excluded, run.scored, run.above_threshold) == (4, 3, 1, 1, 2, 1)
    assert run.status == "completata" and run.errors == [] and run.finished_at is not None
    assert scorer.calls == ["lotto", "approfondita"]
    saldatore = db.exec(select(Job).where(Job.profile_id == profile.id, Job.url == "https://gamma.it/j/3")).one()
    assert db.get(JobMatch, saldatore.id).excluded_reasons  # type: ignore[union-attr]
    again = search.run_search(db, profile)
    assert (again.new, again.scored) == (0, 0) and scorer.calls == ["lotto", "approfondita"]


def test_failing_source_does_not_stop_others(env: dict[str, Any]) -> None:
    db, profile = env["db"], env["profile"]
    register_adapter(_FakeAdapter("t_rotta", RuntimeError("Sito irraggiungibile")))
    register_adapter(_FakeAdapter("t_buona", [JOBS[0]]))
    bad = _source(db, profile, "t_rotta")
    _source(db, profile, "t_buona")
    run = search.run_search(db, profile)
    assert run.new == 1 and bad.status == "errore"
    assert any("Sito irraggiungibile" in e for e in run.errors) and run.status == "completata"


def test_failing_contacts_of_one_job_do_not_stop_the_search(env: dict[str, Any],
                                                             monkeypatch: pytest.MonkeyPatch) -> None:
    """Pulizia 5a: un SAVEPOINT per annuncio; l'errore va nel riepilogo (variabili locali, poi SearchRun)."""
    from searchjob.contacts import ingest
    from searchjob.jobs.models import JobContact

    db, profile = env["db"], env["profile"]
    with_mail = [{**j, "description": f"CV a hr@{j['company'].split()[0].lower()}.it"} for j in JOBS[:2]]
    register_adapter(_FakeAdapter("t_contatti", with_mail))
    _source(db, profile, "t_contatti")
    real = ingest.upsert_contact

    def broken(session, profile_id, data, link, **kw):  # type: ignore[no-untyped-def]
        if "beta" in (data.email or ""):
            raise RuntimeError("rubrica non disponibile")
        return real(session, profile_id, data, link, **kw)

    monkeypatch.setattr(ingest, "upsert_contact", broken)
    run = search.run_search(db, profile)
    assert run.status == "completata" and run.new == 2
    assert run.errors == ["Rubrica non aggiornata per 1 annuncio: i contatti restano nella scheda dell'annuncio"]
    assert "RuntimeError" not in " ".join(run.errors)
    mine = select(Job.id).where(Job.profile_id == profile.id)
    emails = {c.value for c in db.exec(select(JobContact).where(JobContact.kind == "email",
                                                                col(JobContact.job_id).in_(mine)))}
    assert emails == {"hr@alfa.it", "hr@beta.it"}  # la rubrica rotta non toglie i contatti dell'annuncio


def test_source_to_configure_is_not_an_error_and_is_retried(env: dict[str, Any]) -> None:
    from searchjob.jobs.sources.base import SourceNeedsSetup

    db, profile = env["db"], env["profile"]
    register_adapter(_FakeAdapter("t_senza_chiave", SourceNeedsSetup("Prova: inserisci la chiave API")))
    waiting = _source(db, profile, "t_senza_chiave")
    run = search.run_search(db, profile)
    assert waiting.status == "da_configurare" and run.errors == [] and run.status == "completata"
    register_adapter(_FakeAdapter("t_senza_chiave", [JOBS[0]]))  # chiave inserita: alla ricerca dopo riparte
    again = search.run_search(db, profile)
    assert again.new == 1 and waiting.status == "attiva" and waiting.last_error is None


def test_key_source_without_key_is_skipped_with_a_clear_status(env: dict[str, Any],
                                                               monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.core import keys
    from searchjob.jobs import sources

    db, profile = env["db"], env["profile"]
    monkeypatch.setattr(keys, "has_key", lambda service: False)
    monkeypatch.setitem(sources._ADAPTERS, "adzuna", _FakeAdapter("adzuna", [JOBS[0]]))
    adzuna = _source(db, profile, "adzuna")
    run = search.run_search(db, profile)
    assert run.errors == [] and run.new == 0 and run.status == "completata"  # saltata, non letta
    assert adzuna.status == "in_attesa_chiave" and "Serve la chiave Adzuna" in (adzuna.last_error or "")
    monkeypatch.setattr(keys, "has_key", lambda service: True)  # chiave inserita: alla ricerca dopo riparte
    again = search.run_search(db, profile)
    assert again.new == 1 and adzuna.status == "attiva" and adzuna.last_error is None


def test_concurrent_search_runs_once(env: dict[str, Any]) -> None:
    db, profile = env["db"], env["profile"]
    # deterministico: la prima ricerca resta dentro la fonte finché la seconda non ha risposto (prima: 0,5 s
    # di attesa e la speranza che il secondo thread arrivasse in tempo)
    entered, release = threading.Event(), threading.Event()

    class _Gate(_FakeAdapter):
        def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
            entered.set()
            assert release.wait(10), "la seconda ricerca non ha risposto"
            return super().fetch(source, query, client=client)

    slow = _Gate("t_lenta", [JOBS[0]])
    register_adapter(slow)
    _source(db, profile, "t_lenta")
    results: list[SearchRun] = []
    pid = profile.id  # letto una volta: la sessione condivisa `db` non va usata da più thread

    def go() -> None:
        with Session(db.get_bind()) as s:
            results.append(search.run_search(s, s.get(Profile, pid)))  # type: ignore[arg-type]

    first = threading.Thread(target=go)
    first.start()
    assert entered.wait(10), "la prima ricerca non è partita"
    go()  # seconda ricerca mentre la prima è in corso
    release.set()
    first.join(10)
    assert slow.calls == 1
    assert sorted(r.status for r in results) == ["completata", "in_corso"]
    assert len(db.exec(select(Job).where(Job.profile_id == profile.id)).all()) == 1


def test_stale_lock_ignored(env: dict[str, Any]) -> None:
    db, profile = env["db"], env["profile"]
    old = datetime.now(UTC) - timedelta(minutes=45)
    db.add(SearchRun(profile_id=profile.id, status="in_corso", started_at=old))
    db.commit()
    assert search.run_search(db, profile).status == "completata"


def test_empty_profile_broad_search_no_error(db: Session) -> None:
    owner = db.exec(select(User)).first()
    assert owner is not None
    empty = Profile(owner_id=owner.id, name="Vuoto")
    db.add(empty)
    db.commit()
    query = search.build_query(empty)
    assert query == SearchQuery()
    full = Profile(owner_id=owner.id, name="Scheda",
                   sheet={"basics": {"label": "Carrellista", "location": {"city": "Treviglio"}},
                          "work": [{"position": "Magazziniere"}, {"position": "Carrellista"}]})
    assert search.build_query(full) == SearchQuery(roles=["Carrellista", "Magazziniere"], zone="Treviglio")
    run = search.run_search(db, empty)
    assert run.status == "completata" and run.collected == 0 and run.errors == []


def test_dead_link_marks_job_inactive(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db, profile = env["db"], env["profile"]
    register_adapter(_FakeAdapter("email_alert_finta", [JOBS[0]]))
    monkeypatch.setattr(search, "LINK_CHECK_KINDS", {"email_alert_finta"})
    monkeypatch.setattr(search, "link_dead", lambda url, client=None: url == "https://alfa.it/j/1")
    _source(db, profile, "email_alert_finta")
    run = search.run_search(db, profile)
    job = db.exec(select(Job).where(Job.profile_id == profile.id)).one()
    assert job.active is False and run.scored == 0 and env["scorer"].calls == []


def test_link_dead_only_on_404(monkeypatch: pytest.MonkeyPatch) -> None:
    codes = {"https://x.it/404": 404, "https://x.it/410": 410, "https://x.it/999": 999, "https://x.it/ok": 200}

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(codes[str(request.url)])

    client = httpx.Client(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(search.jsonld, "limiter", search.jsonld.DomainRateLimiter(0))
    assert [search.link_dead(u, client) for u in codes] == [True, True, False, False]


def test_schedule_due_daily(db: Session) -> None:
    db.exec(delete(tasks.Task))  # type: ignore[call-overload]
    db.commit()
    owner = db.exec(select(User)).first()
    assert owner is not None
    fresh = Profile(owner_id=owner.id, name="Recente")
    stale = Profile(owner_id=owner.id, name="Vecchia")
    db.add_all([fresh, stale])
    db.commit()
    db.add_all([SearchRun(profile_id=fresh.id, status="completata", started_at=datetime.now(UTC)),
                SearchRun(profile_id=stale.id, status="completata",
                          started_at=datetime.now(UTC) - timedelta(hours=25))])
    db.commit()
    search.schedule_due()
    queued = [t.payload["profile_id"] for t in db.exec(select(tasks.Task).where(tasks.Task.kind == "search.run"))]
    assert str(stale.id) in queued and str(fresh.id) not in queued
    search.schedule_due()  # nessun doppione se è già in coda
    again = [t.payload["profile_id"] for t in db.exec(select(tasks.Task).where(tasks.Task.kind == "search.run"))]
    assert again.count(str(stale.id)) == 1


def test_search_api(client, superuser_token_headers, normal_user_token_headers) -> None:  # type: ignore[no-untyped-def]
    from searchjob.core.config import settings
    from searchjob.core.db import engine

    with Session(engine) as s:  # solo il task di questo test: quelli lasciati da altri test non si eseguono
        s.exec(delete(tasks.Task))  # type: ignore[call-overload]
        s.commit()
    api, h = settings.API_V1_STR, superuser_token_headers
    pid = client.post(f"{api}/profiles/", json={"name": f"ApiRicerca {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    assert client.get(f"{api}/profiles/{pid}/search/last", headers=h).json() is None
    first = client.post(f"{api}/profiles/{pid}/search", headers=h).json()
    second = client.post(f"{api}/profiles/{pid}/search", headers=h).json()
    assert first["id"] == second["id"] and first["kind"] == "search.run"
    assert client.post(f"{api}/profiles/{pid}/search", headers=normal_user_token_headers).status_code == 404
    tasks.run_pending(ignore_schedule=True)
    last = client.get(f"{api}/profiles/{pid}/search/last", headers=h).json()
    assert last["status"] == "completata"


def test_discovery_scheduled_only_with_roles(db: Session) -> None:
    from searchjob.jobs import discovery  # noqa: F401  (registra discovery.run)

    db.exec(delete(tasks.Task))  # type: ignore[call-overload]
    db.commit()
    owner = db.exec(select(User)).first()
    assert owner is not None
    empty = Profile(owner_id=owner.id, name="SenzaRuoli")
    with_roles = Profile(owner_id=owner.id, name="ConRuoli", preferences={"roles_wanted": ["Magazziniere"]})
    db.add_all([empty, with_roles])
    db.commit()
    search.schedule_due()
    queued = [t.payload["profile_id"] for t in db.exec(select(tasks.Task).where(tasks.Task.kind == "discovery.run"))]
    assert str(with_roles.id) in queued and str(empty.id) not in queued


def test_unscored_jobs_retried_and_errors_short(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.ai.providers.base import ProviderError

    db, profile, scorer = env["db"], env["profile"], env["scorer"]
    register_adapter(_FakeAdapter("t_riprova", [JOBS[0]]))
    _source(db, profile, "t_riprova")
    down = FakeProvider([ProviderError("unavailable", "x" * 300)] * 200)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: down)
    for i in range(30):
        db.add(ProviderConnection(kind="locale", provider="ollama", label=f"PC {i}"))
    db.commit()
    first = search.run_search(db, profile)
    assert first.scored == 0 and first.errors and all(len(e) <= 300 for e in first.errors)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: scorer)
    second = search.run_search(db, profile)
    assert second.new == 0 and second.scored == 1


def test_fallback_alert_link_not_checked(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """B20: l'annuncio nato dal ripiego «oggetto + primo link» non viene spento dal controllo del link."""
    db, profile = env["db"], env["profile"]
    asked: list[str] = []
    register_adapter(_FakeAdapter("email_alert_finta", [{**JOBS[0], "raw": {"ripiego": True}}]))
    monkeypatch.setattr(search, "LINK_CHECK_KINDS", {"email_alert_finta"})
    monkeypatch.setattr(search, "link_dead", lambda url, client=None: asked.append(url) or True)
    _source(db, profile, "email_alert_finta")
    search.run_search(db, profile)
    job = db.exec(select(Job).where(Job.profile_id == profile.id)).one()
    assert job.active is True and asked == []


def test_long_search_with_running_task_not_closed(env: dict[str, Any]) -> None:
    """B20: una ricerca lunga, con il suo task ancora in esecuzione, non si chiude come «interrotta»."""
    db, profile = env["db"], env["profile"]
    db.exec(delete(tasks.Task))  # type: ignore[call-overload]
    db.add(tasks.Task(kind="search.run", payload={"profile_id": str(profile.id)}, status="running"))
    db.add(SearchRun(profile_id=profile.id, status="in_corso", started_at=datetime.now(UTC) - timedelta(hours=2)))
    db.commit()
    assert search.last_run(db, profile.id).status == "in_corso"  # type: ignore[union-attr]
