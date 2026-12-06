"""R5, Nuova ricerca: ricerche salvate complete (F12), stima (F13), filtri verso le fonti (F14), ferma e rimanda
(F15), eventi per fonte (F16). Solo dati finti, nessuna rete."""

import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete, select

from searchjob.api.routes import search_estimate
from searchjob.core import tasks
from searchjob.core.config import settings
from searchjob.core.db import engine
from searchjob.jobs import search
from searchjob.jobs.models import Job, JobMatch, SearchRun, Source
from searchjob.jobs.saved_search import SavedSearch
from searchjob.jobs.sources import SearchQuery, register_adapter
from searchjob.jobs.sources.base import RawJob
from searchjob.models import User
from searchjob.notifications.models import Notification
from searchjob.profiles.models import Profile
from tests.jobs.test_search import JOBS, _FakeAdapter, _source, env  # noqa: F401  (fixture condivisa)

API = settings.API_V1_STR


def _profile(db: Session) -> Profile:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"R5 {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    return p


def _job(db: Session, p: Profile, title: str, **data: Any) -> Job:
    job = Job(profile_id=p.id, source="prova", data={"title": title, "location": "Bergamo", **data}, status="pronto")
    db.add(job)
    db.add(JobMatch(job_id=job.id, profile_id=p.id, score=80))
    db.commit()
    return job


# ---- F12: ricerche salvate complete ---------------------------------------------------------------------------


def test_saved_search_keeps_frequency_alert_and_duplicates(client: TestClient, superuser_token_headers: dict[str, str],
                                                           db: Session) -> None:
    p, h = _profile(db), superuser_token_headers
    base = f"{API}/profiles/{p.id}/saved-searches"
    made = client.post(base, headers=h, json={"name": "Magazzino", "filters": {"ruoli": "Magazziniere", "raggio": 30},
                                              "frequency": "giornaliera", "alert": True}).json()
    assert (made["frequency"], made["alert"], made["last_run_at"]) == ("giornaliera", True, None)
    assert made["filters"] == {"ruoli": "Magazziniere", "raggio": 30}
    copy = client.post(f"{base}/{made['id']}/duplicate", headers=h).json()
    assert copy["name"] == "Magazzino (copia)" and copy["filters"] == made["filters"]
    assert (copy["frequency"], copy["alert"]) == ("manuale", False)  # la copia non si ripete da sola
    assert len(client.get(base, headers=h).json()) == 2


def test_alert_needs_a_frequency_and_unknown_frequency_is_refused(client: TestClient,
                                                                   superuser_token_headers: dict[str, str],
                                                                   db: Session) -> None:
    p, h = _profile(db), superuser_token_headers
    base = f"{API}/profiles/{p.id}/saved-searches"
    manual = client.post(base, headers=h, json={"name": "A mano", "alert": True}).json()
    assert manual["frequency"] == "manuale" and manual["alert"] is False  # «solo a mano»: niente avvisi
    on = client.patch(f"{base}/{manual['id']}", headers=h, json={"frequency": "settimanale", "alert": True}).json()
    assert (on["frequency"], on["alert"]) == ("settimanale", True)
    off = client.patch(f"{base}/{manual['id']}", headers=h, json={"frequency": "manuale"}).json()
    assert off["alert"] is False
    assert client.post(base, headers=h, json={"name": "X", "frequency": "ogni_minuto"}).status_code == 422


def test_empty_profile_and_old_rows_do_not_break(client: TestClient, superuser_token_headers: dict[str, str],
                                                 db: Session) -> None:
    p, h = _profile(db), superuser_token_headers
    old = SavedSearch(profile_id=p.id, name="Vecchia", filters={})  # creata prima della migrazione: valori di serie
    db.add(old)
    db.commit()
    row = client.get(f"{API}/profiles/{p.id}/saved-searches", headers=h).json()[0]
    assert (row["frequency"], row["alert"], row["last_run_at"]) == ("manuale", False, None)


def test_duplicate_and_run_of_another_profile_are_not_reachable(client: TestClient,
                                                                superuser_token_headers: dict[str, str],
                                                                db: Session) -> None:
    mine, other = _profile(db), _profile(db)
    row = SavedSearch(profile_id=other.id, name="Altrui", filters={})
    db.add(row)
    db.commit()
    h = superuser_token_headers
    for action in ("duplicate", "run"):
        assert client.post(f"{API}/profiles/{mine.id}/saved-searches/{row.id}/{action}", headers=h).status_code == 404


# ---- F13: stima ---------------------------------------------------------------------------------------------------


