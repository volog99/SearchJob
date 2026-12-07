"""Contratto dei raccoglitori (spec §4.1, §12): vale per ogni voce di `COLLECTORS` e per il raccoglitore finto qui
sotto, che mostra il comportamento atteso. Niente rete vera, scadenza rispettata, estratti ≤ 400, mai eccezioni fuori
dal raccoglitore, blocco → `bloccata` senza secondo tentativo, persona solo con `search_person`."""

from typing import Any

import httpx
import pytest

from searchjob.inquiry.collectors import COLLECTORS
from searchjob.inquiry.collectors.reddit import RedditCollector
from searchjob.inquiry.policy import EXCERPT_MAX, EngineGuard, blocked, host_of
from searchjob.inquiry.types import (
    CollectContext,
    Collector,
    Evidence,
    SourceStatus,
    Subject,
)
from searchjob.jobs.websearch import WebResult
from tests.inquiry.fakes import CLOUDFLARE, FakeDdgs, make_ctx


class ExampleCollector:
    """Raccoglitore d'esempio: domande al motore giusto, poi lettura delle pagine dei risultati, nel rispetto della
    politica. È il modello minimo per N1 e N2."""

    name = "esempio"

    def collect(self, subject: Subject, ctx: CollectContext) -> tuple[list[Evidence], list[SourceStatus]]:
        engine = ctx.search_person if subject.kind == "persona" else ctx.search
        evidence: list[Evidence] = []
        statuses: list[SourceStatus] = []
        guard = EngineGuard()
        try:
            for query in (f'"{subject.name}" recensioni', f'"{subject.name}" truffa'):
                if ctx.expired() or guard.stopped:
                    break
                found = engine.search(query, max_results=5)
                guard.check(engine.last_error, len(found))
                for result in found:
                    if ctx.expired():
                        break
                    if result.url in ctx.blocked:
                        continue
                    with ctx.limiter.slot(result.url, ctx.deadline) as ok:
                        if not ok:
                            continue
                        response = ctx.client.get(result.url)
                    hit, why = blocked(response.status_code, response.text, response.headers)
                    if hit:
                        ctx.blocked.add(result.url, why)
                        statuses.append(SourceStatus(site=host_of(result.url), status="bloccata", url=result.url,
                                                     detail=why))
                        continue
                    evidence.append(Evidence(category="notizie", site=host_of(result.url), url=result.url,
                                             title=result.title[:300], excerpt=result.snippet[:EXCERPT_MAX]))
        except Exception:  # noqa: BLE001 - il contratto: mai eccezioni fuori dal raccoglitore
            statuses.append(SourceStatus(site="motore", status="errore", detail="lettura non riuscita"))
        if (status := guard.status()) is not None:
            statuses.append(status)
        return evidence, statuses


class RedditWithCreds(RedditCollector):
    """Reddit con credenziali finte: nella base dei test non ce ne sono, e senza la fonte non andrebbe in rete."""

    name = "reddit-con-credenziali"

    def __init__(self) -> None:
        super().__init__(creds=lambda: {"client_id": "id", "client_secret": "s", "username": "u", "password": "p"})


ALL: list[Collector] = [ExampleCollector(), *COLLECTORS, RedditWithCreds()]
IDS = [c.name for c in ALL]
COMPANY = Subject(kind="azienda", name="Acme Finta Srl", domain="acme-finta.it", city="Bologna")
PERSON = Subject(kind="persona", name="Mario Finto", employer="Acme Finta Srl")


def _results(n: int = 3, host: str = "news.example.it") -> list[WebResult]:
    return [WebResult(url=f"https://{host}/a{i}", title=f"Titolo {i}", snippet="x" * 900) for i in range(n)]


def _check_shape(evidence: list[Evidence], statuses: list[SourceStatus]) -> None:
    assert all(isinstance(e, Evidence) for e in evidence) and all(isinstance(s, SourceStatus) for s in statuses)
    assert all(len(e.excerpt) <= EXCERPT_MAX for e in evidence)
    assert all(e.match == "incerta" or e.category == "annuncio" for e in evidence)  # `match` lo decide relevance


