"""Fonte EURES (T10, spec connettori §2.2): ricerca per parole chiave, paesi e URI ESCO della mansione, una richiesta
ogni 10 s entro un tetto di tempo, solo novità dall'ultima visita, «fonte cambiata» invece di rompersi.
Fixture con la forma delle risposte vere e contenuti finti; nessuna rete."""

import json
import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest

from searchjob.jobs import esco
from searchjob.jobs.models import Source
from searchjob.jobs.sources import (
    DEFAULT_SOURCES,
    SearchQuery,
    eures,
    get_adapter,
    jsonld,
    normalize,
)
from searchjob.jobs.sources.base import SourcePaused

FIX = Path(__file__).parents[1] / "fixtures"
BODY = (FIX / "sources" / "eures_search.json").read_text(encoding="utf-8")
URI_MAGAZZINIERE = "http://data.europa.eu/esco/occupation/finto-1"

Reply = Callable[[dict[str, Any]], httpx.Response]


@pytest.fixture
def waits(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Limitatore senza attese vere: ogni attesa finisce nell'elenco e fa avanzare un orologio finto."""
    recorded: list[float] = []
    now = [0.0]

    def sleep(seconds: float) -> None:
        recorded.append(seconds)
        now[0] += seconds

    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(0, clock=lambda: now[0], sleep=sleep))
    return recorded


