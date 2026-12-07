"""Pagine dirette col browser: Trustpilot, Glassdoor, Indeed (spec §4.3, §5, §10 scelta 2B, §12). Browser finto,
nessuna rete vera; contesto nuovo e vuoto; blocco → `bloccata` senza secondo tentativo; robots.txt solo con
l'interruttore acceso; mai la persona, mai LinkedIn."""

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest

from searchjob.inquiry.collectors import COLLECTORS
from searchjob.inquiry.collectors.glassdoor import GlassdoorCollector
from searchjob.inquiry.collectors.indeed import IndeedCollector
from searchjob.inquiry.collectors.pages import BrowserReader, SiteCollector, reviews_in
from searchjob.inquiry.collectors.trustpilot import TrustpilotCollector
from searchjob.inquiry.types import Subject
from tests.inquiry import pages
from tests.inquiry.fakes import CAPTCHA_PAGE, CLOUDFLARE, LOGIN_WALL, make_ctx

COMPANY = Subject(kind="azienda", name="Acme Finta S.r.l.", domain="acme-finta.it", city="Bologna")
NO_DOMAIN = Subject(kind="azienda", name="Acme Finta S.r.l.", city="Bologna")
PERSON = Subject(kind="persona", name="Mario Finto", employer="Acme Finta Srl")
TP_REVIEW = "https://it.trustpilot.com/review/acme-finta.it"
TOUCHING = {"click", "evaluate", "fill", "type", "press", "keyboard", "mouse"}


def test_trustpilot_with_the_domain_reads_the_review_page() -> None:
    ctx, world = make_ctx()
    world.web.route(TP_REVIEW, 200, pages.TRUSTPILOT_REVIEWS)
    evidence, statuses = TrustpilotCollector().collect(COMPANY, ctx)
    assert world.web.requests == [TP_REVIEW]
    [ev] = evidence
    assert ev.category == "clienti" and ev.rating == 3.4 and ev.url == TP_REVIEW and ev.match == "incerta"
    assert "3,4 su 5" in ev.excerpt and "120 recensioni" in ev.excerpt and "Consegna in ritardo" in ev.excerpt
    assert "Cliente Inventato" not in ev.excerpt + ev.title, "mai il nome di chi scrive la recensione"
    assert str(ev.published_at) == "2026-11-20" and "acme-finta.it" in ev.title
    assert [s.status for s in statuses] == ["letta"]
    assert world.browser.contexts and all("storage_state" not in c and "user_agent" not in c and "proxy" not in c
                                          for c in world.browser.contexts)
    assert not TOUCHING & set(world.browser.actions) and "close" in world.browser.actions


def test_trustpilot_without_domain_follows_only_the_matching_business() -> None:
    ctx, world = make_ctx()
    world.web.route("https://it.trustpilot.com/search?query=Acme+Finta", 200, pages.TRUSTPILOT_SEARCH)
    world.web.route(TP_REVIEW, 200, pages.TRUSTPILOT_REVIEWS)
    evidence, statuses = TrustpilotCollector().collect(NO_DOMAIN, ctx)
    assert world.web.requests[-1] == TP_REVIEW and len(evidence) == 1 and statuses[0].status == "letta"
    assert world.clock.slept == [5.0], "5 s tra due pagine dello stesso sito"

    ctx, world = make_ctx()
    world.web.route("*", 200, pages.TRUSTPILOT_SEARCH_OTHER)
    evidence, statuses = TrustpilotCollector().collect(NO_DOMAIN, ctx)
    assert evidence == [] and len(world.web.requests) == 1, "un'altra azienda con un nome diverso non si apre"
    assert statuses[0].status == "vuota" and statuses[0].url


def test_glassdoor_goes_from_search_to_the_reviews() -> None:
    ctx, world = make_ctx()
    world.web.route("https://www.glassdoor.it/Search/results.htm?keyword=Acme+Finta", 200, pages.GLASSDOOR_SEARCH)
    reviews = "https://www.glassdoor.it/Recensioni/Acme-Finta-Recensioni-E123456.htm"
    world.web.route(reviews, 200, pages.GLASSDOOR_REVIEWS)
    evidence, statuses = GlassdoorCollector().collect(COMPANY, ctx)
    assert world.web.requests[-1] == reviews
    [ev] = evidence
    assert ev.category == "dipendenti" and ev.rating == 2.9 and "48 recensioni" in ev.excerpt
    assert "Stipendi pagati con un mese di ritardo" in ev.excerpt and str(ev.published_at) == "2026-11-03"
    assert statuses[0].status == "letta"