def test_estimate_counts_collected_jobs_with_every_filter_empty(client: TestClient,
                                                                superuser_token_headers: dict[str, str],
                                                                db: Session) -> None:
    p, h = _profile(db), superuser_token_headers
    url = f"{API}/profiles/{p.id}/search-estimate"
    assert client.post(url, headers=h, json={"filters": {}}).json() == {"count": 0, "total": 0, "sources": 0}
    _job(db, p, "Magazziniere", contract="Tempo indeterminato")
    _job(db, p, "Cuoco", contract="Determinato")
    scartato = _job(db, p, "Magazziniere scartato")
    db.merge(JobMatch(job_id=scartato.id, profile_id=p.id, score=80, status="scartato"))
    db.commit()
    db.add(Source(profile_id=p.id, kind="t_stima", status="attiva"))
    db.commit()
    empty = {"q": "", "luogo": "", "ruoli": "", "escludi": "", "contratto": "", "remoto": False, "ral": 0}
    assert client.post(url, headers=h, json={"filters": empty}).json() == {"count": 2, "total": 2, "sources": 1}
    one = client.post(url, headers=h, json={"filters": {"ruoli": "magazziniere"}}).json()
    assert (one["count"], one["total"]) == (1, 2)
    assert client.post(url, headers=h, json={"filters": {"contratto": "determinato"}}).json()["count"] == 2  # sottostringa
    assert client.post(url, headers=h, json={"filters": {"escludi": "cuoco"}}).json()["count"] == 1
    assert client.post(url, headers=h, json={"filters": {"estraneo": {"a": 1}}}).json()["count"] == 2  # annidato ignorato


def test_estimate_of_another_profile_is_not_reachable(client: TestClient, normal_user_token_headers: dict[str, str],
                                                      db: Session) -> None:
    p = _profile(db)
    assert client.post(f"{API}/profiles/{p.id}/search-estimate", headers=normal_user_token_headers,
                       json={"filters": {}}).status_code == 404


# ---- F14: filtri verso le fonti -----------------------------------------------------------------------------------


def test_adzuna_asks_for_the_chosen_age_and_30_days_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.core import keys
    from searchjob.jobs.sources.adzuna import AdzunaAdapter

    monkeypatch.setattr(keys, "get_key", lambda name: {"app_id": "ID-FINTO", "app_key": "CHIAVE-FINTA"})
    monkeypatch.setattr(keys, "record_use", lambda _id: None)
    seen: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(dict(request.url.params))
        return httpx.Response(200, json={"results": []})

    source = Source(profile_id=uuid.uuid4(), kind="adzuna")
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        AdzunaAdapter().fetch(source, SearchQuery(roles=["Magazziniere"], max_days_old=7), client=client)
        AdzunaAdapter().fetch(source, SearchQuery(roles=["Magazziniere"]), client=client)
    assert [p["max_days_old"] for p in seen] == ["7", "30"]


def test_jooble_sends_the_radius_only_when_there_is_one(monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.core import keys
    from searchjob.jobs.sources.jooble import JoobleAdapter

    monkeypatch.setattr(keys, "get_key", lambda name: {"api_key": "CHIAVE-FINTA", "_id": None})
    monkeypatch.setattr(keys, "record_use", lambda _id: None)
    bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content))
        return httpx.Response(200, json={"jobs": []})

    source = Source(profile_id=uuid.uuid4(), kind="jooble")
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        JoobleAdapter().fetch(source, SearchQuery(roles=["Cuoco"], zone="Bergamo", radius_km=25), client=client)
        JoobleAdapter().fetch(source, SearchQuery(roles=["Cuoco"], zone="Bergamo"), client=client)
    assert bodies[0]["radius"] == "25" and "radius" not in bodies[1]


def test_saved_filters_change_only_what_they_say() -> None:
    base = SearchQuery(roles=["Cuoco"], zone="Milano", radius_km=20)
    assert search.with_filters(base, {}) == base  # filtri vuoti: le Preferenze come sono
    assert search.with_filters(base, {"ruoli": "Magazziniere; Carrellista", "giorni": 3}) == SearchQuery(
        roles=["Magazziniere", "Carrellista"], zone="Milano", radius_km=20, max_days_old=3)
    moved = search.with_filters(base, {"luogo": "Bergamo"})
    assert (moved.zone, moved.radius_km) == ("Bergamo", None)  # il raggio di Milano non vale per Bergamo
    assert search.with_filters(base, {"luogo": "Bergamo", "raggio": 50}).radius_km == 50
    assert search.with_filters(base, {"raggio": True, "giorni": "x"}) == base  # valori strani ignorati


