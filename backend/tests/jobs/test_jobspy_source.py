"""Fonte JobSpy (Indeed): spenta finché la «Lista dei portali che vietano la lettura» è accesa (spec §5.2)."""

import json
import uuid
from typing import Any

import httpx
import pytest

from searchjob.jobs.limits import Limits
from searchjob.jobs.models import Source
from searchjob.jobs.sources import SearchQuery, fetch_source, get_adapter
from searchjob.jobs.sources.base import SourceNeedsSetup
from searchjob.jobs.sources.jobspy import indeed
from searchjob.jobs.sources.jsonld import DomainRateLimiter

JOB = {"key": "abc123", "title": "Magazziniere <b>carrellista</b>", "sourceEmployerName": "Logistica Finta Srl",
       "dateOnIndeed": 1762646400000, "description": {"html": "<p>Turni su <b>due</b> giorni.</p>"},
       "location": {"countryCode": "IT", "admin1Code": "VR", "city": "Verona"}, "employer": None}
FAKE_KEY = "chiave-indeed-finta-000"


@pytest.fixture(autouse=True)
def _key_and_pause(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Chiave finta (mai quella vera) e pausa tra le richieste registrata invece che aspettata."""
    pauses: list[float] = []
    monkeypatch.setattr(indeed, "_api_key", lambda: FAKE_KEY)
    monkeypatch.setattr(indeed, "limiter", DomainRateLimiter(interval=2.0, clock=lambda: 0.0, sleep=pauses.append))
    return pauses


def _source() -> Source:
    return Source(profile_id=uuid.uuid4(), kind="jobspy", name="JobSpy (Indeed)", config={})


def _client(sent: list[dict[str, Any]], response: httpx.Response) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        sent.append({"url": str(request.url), "headers": dict(request.headers), "body": json.loads(request.content)})
        return response
    return httpx.Client(transport=httpx.MockTransport(handler))


def _ok(*jobs: dict[str, Any]) -> httpx.Response:
    return httpx.Response(200, json={"data": {"jobSearch": {"pageInfo": {"nextCursor": None},
                                                            "results": [{"job": j} for j in jobs]}}})


def test_blocked_list_on_means_needs_setup_and_no_request(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(indeed, "current_limits", lambda _s: Limits(blocked_list=True))
    sent: list[dict[str, Any]] = []
    with _client(sent, _ok(JOB)) as client, pytest.raises(SourceNeedsSetup, match="Lista dei portali"):
        get_adapter("jobspy").fetch(_source(), SearchQuery(roles=["magazziniere"]), client=client)
    assert sent == []


def test_reads_indeed_italy_when_list_is_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(indeed, "current_limits", lambda _s: Limits(blocked_list=False))
    sent: list[dict[str, Any]] = []
    query = SearchQuery(roles=["magazziniere", "carrellista"], zone="Verona", radius_km=16)
    with _client(sent, _ok(JOB, {**JOB, "key": None})) as client:
        jobs = get_adapter("jobspy").fetch(_source(), query, client=client)
    assert [s["url"] for s in sent] == [indeed.API_URL] * 2
    assert sent[0]["headers"]["indeed-co"] == "IT" and "magazziniere" in sent[0]["body"]["query"]
    assert sent[0]["headers"]["indeed-api-key"] == FAKE_KEY and "indeed-api-key" not in indeed.HEADERS
    assert "Verona" in sent[0]["body"]["query"] and "radius: 10" in sent[0]["body"]["query"]  # 16 km ≈ 10 miglia
    job = jobs[0]
    assert len(jobs) == 1  # un annuncio senza chiave si salta, lo stesso annuncio in due ruoli una volta sola
    assert job.title == "Magazziniere carrellista" and job.company == "Logistica Finta Srl"
    assert job.location == "Verona, VR" and job.url == "https://it.indeed.com/viewjob?jk=abc123"
    assert job.description == "Turni su due giorni." and job.posted_at == "2025-11-09"
    assert job.external_id == "indeed:abc123" and job.source_kind == "jobspy"


def test_errors_and_empty_query(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(indeed, "current_limits", lambda _s: Limits(blocked_list=False))
    sent: list[dict[str, Any]] = []
    with _client(sent, httpx.Response(403)) as client, pytest.raises(RuntimeError, match="Indeed non risponde"):
        get_adapter("jobspy").fetch(_source(), SearchQuery(), client=client)
    assert "what:" not in sent[0]["body"]["query"]  # senza ruoli né parole: ricerca ampia, nessun campo vuoto
    with _client([], httpx.Response(200, json={"errors": ["x"]})) as client, \
            pytest.raises(RuntimeError, match="formato"):
        get_adapter("jobspy").fetch(_source(), SearchQuery(roles=["cuoco"]), client=client)


def test_missing_key_is_an_error_without_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(indeed, "current_limits", lambda _s: Limits(blocked_list=False))
    monkeypatch.setattr(indeed, "_api_key", lambda: None)
    sent: list[dict[str, Any]] = []
    with _client(sent, _ok(JOB)) as client, pytest.raises(RuntimeError, match="Manca la chiave per Indeed"):
        get_adapter("jobspy").fetch(_source(), SearchQuery(roles=["cuoco"]), client=client)
    assert sent == []


def test_pause_between_requests_and_seen_ids(monkeypatch: pytest.MonkeyPatch, _key_and_pause: list[float]) -> None:
    monkeypatch.setattr(indeed, "current_limits", lambda _s: Limits(blocked_list=False))
    source = _source()
    query = SearchQuery(roles=["magazziniere", "carrellista"])
    with _client([], _ok(JOB)) as client:
        first = get_adapter("jobspy").fetch(source, query, client=client)
        again = get_adapter("jobspy").fetch(source, query, client=client)
    assert _key_and_pause and all(p >= 2.0 for p in _key_and_pause)  # mai due richieste di fila a Indeed
    assert [j.external_id for j in first] == ["indeed:abc123"]  # lo stesso annuncio in due ricerche: una volta
    assert source.config["visti"] == ["abc123"] and again == []


def test_dirty_answers_do_not_break(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(indeed, "current_limits", lambda _s: Limits(blocked_list=False))
    dirty = [None, "testo", {"job": None}, {"job": {**JOB, "key": "s1", "dateOnIndeed": "1762646400000"}},
             {"job": {**JOB, "key": "s2", "dateOnIndeed": "2025-11-08T10:00:00Z", "location": "Verona",
                      "employer": "Ditta", "description": "<p>testo</p>", "title": None}},
             {"job": {**JOB, "key": "s3", "dateOnIndeed": "ieri"}}, {"job": {**JOB, "key": "s4", "dateOnIndeed": None}},
             {"job": {**JOB, "key": "s5", "dateOnIndeed": 10 ** 20}}]
    response = httpx.Response(200, json={"data": {"jobSearch": {"results": dirty}}})
    with _client([], response) as client:
        jobs = get_adapter("jobspy").fetch(_source(), SearchQuery(roles=["cuoco"]), client=client)
    assert [(j.external_id, j.posted_at) for j in jobs] == [
        ("indeed:s1", "2025-11-09"), ("indeed:s2", "2025-11-08"), ("indeed:s3", None), ("indeed:s4", None),
        ("indeed:s5", None)]
    assert jobs[1].title == "" or jobs[1].title is None
    for body in (b"<html>non json</html>", b"[1, 2]", b'{"data": "x"}'):
        with _client([], httpx.Response(200, content=body)) as client, \
                pytest.raises(RuntimeError, match="Indeed"):
            get_adapter("jobspy").fetch(_source(), SearchQuery(roles=["cuoco"]), client=client)


def test_source_in_error_with_italian_message(monkeypatch: pytest.MonkeyPatch) -> None:
    class _Session:
        def add(self, _obj: object) -> None: ...
        def commit(self) -> None: ...

    monkeypatch.setattr(indeed, "current_limits", lambda _s: Limits(blocked_list=False))
    monkeypatch.setattr(indeed, "_api_key", lambda: None)
    source = _source()
    with _client([], _ok(JOB)) as client:
        assert fetch_source(_Session(), source, SearchQuery(), client) == []  # type: ignore[arg-type]
    assert source.status == "errore" and "impostazioni del connettore JobSpy" in (source.last_error or "")


def test_list_of_portals_switched_on_wins_over_the_exception(monkeypatch: pytest.MonkeyPatch) -> None:
    source = _source()
    source.config = {"exception": {"accepted_at": "2026-12-06T10:00:00+00:00", "text_version": 1}}
    sent: list[dict[str, Any]] = []
    monkeypatch.setattr(indeed, "current_limits", lambda _s: Limits(blocked_list=True))
    with _client(sent, _ok(JOB)) as client, pytest.raises(SourceNeedsSetup):
        get_adapter("jobspy").fetch(source, SearchQuery(roles=["magazziniere"]), client=client)
    assert sent == []  # lista accesa: Indeed non si legge, eccezione o no
    monkeypatch.setattr(indeed, "current_limits", lambda _s: Limits(blocked_list=False))
    with _client(sent, _ok(JOB)) as client:
        jobs = get_adapter("jobspy").fetch(source, SearchQuery(roles=["magazziniere"]), client=client)
    assert len(jobs) == 1 and len(sent) == 1
