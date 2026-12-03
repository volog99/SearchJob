"""Contratto delle fonti (stabilizzazione S4): ogni adattatore registrato passa gli stessi controlli.

Una fonte nuova si registra in `_register_builtin` e aggiunge qui il suo caso (fixture in `tests/fixtures/`, rete
finta con `httpx.MockTransport`). Senza caso il test fallisce. Un'esenzione si scrive in `EXEMPT` con il motivo.
Controlli: `kind` unico e presente in `SourceKind`; `fetch` con le fixture → `RawJob` validi e normalizzabili;
rete giù → `fetch_source` non lancia, restituisce [] e mette la fonte in «errore» con un messaggio.
"""

import json
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, get_args

import httpx
import pytest
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.core import keys
from searchjob.jobs import sources
from searchjob.jobs.limits import Limits
from searchjob.jobs.models import Source, SourceRecipe
from searchjob.jobs.sources import (
    RawJob,
    SearchQuery,
    fetch_source,
    gu_concorsi,
    jsonld,
    normalize,
)
from searchjob.jobs.sources.base import SourceKind
from searchjob.jobs.sources.jobspy import indeed
from searchjob.models import User
from searchjob.profiles.models import Profile

FIX = Path(__file__).parents[1] / "fixtures"
RECIPE_SITE = "https://dittafinta.it"
RECIPE = {"version": 1, "start_url": RECIPE_SITE + "/lavora?q={query}&loc={location}", "list_item": "div.job-card",
          "fields": {"title": {"css": "h2 a", "attr": "text"}, "url": {"css": "h2 a", "attr": "href"},
                     "location": {"css": ".place", "attr": "text"}, "date": {"css": "time", "attr": "datetime"}},
          "pagination": {"next": "a[rel=next]", "max_pages": 3}}
UMANA_JOB = "https://www.umana.it/per-le-persone/offerte-di-lavoro/operaio-di-produzione/316366/"
SYNERGIE_JOB = "https://www.synergie-italia.it/candidato/offerte-di-lavoro/saldatoretrice-tig-900001"
SYNERGIE_MAP = ('<?xml version="1.0"?><urlset xmlns="https://www.sitemaps.org/schemas/sitemap/0.9"><url>'
                f"<loc>{SYNERGIE_JOB}</loc><lastmod>2026-12-02</lastmod></url></urlset>")


def _sitemap(*urls: str) -> str:
    body = "".join(f"<url><loc>{u}</loc></url>" for u in urls)
    return f'<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>'


@dataclass(frozen=True)
class Case:
    """Una lettura di prova: `routes` va da un prefisso d'indirizzo alla fixture (percorso sotto `fixtures/`)
    o al testo da restituire; il resto della rete risponde 404 (anche robots.txt, che quindi consente)."""
    routes: dict[str, str]
    config: dict[str, Any] = field(default_factory=dict)
    query: SearchQuery = field(default_factory=SearchQuery)
    recipe: bool = False  # la fonte legge la sua ricetta dal database


def _f(name: str) -> str:
    return "file:" + name


