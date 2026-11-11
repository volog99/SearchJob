"""Fonti nuove (T8, spec §5.3): Arbeitnow, Remotive, Remote OK. API pubbliche senza chiave, spente di serie,
filtro Italia/Europa e lingua lato nostro, link alla fonte. Fixture ricavate da risposte vere, nessuna rete."""

import json
import uuid
from pathlib import Path

import httpx

from searchjob.jobs.models import Source
from searchjob.jobs.sources import SearchQuery, get_adapter
from searchjob.jobs.sources.remote_common import europe_ok, mostly_german

FIX = Path(__file__).parents[1] / "fixtures" / "sources"


def _client(routes: dict[str, str]) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        for prefix, name in routes.items():
            if str(request.url).startswith(prefix):
                return httpx.Response(200, text=(FIX / name).read_text(encoding="utf-8"))
        return httpx.Response(404)
    return httpx.Client(transport=httpx.MockTransport(handler))


def _source(kind: str) -> Source:
    return Source(profile_id=uuid.uuid4(), kind=kind, config={})


def test_filters_for_italy_and_europe() -> None:
    assert europe_ok("Worldwide") and europe_ok("EMEA") and europe_ok("Europe, USA") and europe_ok("Milano")
    assert europe_ok("", remote=True) and europe_ok("Homeoffice", remote=True)
    assert not europe_ok("USA") and not europe_ok("Houston") and not europe_ok("Berlin")
    assert not europe_ok(None) and not europe_ok("")


def test_language_filter() -> None:
    assert mostly_german("Wir suchen für unser Team einen Ingenieur und die Kollegen sind mit dir")
    assert not mostly_german("We are looking for a data engineer to join the team and build pipelines")
    assert not mostly_german("") and not mostly_german(None)


def test_arbeitnow_keeps_remote_english_only() -> None:
    client = _client({"https://www.arbeitnow.com/api/job-board-api": "arbeitnow.json"})
    jobs = get_adapter("arbeitnow").fetch(_source("arbeitnow"), SearchQuery(), client=client)
    assert [j.title for j in jobs] == ["Data Engineer (m/f/d)"]
    job = jobs[0]
    assert job.external_id and job.external_id.startswith("arbeitnow:")
    assert job.url and job.url.startswith("https://www.arbeitnow.com/")  # link alla fonte
    assert job.raw["attribution"] == "via Arbeitnow" and job.posted_at


def test_remotive_drops_usa_only() -> None:
    client = _client({"https://remotive.com/api/remote-jobs": "remotive.json"})
    jobs = get_adapter("remotive").fetch(_source("remotive"), SearchQuery(), client=client)
    assert [j.title for j in jobs] == ["Inside Sales Contractor"]
    assert jobs[0].salary_text == "OTE $25k - $35k" and jobs[0].salary_min is None  # nessun dato stimato preso come vero
    assert jobs[0].raw["attribution"] == "via Remotive"


def test_remoteok_skips_legal_row_and_links_back() -> None:
    client = _client({"https://remoteok.com/api": "remoteok.json"})
    jobs = get_adapter("remoteok").fetch(_source("remoteok"), SearchQuery(), client=client)
    assert [j.title for j in jobs] == ["Senior Product Manager"]
    job = jobs[0]
    assert job.url and "remoteok.com" in job.url.lower() and job.raw["attribution"] == "via Remote OK"
    assert job.salary_min is None and job.salary_max is None  # 0 vuol dire «non indicato»


def test_roles_filter_titles() -> None:
    client = _client({"https://remoteok.com/api": "remoteok.json"})
    adapter = get_adapter("remoteok")
    assert adapter.fetch(_source("remoteok"), SearchQuery(roles=["magazziniere"]), client=client) == []
    assert len(adapter.fetch(_source("remoteok"), SearchQuery(roles=["product manager"]), client=client)) == 1


def test_off_by_default_and_errors_in_italian() -> None:
    from searchjob.jobs.sources import DEFAULT_SOURCES

    status = {kind: st for kind, _, st in DEFAULT_SOURCES}
    assert all(status[k] == "disattiva" for k in ("arbeitnow", "remotive", "remoteok"))
    broken = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(503)))
    try:
        get_adapter("remotive").fetch(_source("remotive"), SearchQuery(), client=broken)
    except RuntimeError as exc:
        assert "Remotive non risponde" in str(exc)
    else:
        raise AssertionError("errore non segnalato")


def test_fixtures_are_real_shapes() -> None:
    assert "legal" in json.loads((FIX / "remoteok.json").read_text())[0]