# ---- ricerca salvata ripetuta, eventi, ferma -------------------------------------------------------------------


class _Spy(_FakeAdapter):
    def __init__(self, kind: str, jobs: Any) -> None:
        super().__init__(kind, jobs)
        self.queries: list[SearchQuery] = []

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        self.queries.append(query)
        return super().fetch(source, query, client=client)


def test_saved_search_run_uses_its_filters_events_come_in_order_and_alert_notifies(env: dict[str, Any]) -> None:  # noqa: F811
    db, profile = env["db"], env["profile"]
    spy = _Spy("t_salvata", JOBS)
    register_adapter(spy)
    register_adapter(_FakeAdapter("t_rotta5", RuntimeError("Sito irraggiungibile")))
    _source(db, profile, "t_salvata")
    broken = _source(db, profile, "t_rotta5", status="errore")  # già in errore: la ricerca ci riprova
    saved = SavedSearch(profile_id=profile.id, name="Carrellisti", filters={"ruoli": "Carrellista", "giorni": 3},
                        frequency="giornaliera", alert=True)
    db.add(saved)
    db.commit()
    run = search.run_search(db, profile, saved)
    assert spy.queries[0].roles == ["Carrellista"] and spy.queries[0].max_days_old == 3
    assert run.saved_search_id == saved.id
    states = [(e["seq"], e["source"] if e["source"] != "Ricerca" else "", e["state"]) for e in run.events]
    assert [s[0] for s in states] == list(range(1, len(states) + 1))  # in ordine, senza buchi
    kinds = [e["state"] for e in run.events]
    assert kinds.index("nuovo_tentativo") < kinds.index("errore") and "risposta" in kinds
    answered = next(e for e in run.events if e["state"] == "risposta")
    assert answered["count"] == len(JOBS)
    db.refresh(saved)
    assert saved.last_run_at is not None
    assert broken.status == "errore"
    assert db.exec(select(Notification).where(Notification.profile_id == profile.id,
                                              Notification.title.like("«Carrellisti»%"))).first() is not None  # type: ignore[attr-defined]


def test_saved_search_without_alert_does_not_notify(env: dict[str, Any]) -> None:  # noqa: F811
    db, profile = env["db"], env["profile"]
    register_adapter(_FakeAdapter("t_senza_avviso", JOBS))
    _source(db, profile, "t_senza_avviso")
    saved = SavedSearch(profile_id=profile.id, name="Muta", filters={}, frequency="giornaliera", alert=False)
    db.add(saved)
    db.commit()
    search.run_search(db, profile, saved)
    assert db.exec(select(Notification).where(Notification.profile_id == profile.id,
                                              Notification.title.like("«Muta»%"))).first() is None  # type: ignore[attr-defined]


def test_stop_keeps_what_was_collected_and_skips_the_rest(env: dict[str, Any]) -> None:  # noqa: F811
    db, profile = env["db"], env["profile"]

    class _StopAfterFirst(_FakeAdapter):
        def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
            if self.calls == 0:  # «Ferma» premuto mentre la prima fonte risponde, solo nel primo giro
                search.request_stop(profile.id)
            return super().fetch(source, query, client=client)

    first, second = _StopAfterFirst("t_prima", [JOBS[0]]), _FakeAdapter("t_seconda", [JOBS[1]])
    register_adapter(first)
    register_adapter(second)
    _source(db, profile, "t_prima")
    _source(db, profile, "t_seconda")
    run = search.run_search(db, profile)
    assert run.status == "completata" and second.calls == 0  # la seconda fonte non è letta
    assert run.collected == 1 and run.scored == 0  # niente valutazione: l'AI non spende per una ricerca fermata
    assert any("fermata" in n for n in run.notes) and run.events[-1]["state"] == "fermata"
    assert db.exec(select(Job).where(Job.profile_id == profile.id)).all()  # l'annuncio raccolto resta
    assert profile.id not in search._stops  # il «Ferma» vale per un giro solo
    again = search.run_search(db, profile)
    assert again.scored >= 1 and second.calls == 1  # la ricerca dopo riparte e valuta quelli rimasti