def test_indeed_falls_back_to_the_company_search_when_the_guess_is_wrong() -> None:
    ctx, world = make_ctx()
    world.web.route("https://it.indeed.com/companies/search?q=Acme+Finta", 200, pages.INDEED_COMPANIES)
    world.web.route("https://it.indeed.com/cmp/Acme-Finta-Srl/reviews", 200, pages.INDEED_REVIEWS)
    evidence, statuses = IndeedCollector().collect(COMPANY, ctx)
    assert world.web.requests == ["https://it.indeed.com/cmp/Acme-Finta/reviews",
                                  "https://it.indeed.com/companies/search?q=Acme+Finta",
                                  "https://it.indeed.com/cmp/Acme-Finta-Srl/reviews"]
    [ev] = evidence
    assert ev.rating == 3.8 and "Turni lunghi" in ev.excerpt and statuses[0].status == "letta"


def test_a_page_without_reviews_is_empty_not_an_error() -> None:
    ctx, world = make_ctx()
    world.web.route("*", 200, pages.NOTHING)
    evidence, statuses = TrustpilotCollector().collect(COMPANY, ctx)
    assert evidence == [] and statuses[0].status == "vuota" and statuses[0].url == TP_REVIEW


@pytest.mark.parametrize(("status", "html"), [(200, CLOUDFLARE), (200, CAPTCHA_PAGE), (200, LOGIN_WALL),
                                              (403, "<html>no</html>"), (429, "<html>piano</html>")],
                         ids=["cloudflare", "captcha", "accesso", "403", "429"])
def test_a_block_stops_the_site_and_the_other_sites_go_on(status: int, html: str) -> None:
    ctx, world = make_ctx()
    world.web.route("it.trustpilot.com", status, html)
    world.web.route("glassdoor.it", 200, pages.GLASSDOOR_SEARCH)
    world.web.route("https://www.glassdoor.it/Recensioni/Acme-Finta-Recensioni-E123456.htm", 200,
                    pages.GLASSDOOR_REVIEWS)
    evidence, statuses = TrustpilotCollector().collect(COMPANY, ctx)
    assert evidence == [] and statuses[0].status == "bloccata" and statuses[0].url == TP_REVIEW
    assert TP_REVIEW in ctx.blocked and statuses[0].detail and len(ctx.handoffs) == 1
    again, _ = TrustpilotCollector().collect(Subject(kind="agenzia", name="Agenzia Finta"), ctx)
    assert again == [] and world.web.hosts().count("it.trustpilot.com") == 1, "nessun secondo tentativo"
    other, other_statuses = GlassdoorCollector().collect(COMPANY, ctx)
    assert other and other_statuses[0].status == "letta"


def test_robots_switch_on_skips_a_forbidding_site(robots_on: None) -> None:
    ctx, world = make_ctx()
    world.web.route("https://it.trustpilot.com/robots.txt", 200, "User-agent: *\nDisallow: /\n")
    evidence, statuses = TrustpilotCollector().collect(COMPANY, ctx)
    assert evidence == [] and statuses[0].status == "saltata" and "robots.txt" in statuses[0].detail
    assert world.web.requests == ["https://it.trustpilot.com/robots.txt"] and world.browser.contexts == []


def test_robots_counts_for_every_page_not_only_the_first(robots_on: None) -> None:
    ctx, world = make_ctx()
    world.web.route("https://it.trustpilot.com/robots.txt", 200, "User-agent: *\nDisallow: /review/\n")
    world.web.route("https://it.trustpilot.com/search?query=Acme+Finta", 200, pages.TRUSTPILOT_SEARCH)
    world.web.route(TP_REVIEW, 200, pages.TRUSTPILOT_REVIEWS)
    evidence, statuses = TrustpilotCollector().collect(NO_DOMAIN, ctx)
    assert evidence == [] and statuses[0].status == "saltata" and "robots.txt" in statuses[0].detail
    assert TP_REVIEW not in world.web.requests
    assert world.web.requests.count("https://it.trustpilot.com/robots.txt") == 1, "un robots.txt per sito"
    TrustpilotCollector().collect(Subject(kind="agenzia", name="Agenzia Finta"), ctx)
    assert world.web.requests.count("https://it.trustpilot.com/robots.txt") == 1, "letto una volta per indagine"


