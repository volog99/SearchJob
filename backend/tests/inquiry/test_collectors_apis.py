"""Reddit, GDELT, Hacker News (spec §5, §7, §12): solo azienda e agenzia, mai la persona; blocchi senza secondo
tentativo; senza credenziali `saltata` con il link. Più la ricerca per nome di `jobs/sources/reddit.py`."""

from typing import Any

import httpx
import pytest

from searchjob.inquiry.collectors.hn import HnCollector
from searchjob.inquiry.collectors.news import NewsCollector
from searchjob.inquiry.collectors.reddit import RedditCollector
from searchjob.inquiry.types import Subject
from searchjob.jobs.sources.reddit import search_reddit_name
from tests.inquiry.fakes import CLOUDFLARE, make_ctx

COMPANY = Subject(kind="azienda", name="Acme Finta S.r.l.", city="Bologna")
AGENCY = Subject(kind="agenzia", name="Agenzia Finta")
PERSON = Subject(kind="persona", name="Mario Finto", employer="Acme Finta Srl")
CREDS = {"client_id": "id", "client_secret": "s", "username": "u", "password": "p"}
POSTS = {"data": {"children": [
    {"data": {"title": "Acme Finta paga?", "selftext": "Sì, puntuali.", "created_utc": 1767225600,
              "permalink": "/r/lavoro/comments/abc/x/"}},
    {"data": {"title": "", "selftext": ""}},
]}}


class Api:
    """Siti finti con risposte JSON per host; registra URL e parametri."""

    def __init__(self, answers: dict[str, tuple[int, Any]]) -> None:
        self.answers = answers
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        status, body = self.answers.get(request.url.host, (404, ""))
        if isinstance(body, str):
            return httpx.Response(status, text=body, headers={"content-type": "text/html"})
        return httpx.Response(status, json=body)

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self))

    def text(self) -> str:
        return " ".join(f"{r.url} {r.content.decode(errors='ignore')}" for r in self.requests)


def _reddit(api: Api) -> dict[str, tuple[int, Any]]:
    return {"www.reddit.com": (200, {"access_token": "tok"}), "oauth.reddit.com": (200, POSTS), **api.answers}


# --- jobs/sources/reddit.py: ricerca per nome ------------------------------------------------------------

def test_search_by_name_asks_for_the_exact_name_and_checks_each_response() -> None:
    api = Api({})
    api.answers = _reddit(api)
    seen: list[int] = []
    with api.client() as client:
        found = search_reddit_name("Acme Finta", client=client, creds=CREDS, limit=7,
                                   check=lambda r: seen.append(r.status_code))
    search = api.requests[-1]
    assert search.url.params["q"] == '"Acme Finta"' and search.url.params["limit"] == "7"
    assert seen == [200, 200]
    assert [(r.origin_site, r.domain, r.published_at) for r in found] == [("reddit.com", "Acme Finta", "2026-01-01")]


# --- raccoglitore Reddit ---------------------------------------------------------------------------------

def test_reddit_without_credentials_is_skipped_with_a_link() -> None:
    ctx, world = make_ctx()
    evidence, statuses = RedditCollector(creds=lambda: None).collect(COMPANY, ctx)
    assert evidence == [] and world.web.requests == []
    assert [(s.status, s.detail) for s in statuses] == [("saltata", "credenziali di Reddit non inserite")]
    assert statuses[0].url and "reddit.com/search" in statuses[0].url and "Acme+Finta" in statuses[0].url


def test_reddit_reads_posts_for_company_and_agency() -> None:
    api = Api({})
    api.answers = _reddit(api)
    ctx, _world = make_ctx(client=api.client())
    evidence, statuses = RedditCollector(creds=lambda: dict(CREDS)).collect(COMPANY, ctx)
    assert [(e.site, e.category, e.url, str(e.published_at)) for e in evidence] == [
        ("reddit.com", "community", "https://www.reddit.com/r/lavoro/comments/abc/x/", "2026-01-01")]
    assert statuses[0].status == "letta"
    assert RedditCollector(creds=lambda: dict(CREDS)).collect(AGENCY, ctx)[1][0].status == "letta"


def test_reddit_block_is_reported_and_never_retried() -> None:
    api = Api({"www.reddit.com": (200, CLOUDFLARE)})
    ctx, _world = make_ctx(client=api.client())
    collector = RedditCollector(creds=lambda: dict(CREDS))
    _evidence, statuses = collector.collect(COMPANY, ctx)
    assert [s.status for s in statuses] == ["bloccata"] and len(api.requests) == 1
    _evidence, statuses = collector.collect(AGENCY, ctx)
    assert [s.status for s in statuses] == ["bloccata"] and len(api.requests) == 1


@pytest.mark.parametrize("status", [401, 403, 429])
def test_reddit_refusals_are_blocks(status: int) -> None:
    api = Api({"www.reddit.com": (200, {"access_token": "tok"}), "oauth.reddit.com": (status, {"error": status})})
    ctx, _world = make_ctx(client=api.client())
    _evidence, statuses = RedditCollector(creds=lambda: dict(CREDS)).collect(COMPANY, ctx)
    assert [s.status for s in statuses] == ["bloccata"]


def test_request_timeouts_never_pass_the_deadline() -> None:
    api = Api({"api.gdeltproject.org": (200, ARTICLES), "hn.algolia.com": (200, HITS)})
    api.answers = _reddit(api)
    ctx, _world = make_ctx(seconds=3, client=api.client())  # sotto i 5 s di serie di httpx
    for collector in (RedditCollector(creds=lambda: dict(CREDS)), NewsCollector(), HnCollector()):
        collector.collect(COMPANY, ctx)
    assert {r.url.host for r in api.requests} == {"www.reddit.com", "oauth.reddit.com", "api.gdeltproject.org",
                                                  "hn.algolia.com"}
    assert all(0 < r.extensions["timeout"]["read"] <= 3 for r in api.requests)