@pytest.mark.parametrize("collector", ALL, ids=IDS)
def test_happy_path_stays_inside_the_fakes(collector: Collector, _no_real_network: list[str]) -> None:
    ctx, world = make_ctx()
    world.search.results["*"] = _results()
    world.web.route("*", 200, "<html><body><p>Ambiente sereno.</p></body></html>")
    evidence, statuses = collector.collect(COMPANY, ctx)
    _check_shape(evidence, statuses)
    assert _no_real_network == []


@pytest.mark.parametrize("collector", ALL, ids=IDS)
def test_empty_subject_and_no_results_never_raise(collector: Collector) -> None:
    ctx, _world = make_ctx()
    for subject in (Subject(kind="azienda", name=""), Subject(kind="agenzia", name="Agenzia Vuota")):
        _check_shape(*collector.collect(subject, ctx))


@pytest.mark.parametrize("collector", ALL, ids=IDS)
def test_errors_stay_inside_the_collector(collector: Collector) -> None:
    def broken(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("rete finta giù")

    ctx, world = make_ctx(client=httpx.Client(transport=httpx.MockTransport(broken)))
    world.search.results["*"] = _results()
    world.person.results["*"] = _results()
    for subject in (COMPANY, PERSON):
        _check_shape(*collector.collect(subject, ctx))


@pytest.mark.parametrize("collector", ALL, ids=IDS)
def test_expired_deadline_means_no_requests(collector: Collector) -> None:
    ctx, world = make_ctx(seconds=0)
    world.search.results["*"] = _results()
    collector.collect(COMPANY, ctx)
    assert world.web.requests == [] and world.search.queries == [] and world.person.queries == []


@pytest.mark.parametrize("collector", ALL, ids=IDS)
def test_deadline_is_respected_with_a_fake_clock(collector: Collector) -> None:
    ctx, world = make_ctx(seconds=7)  # 5 s tra due pagine dello stesso sito: la terza non ci sta
    world.search.results["*"] = _results(5)
    world.web.route("*", 200, "<html><body><p>Ok.</p></body></html>")
    collector.collect(COMPANY, ctx)
    assert world.clock() <= ctx.deadline


@pytest.mark.parametrize("collector", ALL, ids=IDS)
def test_a_block_is_reported_and_never_retried(collector: Collector) -> None:
    ctx, world = make_ctx()
    world.search.results["*"] = _results(3, host="it.trustpilot.com")
    world.search.error = "Ricerca web non riuscita: troppe richieste in poco tempo: riprova più tardi"
    world.web.route("*", 200, CLOUDFLARE)
    evidence, statuses = collector.collect(COMPANY, ctx)
    _check_shape(evidence, statuses)
    hosts = world.web.hosts()
    assert all(hosts.count(h) == 1 for h in hosts), "dopo un blocco nessun nuovo tentativo sullo stesso sito"
    if hosts:
        assert any(s.status == "bloccata" for s in statuses) and hosts[0] in ctx.blocked


@pytest.mark.parametrize("collector", ALL, ids=IDS)
def test_rate_limited_engine_is_blocked_not_empty(collector: Collector) -> None:
    ctx, world = make_ctx()
    world.search.error = "Ricerca web non riuscita: troppe richieste in poco tempo: riprova più tardi"
    _evidence, statuses = collector.collect(COMPANY, ctx)
    if world.search.queries:
        assert len(world.search.queries) == 1, "dopo il limite di richieste le domande a quel motore si fermano"
        assert any(s.site == "motore" and s.status == "bloccata" for s in statuses)


@pytest.mark.parametrize("collector", ALL, ids=IDS)
def test_person_uses_only_the_ddgs_backend_and_never_leaks_the_name(collector: Collector) -> None:
    ctx, world = make_ctx()
    world.search.results["*"] = _results()
    _check_shape(*collector.collect(PERSON, ctx))
    assert world.search.queries == [], "la persona non passa mai da Tavily o Brave"
    assert not any("finto" in u.lower() for u in world.web.requests), "il nome non va ad altre API"
    assert isinstance(ctx.search_person, FakeDdgs)


def test_the_list_is_typed_and_has_unique_names() -> None:
    names: list[Any] = [c.name for c in ALL]
    assert len(names) == len(set(names)) and all(isinstance(n, str) and n for n in names)