def test_schedule_due_repeats_saved_searches_by_frequency(db: Session) -> None:
    p = _profile(db)
    now = datetime.now(UTC)
    old, fresh = now - timedelta(days=2), now - timedelta(hours=2)
    db.add_all([SavedSearch(profile_id=p.id, name="Ogni giorno", frequency="giornaliera", last_run_at=old),
                SavedSearch(profile_id=p.id, name="Settimana", frequency="settimanale", last_run_at=old),
                SavedSearch(profile_id=p.id, name="A mano", frequency="manuale", last_run_at=None),
                SavedSearch(profile_id=p.id, name="Appena fatta", frequency="giornaliera", last_run_at=fresh)])
    db.add(SearchRun(profile_id=p.id, status="completata", finished_at=now))  # la ricerca di sempre è fresca
    db.commit()
    with Session(engine) as s:
        s.exec(delete(tasks.Task))  # type: ignore[call-overload]
        s.commit()
    search.schedule_due()
    with Session(engine) as s:
        queued = [t for t in s.exec(select(tasks.Task).where(tasks.Task.kind == "search.run")).all()
                  if t.payload.get("profile_id") == str(p.id)]
        chosen = [t.payload.get("saved_search_id") for t in queued]
    assert len(chosen) == 1  # una alla volta
    name = db.get(SavedSearch, uuid.UUID(chosen[0]))
    assert name is not None and name.name == "Ogni giorno"  # la più in ritardo tra quelle dovute; «A mano» mai


# ---- API: ripeti, ferma, rimanda, eventi --------------------------------------------------------------------


def _clean_tasks() -> None:
    with Session(engine) as s:
        s.exec(delete(tasks.Task))  # type: ignore[call-overload]
        s.commit()


def test_run_saved_stop_postpone_and_undo(client: TestClient, superuser_token_headers: dict[str, str],
                                          normal_user_token_headers: dict[str, str], db: Session) -> None:
    _clean_tasks()
    p, h = _profile(db), superuser_token_headers
    saved = client.post(f"{API}/profiles/{p.id}/saved-searches", headers=h, json={"name": "Ripeti"}).json()
    task = client.post(f"{API}/profiles/{p.id}/saved-searches/{saved['id']}/run", headers=h).json()
    assert task["kind"] == "search.run" and task["payload"]["saved_search_id"] == saved["id"]
    again = client.post(f"{API}/profiles/{p.id}/saved-searches/{saved['id']}/run", headers=h).json()
    assert again["id"] == task["id"]  # una sola ricerca in coda
    tid = task["id"]
    assert client.post(f"{API}/tasks/{tid}/postpone", headers=normal_user_token_headers).status_code == 404
    late = client.post(f"{API}/tasks/{tid}/postpone", headers=h).json()
    delay = datetime.fromisoformat(late["run_after"]).replace(tzinfo=UTC) - datetime.now(UTC)
    assert timedelta(minutes=55) < delay <= timedelta(hours=1)
    assert tasks.run_pending() == 0  # rimandata: il worker non la prende
    listed = client.get(f"{API}/tasks/active", headers=h).json()
    assert any(t["id"] == tid and t["status"] == "queued" and t["run_after"] for t in listed)  # la barra lo sa
    mine = next(t for t in listed if t["id"] == tid)  # di che profilo e di quale ricerca salvata è
    assert mine["profile_id"] == str(p.id) and mine["saved_search_id"] == saved["id"]
    now = client.post(f"{API}/tasks/{tid}/run-now", headers=h).json()  # Annulla
    assert datetime.fromisoformat(now["run_after"]).replace(tzinfo=UTC) <= datetime.now(UTC) + timedelta(seconds=1)
    stopped = client.post(f"{API}/tasks/{tid}/stop", headers=h).json()
    assert stopped["status"] == "done" and stopped["result"] == {"fermata": True}  # in coda: non parte più
    assert tasks.run_pending() == 0
    assert client.post(f"{API}/tasks/{tid}/stop", headers=h).status_code == 409  # già finita
    assert client.post(f"{API}/tasks/{tid}/run-now", headers=h).status_code == 409


def test_stop_and_postpone_of_a_running_search(client: TestClient, superuser_token_headers: dict[str, str],
                                               db: Session) -> None:
    _clean_tasks()
    p, h = _profile(db), superuser_token_headers
    running = tasks.Task(kind="search.run", payload={"profile_id": str(p.id)}, status="running")
    db.add(running)
    db.commit()
    client.post(f"{API}/tasks/{running.id}/stop", headers=h)
    assert p.id in search._stops
    search._stops.discard(p.id)
    later = client.post(f"{API}/tasks/{running.id}/postpone", headers=h).json()
    assert p.id in search._stops and later["status"] == "queued" and later["id"] != str(running.id)
    search._stops.discard(p.id)
    other = tasks.Task(kind="documents.read", payload={"profile_id": str(p.id)}, status="queued")
    db.add(other)
    db.commit()
    assert client.post(f"{API}/tasks/{other.id}/stop", headers=h).status_code == 409  # solo la ricerca degli annunci