def test_two_subjects_in_parallel_never_retry_a_site_just_blocked() -> None:
    ctx, world = make_ctx()
    world.web.route("it.trustpilot.com", 200, CLOUDFLARE)
    subjects = [NO_DOMAIN, Subject(kind="agenzia", name="Agenzia Finta")]
    threads = [threading.Thread(target=TrustpilotCollector().collect, args=(s, ctx)) for s in subjects]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)
    assert world.web.hosts().count("it.trustpilot.com") == 1 and len(ctx.handoffs) == 1


def test_the_reader_checks_the_blocked_sites_inside_the_slot() -> None:
    ctx, world = make_ctx()
    ctx.blocked.add(TP_REVIEW, "CAPTCHA")
    outcome = BrowserReader(ctx).read(TP_REVIEW)
    assert outcome.kind == "blocked" and not outcome.fresh and world.web.requests == []

    ctx, world = make_ctx()
    real_slot = ctx.limiter.slot

    @contextmanager
    def slot_after_a_block(url: str, deadline: float | None = None) -> Iterator[bool]:
        ctx.blocked.add(url, "CAPTCHA")  # un altro soggetto ha trovato il blocco mentre questo aspettava il turno
        with real_slot(url, deadline) as ok:
            yield ok

    ctx.limiter.slot = slot_after_a_block  # type: ignore[method-assign]
    outcome = BrowserReader(ctx).read(TP_REVIEW)
    assert outcome.kind == "blocked" and not outcome.fresh and world.web.requests == []


def test_robots_switch_off_reads_even_if_robots_forbids() -> None:
    ctx, world = make_ctx()
    world.web.route("https://it.trustpilot.com/robots.txt", 200, "User-agent: *\nDisallow: /\n")
    world.web.route(TP_REVIEW, 200, pages.TRUSTPILOT_REVIEWS)
    evidence, _statuses = TrustpilotCollector().collect(COMPANY, ctx)
    assert evidence and "https://it.trustpilot.com/robots.txt" not in world.web.requests


@pytest.mark.parametrize("collector", [TrustpilotCollector(), GlassdoorCollector(), IndeedCollector()],
                         ids=["trustpilot", "glassdoor", "indeed"])
def test_never_the_person_and_never_an_empty_name(collector: SiteCollector) -> None:
    ctx, world = make_ctx()
    world.web.route("*", 200, pages.NOTHING)
    for subject in (PERSON, Subject(kind="azienda", name=" ")):
        assert collector.collect(subject, ctx) == ([], [])
    assert world.web.requests == [] and world.browser.contexts == []


class _LinkedIn(SiteCollector):
    name, site, label = "prova-linkedin", "linkedin.com", "LinkedIn"

    def start(self, subject: Subject) -> str:
        return "https://www.linkedin.com/company/acme-finta"


def test_linkedin_is_never_read_in_page() -> None:
    ctx, world = make_ctx()
    world.web.route("*", 200, pages.NOTHING)
    evidence, statuses = _LinkedIn().collect(COMPANY, ctx)
    assert evidence == [] and world.web.requests == [] and statuses[0].status == "saltata"


def test_three_pages_per_site_for_the_whole_inquiry() -> None:
    ctx, world = make_ctx(seconds=3600)
    world.web.route("*", 404, "")
    for name in ("Uno Finto", "Due Finto", "Tre Finto"):
        IndeedCollector().collect(Subject(kind="azienda", name=name), ctx)
    assert len(world.web.requests) == 3


def test_a_browser_that_does_not_start_is_an_error_on_that_site_only() -> None:
    def broken() -> Any:
        raise RuntimeError("Chromium mancante")

    ctx, world = make_ctx(browser=broken)
    evidence, statuses = TrustpilotCollector().collect(COMPANY, ctx)
    assert evidence == [] and statuses[0].status == "errore" and statuses[0].url == TP_REVIEW
    assert "Chromium" not in statuses[0].detail and "Error" not in statuses[0].detail


def test_the_new_collectors_are_registered() -> None:
    names = {c.name for c in COLLECTORS}
    assert {"trustpilot", "glassdoor", "indeed", "google-places", "ufficiali"} <= names


def test_reviews_in_reads_json_ld_and_microdata_and_ignores_broken_blocks() -> None:
    page = reviews_in("<script type='application/ld+json'>{rotto</script>" + pages.INDEED_REVIEWS)
    assert page.rating == 3.8 and page.count == 31 and [r.text for r in page.reviews] == [
        "Turni lunghi ma colleghi disponibili."]
    assert reviews_in(pages.NOTHING).empty