@pytest.fixture
def esco_index(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(esco, "ESCO_DIR", FIX / "esco")
    esco.load_index.cache_clear()
    yield
    esco.load_index.cache_clear()


@pytest.fixture(autouse=True)
def _no_esco_files(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Di serie i test girano come chi non ha scaricato ESCO (la cartella vera non c'entra)."""
    monkeypatch.setattr(esco, "ESCO_DIR", FIX / "non-esiste")
    esco.load_index.cache_clear()
    yield
    esco.load_index.cache_clear()


def _run(source: Source, query: SearchQuery, reply: Reply | None = None) -> tuple[list[Any], list[dict[str, Any]]]:
    asked: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == eures.API and request.method == "POST"
        body = json.loads(request.content)
        asked.append(body)
        return reply(body) if reply else httpx.Response(200, text=BODY)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        jobs = get_adapter("eures").fetch(source, query, client=client)
    return jobs, asked


def _source(config: dict[str, Any] | None = None) -> Source:
    return Source(profile_id=uuid.uuid4(), kind="eures", config=config or {})


@pytest.mark.usefixtures("waits")
def test_reads_vacancies_with_link_place_and_utc_date() -> None:
    jobs, asked = _run(_source(), SearchQuery(roles=["magazziniere"]))
    assert len(asked) == 1 and [j.external_id for j in jobs] == [
        "eures:RklOVE8tMDAx", "eures:RklOVE8tMDAy", "eures:RklOVE8tMDAz", "eures:RklOVE8tMDA0"]
    first, second = jobs[0], jobs[1]
    assert first.title == "operatore di magazzino/operatrice di magazzino"
    assert first.company == "LOGISTICA FINTA S.P.A." and first.location == "Novara (NO)"
    assert first.url == "https://europa.eu/eures/portal/jv-se/jv-details/RklOVE8tMDAx?lang=it"
    assert first.description and "<" not in first.description and "magazziniere" in first.description
    assert first.schedule == "Tempo pieno" and first.contract == "Tempo determinato"
    assert first.raw["attribution"] == "via EURES" and first.raw["esco"] == [URI_MAGAZZINIERE]
    assert first.posted_at == "2026-12-01" and first.fetched_at.tzinfo is not None
    assert second.posted_at == "2026-11-30"  # 23:30 UTC: in Italia sarebbe già il 1° dicembre
    assert second.location == "Macerata (MC)" and second.schedule == "Part-time"
    assert normalize(first).comune == "Novara"


@pytest.mark.usefixtures("waits")
def test_missing_fields_never_break_the_vacancy() -> None:
    jobs, _ = _run(_source(), SearchQuery())
    third, fourth = jobs[2], jobs[3]
    assert third.company is None and third.location == "Italia" and third.contract is None
    assert fourth.title == "magazziniere notturno" and fourth.company is None and fourth.location is None
    assert fourth.description is None and fourth.posted_at is None and fourth.raw["esco"] == []
    for job in jobs:
        normalize(job)


@pytest.mark.usefixtures("waits")
def test_strange_values_never_drop_the_source() -> None:
    odd = [{"id": f"U1RSQU5P{i}", "title": "magazziniere", "creationDate": date} for i, date in
           enumerate((10**30, -5, 1796122837847000, 1e300, "ieri"))]
    odd.append({"id": "U1RSQU5PX", "title": "magazziniere", "positionScheduleCodes": [["fulltime"], 3, None],
                "employer": {"name": 42}, "positionOfferingCode": ["temporary"]})
    odd.append({"id": "U1RSQU5PY", "title": "magazziniere", "employer": {"name": "  <b>Ditta</b> &amp; Figli  "}})
    jobs, _ = _run(_source(), SearchQuery(), lambda _b: httpx.Response(200, json={"numberRecords": 7, "jvs": odd}))
    assert len(jobs) == 7 and all(j.posted_at is None for j in jobs[:5])
    assert jobs[5].schedule is None and jobs[5].company is None and jobs[5].contract is None
    assert jobs[6].company == "Ditta & Figli"


@pytest.mark.usefixtures("waits")
def test_vacancy_without_id_or_title_is_skipped() -> None:
    broken = [{"title": "senza id"}, {"id": "QUJD"}, {"id": "a/../b", "title": "x"}, "non un oggetto"]
    good = {"id": "QUJDRA", "title": "magazziniere"}
    mixed = {"numberRecords": 5, "jvs": [*broken, good], "facets": {}}
    jobs, _ = _run(_source(), SearchQuery(), lambda _b: httpx.Response(200, json=mixed))
    assert [j.external_id for j in jobs] == ["eures:QUJDRA"]
    only_broken = {"numberRecords": 4, "jvs": broken, "facets": {}}  # nessun annuncio leggibile: formato cambiato
    with pytest.raises(SourcePaused):
        _run(_source(), SearchQuery(), lambda _b: httpx.Response(200, json=only_broken))


@pytest.mark.usefixtures("waits", "esco_index")
def test_esco_uri_of_the_role_and_keywords_for_the_others() -> None:
    _, asked = _run(_source(), SearchQuery(roles=["Magazziniere", "mulettista", "astronauta"]))
    assert asked[0]["occupationUris"] == [URI_MAGAZZINIERE, "http://data.europa.eu/esco/occupation/finto-2"]
    assert asked[0]["keywords"] == []
    assert asked[1]["occupationUris"] == [] and asked[1]["keywords"] == [
        {"keyword": "astronauta", "specificSearchCode": "EVERYWHERE"}]
    assert len(asked) == 2


@pytest.mark.usefixtures("waits")
def test_without_esco_files_every_role_is_a_keyword_search() -> None:
    _, asked = _run(_source(), SearchQuery(roles=["magazziniere", "carrellista"]))
    assert [a["keywords"][0]["keyword"] for a in asked] == ["magazziniere", "carrellista"]
    assert all(a["occupationUris"] == [] for a in asked)


@pytest.mark.usefixtures("waits")
def test_empty_query_is_one_broad_search_in_italy() -> None:
    _, asked = _run(_source(), SearchQuery())
    assert len(asked) == 1 and asked[0]["keywords"] == [] and asked[0]["locationCodes"] == ["it"]
    assert asked[0]["publicationPeriod"] is None and asked[0]["sortSearch"] == "MOST_RECENT"


@pytest.mark.usefixtures("waits")
def test_only_keywords_and_codes_leave_the_pc() -> None:
    query = SearchQuery(roles=["magazziniere"], zone="Novara", radius_km=20, keywords=["muletto"])
    _, asked = _run(_source({"paesi": ["it", "AT", "xx-1", 7]}), query)
    body = asked[0]
    assert set(body) == set(eures.request_body([], [], [], None))
    assert body["sessionId"] == "searchjob" and body["requestLanguage"] == "it"
    assert "Novara" not in json.dumps(body)  # la zona diventa un codice di regione, mai il nome del comune
    assert body["locationCodes"] == ["itc1", "itc4", "it-NS", "at"]  # paesi non validi ignorati


@pytest.mark.usefixtures("waits")
def test_zone_and_radius_keep_nearby_provinces_and_unknown_places() -> None:
    jobs, asked = _run(_source(), SearchQuery(roles=["magazziniere"], zone="Novara", radius_km=20))
    assert asked[0]["locationCodes"] == ["itc1", "itc4", "it-NS"]  # EURES filtra fino alle regioni (NUTS-2)
    kept = [j.external_id for j in jobs]
    assert "eures:RklOVE8tMDAy" not in kept  # Macerata è lontana: scartato da noi sulla provincia
    assert {"eures:RklOVE8tMDAx", "eures:RklOVE8tMDAz", "eures:RklOVE8tMDA0"} == set(kept)


@pytest.mark.usefixtures("waits")
def test_zone_without_radius_or_unknown_searches_all_italy() -> None:
    for query in (SearchQuery(zone="Novara"), SearchQuery(zone="Atlantide", radius_km=10)):
        jobs, asked = _run(_source(), query)
        assert asked[0]["locationCodes"] == ["it"] and len(jobs) == 4


@pytest.mark.usefixtures("waits")
def test_only_news_since_the_last_visit_with_the_same_filters() -> None:
    query = SearchQuery(roles=["magazziniere"])
    source = _source()
    _run(source, query)
    visit = source.config["ultima_visita"]
    assert visit["filtri"] == eures.filters_key(query, ["it"])
    assert datetime.fromisoformat(visit["data"]).tzinfo is not None
    _, asked = _run(source, query)
    assert asked[0]["publicationPeriod"] == "LAST_DAY"
    for days, period in ((2, "LAST_THREE_DAYS"), (6, "LAST_WEEK"), (20, "LAST_MONTH"), (45, None)):
        when = (datetime.now(UTC) - timedelta(days=days)).isoformat()
        source.config = {**source.config, "ultima_visita": {"data": when, "filtri": visit["filtri"]}}
        _, asked = _run(source, query)
        assert asked[0]["publicationPeriod"] == period
    source.config = {**source.config, "ultima_visita": {"data": "non è una data", "filtri": visit["filtri"]}}
    assert _run(source, query)[1][0]["publicationPeriod"] is None
    _, asked = _run(source, SearchQuery(roles=["cuoco"]))  # filtri nuovi: si rilegge tutto
    assert asked[0]["publicationPeriod"] is None


def _many(body: dict[str, Any]) -> httpx.Response:
    """Ogni ricerca ha 1000 risultati: pagine piene finché le si chiede."""
    tag = f"{body['keywords'][0]['keyword'] if body['keywords'] else 'tutti'}-{body['page']}"
    items = [{"id": f"UEFH-{tag}-{i}", "title": f"annuncio {tag}-{i}"} for i in range(eures.PER_PAGE)]
    return httpx.Response(200, json={"numberRecords": 1000, "jvs": items, "facets": {}})


@pytest.mark.usefixtures("waits")
def test_more_pages_are_read_and_the_visit_waits_if_some_are_left() -> None:
    source = _source()
    jobs, asked = _run(source, SearchQuery(roles=["magazziniere"]), _many)
    assert [a["page"] for a in asked] == list(range(1, eures.MAX_PAGES + 1))
    assert len(jobs) == eures.MAX_PAGES * eures.PER_PAGE and asked[0]["resultsPerPage"] == eures.PER_PAGE
    assert "ultima_visita" not in source.config  # restano annunci da leggere: la data non avanza


def test_one_request_every_ten_seconds_within_the_time_budget(waits: list[float]) -> None:
    source = _source()
    _, asked = _run(source, SearchQuery(roles=["uno", "due", "tre", "quattro", "cinque"]), _many)
    assert waits == [eures.PACE_S] * (len(asked) - 1) and sum(waits) <= eures.BUDGET_S
    assert len(asked) == eures.BUDGET_S // eures.PACE_S + 1 < 5 * eures.MAX_PAGES  # il tetto ferma le pagine
    assert "ultima_visita" not in source.config
    waits.clear()
    _run(source, SearchQuery(roles=["uno"]))  # subito dopo: la prima richiesta aspetta l'ultima del giro prima
    assert waits == [eures.PACE_S]


@pytest.mark.usefixtures("waits")
def test_changed_answers_pause_the_source_instead_of_breaking() -> None:
    for reply in (lambda _b: httpx.Response(200, text="<html>manutenzione</html>"),
                  lambda _b: httpx.Response(200, json={"risultati": []}),
                  lambda _b: httpx.Response(200, json={"numberRecords": 1, "jvs": "no", "facets": {}}),
                  lambda _b: httpx.Response(400, json={"error": "bad request"})):
        with pytest.raises(SourcePaused, match="EURES"):
            _run(_source(), SearchQuery(), reply)


@pytest.mark.usefixtures("waits")
def test_server_errors_are_errors_and_partial_results_are_kept() -> None:
    with pytest.raises(RuntimeError, match="EURES"):
        _run(_source(), SearchQuery(), lambda _b: httpx.Response(503))
    calls = []

    def second_fails(_body: dict[str, Any]) -> httpx.Response:
        calls.append(1)
        return httpx.Response(200, text=BODY) if len(calls) == 1 else httpx.Response(429)

    source = _source()
    jobs, asked = _run(source, SearchQuery(roles=["magazziniere", "carrellista"]), second_fails)
    assert len(asked) == 2 and len(jobs) == 4 and "ultima_visita" not in source.config


def test_nuts_table_covers_every_province() -> None:
    from searchjob.jobs import geo

    table = eures.provinces()
    assert len(table) == 107 and table["ITC15"] == ("Novara", "NO") and table["ITH59"] == ("Rimini", "RN")
    assert {sigla for _, sigla in table.values()} == {c["p"] for c in geo.comuni()}


def test_on_by_default_and_registered() -> None:
    status = {kind: st for kind, _, st in DEFAULT_SOURCES}  # accesa su richiesta dell'utente (03/12/2026)
    assert status["eures"] == "attiva" and get_adapter("eures").kind == "eures"