def test_events_stream_in_order_resume_and_stay_private(client: TestClient, superuser_token_headers: dict[str, str],
                                                        normal_user_token_headers: dict[str, str], db: Session,
                                                        monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(search_estimate, "STREAM_SECONDS", 0.3)
    monkeypatch.setattr(search_estimate, "POLL_SECONDS", 0.05)
    p, h = _profile(db), superuser_token_headers
    url = f"{API}/profiles/{p.id}/search/events"
    assert client.get(url, headers=h).text == ""  # nessuna ricerca: niente da dire, il flusso si chiude da solo
    events = [{"seq": i, "source": f"Fonte {i}", "state": "risposta", "count": i * 10, "message": None,
               "at": datetime.now(UTC).isoformat()} for i in (1, 2, 3)]
    run = SearchRun(profile_id=p.id, status="in_corso", events=events)
    db.add(run)
    db.commit()
    text = client.get(url, headers=h).text
    ids = [line.removeprefix("id: ") for line in text.splitlines() if line.startswith("id: ")]
    assert ids == [f"{run.id}:1", f"{run.id}:2", f"{run.id}:3"] and "fine" not in text  # in corso: niente «fine»
    resumed = client.get(url, headers={**h, "Last-Event-ID": f"{run.id}:2"}).text
    assert [line for line in resumed.splitlines() if line.startswith("id: ")] == [f"id: {run.id}:3"]
    run.status = "completata"
    db.add(run)
    db.commit()
    assert "event: fine" in client.get(url, headers={**h, "Last-Event-ID": f"{run.id}:3"}).text
    assert client.get(url, headers=normal_user_token_headers).status_code == 404  # mai di un altro profilo
    assert client.get(url, headers={**h, "Last-Event-ID": "spazzatura"}).status_code == 200  # id illeggibile: da capo


# ---- Difetti della revisione del diff -----------------------------------------------------------------------------


def test_a_leftover_stop_does_not_silence_the_next_search(env: dict[str, Any]) -> None:  # noqa: F811
    db, profile = env["db"], env["profile"]
    first, second = _FakeAdapter("t_prima", [JOBS[0]]), _FakeAdapter("t_seconda", [JOBS[1]])
    register_adapter(first)
    register_adapter(second)
    _source(db, profile, "t_prima")
    _source(db, profile, "t_seconda")
    search.request_stop(profile.id)  # «Ferma» arrivato dopo la fine del giro (nessun giro lo ha consumato)
    run = search.run_search(db, profile)
    assert second.calls == 1 and not any("fermata" in n for n in run.notes)


def test_repeat_of_b_does_not_return_the_queued_task_of_a(client: TestClient, superuser_token_headers: dict[str, str],
                                                           db: Session) -> None:
    _clean_tasks()
    p, h = _profile(db), superuser_token_headers
    a = client.post(f"{API}/profiles/{p.id}/saved-searches", headers=h, json={"name": "A"}).json()
    b = client.post(f"{API}/profiles/{p.id}/saved-searches", headers=h, json={"name": "B"}).json()
    ta = client.post(f"{API}/profiles/{p.id}/saved-searches/{a['id']}/run", headers=h).json()
    tb = client.post(f"{API}/profiles/{p.id}/saved-searches/{b['id']}/run", headers=h).json()
    assert tb["id"] != ta["id"] and tb["payload"]["saved_search_id"] == b["id"]
    again = client.post(f"{API}/profiles/{p.id}/saved-searches/{b['id']}/run", headers=h).json()
    assert again["id"] == tb["id"]  # la stessa ricerca resta una sola in coda


def test_estimate_ignores_wrong_types_instead_of_failing(client: TestClient,
                                                         superuser_token_headers: dict[str, str], db: Session) -> None:
    p, h = _profile(db), superuser_token_headers
    _job(db, p, "Magazziniere")
    url = f"{API}/profiles/{p.id}/search-estimate"
    bad = {"ral": "abc", "minuti": "x", "punteggio": "alto", "giorni": "tre", "remoto": "si", "q": 5, "ignota": 1}
    res = client.post(url, headers=h, json={"filters": bad})
    assert res.status_code == 200 and res.json()["count"] == 1


def test_queued_run_of_a_deleted_saved_search_is_skipped(db: Session) -> None:
    p = _profile(db)
    out = search.run_search_task({"profile_id": str(p.id), "saved_search_id": str(uuid.uuid4())})
    assert "saltata" in out and "non esiste più" in out["note"]
    assert db.exec(select(SearchRun).where(SearchRun.profile_id == p.id)).first() is None  # nessuna ricerca generica