CASES: dict[str, list[Case]] = {
    "jsonld": [Case({"https://esempio.it/lavora/magazziniere": _f("pages/annuncio_jsonld.html")},
                    {"url": "https://esempio.it/lavora/magazziniere"})],
    "adzuna": [Case({"https://api.adzuna.com/v1/api/jobs/it/search/1": _f("ats/adzuna.json")})],
    "jooble": [Case({"https://jooble.org/api/chiave-jooble": _f("ats/jooble.json")})],
    "ats": [
        Case({"https://boards-api.greenhouse.io/v1/boards/acmefinta/jobs": _f("ats/greenhouse.json")},
             {"url": "https://boards.greenhouse.io/acmefinta"}),
        Case({"https://api.lever.co/v0/postings/acmefinta": _f("ats/lever.json")},
             {"url": "https://jobs.lever.co/acmefinta"}),
        Case({"https://acme.wd3.myworkdayjobs.com/wday/cxs/acme/Careers/jobs": _f("ats/workday.json")},
             {"url": "https://acme.wd3.myworkdayjobs.com/it-IT/Careers"}),
        Case({"https://api.smartrecruiters.com/v1/companies/AcmeFinta/postings": _f("ats/smartrecruiters.json")},
             {"url": "https://careers.smartrecruiters.com/AcmeFinta"}),
        Case({"https://acmefinta.jobs.personio.de/xml": _f("ats/personio.xml")},
             {"url": "https://acmefinta.jobs.personio.de/"}),
        Case({"https://acmefinta.intervieweb.it/it/career": _f("ats/inrecruiting.html")},
             {"url": "https://acmefinta.intervieweb.it/it/career"}),
        # T11
        Case({"https://api.ashbyhq.com/posting-api/job-board/acmefinta": _f("ats/ashby.json")},
             {"url": "https://jobs.ashbyhq.com/acmefinta"}),
        Case({"https://acmefinta.recruitee.com/api/offers": _f("ats/recruitee.json")},
             {"url": "https://acmefinta.recruitee.com/"}),
        Case({"https://acmefinta.teamtailor.com/jobs.rss": _f("ats/teamtailor.rss")},
             {"url": "https://acmefinta.teamtailor.com/jobs"}),
        Case({"https://apply.workable.com/api/v1/widget/accounts/acmefinta": _f("ats/workable.json")},
             {"url": "https://apply.workable.com/acmefinta/"}),
        Case({"https://acmefinta.breezy.hr/json": _f("ats/breezy.json")}, {"url": "https://acmefinta.breezy.hr/"}),
        Case({"https://acmefinta.bamboohr.com/careers/list": _f("ats/bamboohr.json")},
             {"url": "https://acmefinta.bamboohr.com/careers"}),
        Case({"https://acmefinta.pinpointhq.com/postings.json": _f("ats/pinpoint.json")},
             {"url": "https://acmefinta.pinpointhq.com/"}),
        Case({"https://api.manatal.com/open/v3/career-page/acmefinta/jobs/": _f("ats/manatal.json")},
             {"url": "https://www.careers-page.com/acmefinta"}),
    ],
    "recipe_page": [Case({RECIPE_SITE + "/lavora?q=magazziniere&loc=Bergamo": _f("sources/recipe_p1.html"),
                          RECIPE_SITE + "/lavora?p=2": _f("sources/recipe_p2.html"),
                          RECIPE_SITE + "/j/": _f("sources/recipe_detail.html")},
                         {"url": RECIPE_SITE + "/lavora"}, SearchQuery(roles=["magazziniere"], zone="Bergamo"),
                         recipe=True)],
    "public_endpoint": [Case({"https://finto123-dsn.algolia.net/1/indexes/jobs_it": _f("sources/endpoint_algolia.json")},
                             {"url": RECIPE_SITE + "/lavora", "endpoint": {
                                 "url": "https://finto123-dsn.algolia.net/1/indexes/jobs_it", "method": "GET",
                                 "params": {"query": "", "hitsPerPage": "50"},
                                 "headers": {"x-algolia-api-key": "0123456789abcdef0123456789abcdef"}}})],
    "inpa": [Case({"https://www.inpa.gov.it/sitemap-bandi.xml": _f("concorsi/inpa_sitemap.xml"),
                   "https://inpa.gov.it/bandi-e-avvisi/dettaglio-bando-avviso/": _f("concorsi/inpa_bando.html")})],
    "gu_concorsi": [Case({"https://www.gazzettaufficiale.it/rss/S4": _f("concorsi/gu_s4.xml")})],
    "agency": [Case({"https://www.umana.it/jobs-sitemap.xml": _sitemap(UMANA_JOB), UMANA_JOB: _f("agencies/umana.html")},
                    {"agenzie": ["umana"]}),
               Case({"https://www.synergie-italia.it/sitemap-jobs.xml": SYNERGIE_MAP,
                     SYNERGIE_JOB: _f("agencies/synergie.html")},
                    {"agenzie": ["synergie"], "ultime_visite": {"synergie": {"data": "2026-12-01", "filtri": "saldatore|aprilia|30"}}},
                    SearchQuery(roles=["saldatore"], zone="Aprilia", radius_km=30))],
    "jobspy": [Case({"https://apis.indeed.com/graphql": _f("sources/indeed.json")}, query=SearchQuery(roles=["magazziniere"]))],
    "arbeitnow": [Case({"https://www.arbeitnow.com/api/job-board-api": _f("sources/arbeitnow.json")})],
    "remotive": [Case({"https://remotive.com/api/remote-jobs": _f("sources/remotive.json")})],
    "remoteok": [Case({"https://remoteok.com/api": _f("sources/remoteok.json")})],
    "eures": [Case({"https://europa.eu/eures/api/jv-searchengine/public/jv-search/search":
                    _f("sources/eures_search.json")})],
    "jobicy": [Case({"https://jobicy.com/api/jobs": _f("sources/jobicy.json")})],
    "himalayas": [Case({"https://himalayas.app/jobs/api/search": _f("sources/himalayas.json")})],
    "weworkremotely": [Case({"https://weworkremotely.com/remote-jobs.rss": _f("sources/weworkremotely.rss")})],
    "hn_hiring": [Case({"https://hn.algolia.com/api/v1/search_by_date": _f("sources/hn_search.json"),
                        "https://hn.algolia.com/api/v1/items/": _f("sources/hn_item.json")})],
}

EXEMPT = {
    "email_alert": "legge la casella con IMAP, non con httpx: un trasporto finto non la raggiunge. Il suo contratto "
                   "(nessun messaggio segnato come letto, credenziali sbagliate → fonte in errore) è in "
                   "test_email_alert.py con una casella finta.",
}