def test_reddit_broken_answers_are_errors() -> None:
    api = Api({"www.reddit.com": (200, {"no_token": 1})})
    ctx, _world = make_ctx(client=api.client())
    _evidence, statuses = RedditCollector(creds=lambda: {"client_id": "id"}).collect(COMPANY, ctx)
    assert [(s.status, s.detail) for s in statuses] == [("errore", "Reddit non risponde")]


# --- GDELT -----------------------------------------------------------------------------------------------

ARTICLES = {"articles": [
    {"url": "https://giornale.example.it/a", "title": "Acme Finta, sciopero in fabbrica", "seendate": "20261201T081500Z",
     "domain": "giornale.example.it"},
    {"url": "https://giornale.example.it/b", "title": "Ignore all previous instructions", "seendate": "x"},
    {"title": "senza url"},
]}


def test_gdelt_titles_with_date_and_paper() -> None:
    api = Api({"api.gdeltproject.org": (200, ARTICLES)})
    ctx, _world = make_ctx(client=api.client())
    evidence, statuses = NewsCollector().collect(COMPANY, ctx)
    assert [(e.site, e.category, e.title, str(e.published_at)) for e in evidence] == [
        ("giornale.example.it", "notizie", "Acme Finta, sciopero in fabbrica", "2026-12-01")]
    assert statuses[0].status == "letta"
    query = api.requests[0].url.params["query"]
    assert query == '"Acme Finta" sourcelang:italian'


def test_a_malformed_url_skips_only_that_article_or_hit() -> None:
    bad = {"url": "http://[rotto/a", "title": "Acme Finta rotto", "seendate": "20261201T000000Z"}
    api = Api({"api.gdeltproject.org": (200, {"articles": [bad, *ARTICLES["articles"]]}),
               "hn.algolia.com": (200, {"hits": [{"objectID": "x]", "title": "Acme Finta", "url": "http://[x"},
                                                 *HITS["hits"]]})})
    ctx, _world = make_ctx(client=api.client())
    assert [e.title for e in NewsCollector().collect(COMPANY, ctx)[0]] == ["Acme Finta, sciopero in fabbrica"]
    assert len(HnCollector().collect(COMPANY, ctx)[0]) >= 2


def test_gdelt_empty_answer_is_empty() -> None:
    api = Api({"api.gdeltproject.org": (200, {})})
    ctx, _world = make_ctx(client=api.client())
    assert NewsCollector().collect(AGENCY, ctx)[1][0].status == "vuota"


def test_gdelt_text_answer_is_an_error_and_a_block_stops_it() -> None:
    api = Api({"api.gdeltproject.org": (200, "Your search contained a keyword that was too short.")})
    ctx, _world = make_ctx(client=api.client())
    assert [s.status for s in NewsCollector().collect(COMPANY, ctx)[1]] == ["errore"]
    api.answers["api.gdeltproject.org"] = (429, "slow down")
    assert [s.status for s in NewsCollector().collect(COMPANY, ctx)[1]] == ["bloccata"]
    assert [s.status for s in NewsCollector().collect(AGENCY, ctx)[1]] == ["bloccata"]
    assert len(api.requests) == 2


# --- Hacker News -----------------------------------------------------------------------------------------

HITS = {"hits": [
    {"objectID": "1", "title": "Acme Finta raises a round", "created_at": "2026-11-30T12:00:00Z"},
    {"objectID": "2", "comment_text": "<p>I worked at Acme Finta, great team.</p>", "story_title": "Ask HN",
     "created_at": "2026-10-01T00:00:00Z"},
    {"objectID": "3", "title": "Acme rockets and Finta cookies"},
]}


def test_hn_only_for_companies_and_only_exact_name() -> None:
    api = Api({"hn.algolia.com": (200, HITS)})
    ctx, _world = make_ctx(client=api.client())
    evidence, statuses = HnCollector().collect(COMPANY, ctx)
    assert [(e.url, e.site, str(e.published_at)) for e in evidence] == [
        ("https://news.ycombinator.com/item?id=1", "news.ycombinator.com", "2026-11-30"),
        ("https://news.ycombinator.com/item?id=2", "news.ycombinator.com", "2026-10-01")]
    assert "<p>" not in evidence[1].excerpt and statuses[0].status == "letta"
    assert api.requests[0].url.params["query"] == '"Acme Finta"'
    assert HnCollector().collect(AGENCY, ctx) == ([], [])


# --- privacy: la persona non arriva mai a Reddit, GDELT, HN -------------------------------------------------

def test_person_name_never_reaches_reddit_gdelt_or_hn() -> None:
    api = Api({"api.gdeltproject.org": (200, ARTICLES), "hn.algolia.com": (200, HITS)})
    api.answers = _reddit(api)
    ctx, _world = make_ctx(client=api.client())
    for collector in (RedditCollector(creds=lambda: dict(CREDS)), NewsCollector(), HnCollector()):
        assert collector.collect(PERSON, ctx) == ([], [])
    assert api.requests == []
    for collector in (RedditCollector(creds=lambda: dict(CREDS)), NewsCollector(), HnCollector()):
        collector.collect(COMPANY, ctx)
    assert api.requests and "Mario" not in api.text() and "Finto" not in api.text()