def _builtin() -> dict[str, Any]:
    """Il registro come lo crea l'app, senza gli adattatori finti che altri test aggiungono al registro globale."""
    registered: list[Any] = []
    original = sources.register_adapter
    sources.register_adapter = registered.append  # type: ignore[assignment]
    try:
        sources._register_builtin()
    finally:
        sources.register_adapter = original
    return {"list": registered, "kinds": [a.kind for a in registered]}


BUILTIN = _builtin()
ALL_CASES = [pytest.param(kind, case, id=f"{kind}-{i}") for kind, cases in CASES.items() for i, case in enumerate(cases)]


def test_every_registered_source_has_a_contract_case() -> None:
    kinds = BUILTIN["kinds"]
    assert len(kinds) == len(set(kinds)), f"kind registrato due volte: {sorted(kinds)}"
    assert set(kinds) <= set(get_args(SourceKind)), f"manca in SourceKind: {set(kinds) - set(get_args(SourceKind))}"
    missing = set(kinds) - set(CASES) - set(EXEMPT)
    assert not missing, f"Fonti senza caso nel test di contratto: {sorted(missing)} (aggiungi un Case o un'esenzione)"
    assert not (set(CASES) | set(EXEMPT)) - set(kinds), "caso per una fonte che non è più registrata"
    assert all(reason.strip() for reason in EXEMPT.values())


@pytest.fixture(autouse=True)
def _offline_helpers(monkeypatch: pytest.MonkeyPatch) -> None:
    """Chiavi finte, nessuna attesa tra le richieste, nessuna chiamata AI."""
    fake_keys = {"adzuna": {"app_id": "id-finto", "app_key": "chiave-finta", "_id": ""},
                 "jooble": {"api_key": "chiave-jooble", "_id": ""}}  # get_key dà sempre `_id`
    monkeypatch.setattr(keys, "get_key", lambda service: fake_keys.get(service))
    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(0))
    monkeypatch.setattr(gu_concorsi, "_sleep", lambda s: None)
    monkeypatch.setattr(indeed, "_api_key", lambda: "chiave-indeed-finta")
    monkeypatch.setattr(indeed, "limiter", jsonld.DomainRateLimiter(0))
    monkeypatch.setattr(indeed, "current_limits", lambda _s: Limits(blocked_list=False))
    monkeypatch.setattr(runner, "run_role", lambda *a, **k: pytest.fail("il contratto delle fonti non usa l'AI"))


def _body(value: str) -> str:
    return (FIX / value.removeprefix("file:")).read_text(encoding="utf-8") if value.startswith("file:") else value


def _client(case: Case) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        match = max((p for p in case.routes if url.startswith(p)), key=len, default=None)
        return httpx.Response(200, text=_body(case.routes[match])) if match else httpx.Response(404)
    return httpx.Client(transport=httpx.MockTransport(handler))


def _down() -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("rete finta giù", request=request)
    return httpx.Client(transport=httpx.MockTransport(handler))


@pytest.fixture
def make_source(db: Session) -> Iterator[Callable[[str, Case], Source]]:
    owner = db.exec(select(User)).first()
    assert owner is not None
    profile = Profile(owner_id=owner.id, name=f"Contratto {uuid.uuid4().hex}")
    db.add(profile)
    db.commit()

    def make(kind: str, case: Case) -> Source:
        source = Source(profile_id=profile.id, kind=kind, name="Fonte di prova", config=json.loads(json.dumps(case.config)))
        db.add(source)
        db.commit()
        if case.recipe:
            db.add(SourceRecipe(source_id=source.id, recipe=RECIPE))
            db.commit()
        return source

    yield make


@pytest.mark.parametrize(("kind", "case"), ALL_CASES)
def test_fetch_returns_valid_raw_jobs(kind: str, case: Case, make_source: Callable[[str, Case], Source]) -> None:
    source = make_source(kind, case)
    with _client(case) as client:
        jobs = sources.get_adapter(kind).fetch(source, case.query, client=client)
    assert jobs, "la fixture contiene annunci: l'adattatore deve leggerne almeno uno"
    for job in jobs:
        assert isinstance(job, RawJob) and job.source_kind == kind
        assert (job.title or "").strip(), "ogni annuncio ha un titolo"
        assert job.url is None or job.url.startswith(("http://", "https://"))
        assert job.fetched_at.tzinfo is not None
        RawJob.model_validate(job.model_dump())
        normalize(job)


@pytest.mark.parametrize(("kind", "case"), ALL_CASES)
def test_network_down_marks_the_source_in_error(kind: str, case: Case, db: Session,
                                                make_source: Callable[[str, Case], Source]) -> None:
    source = make_source(kind, case)
    with _down() as client:
        assert fetch_source(db, source, case.query, client) == []
    assert source.status == "errore" and source.last_error and source.last_run_at is None
