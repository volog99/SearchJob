"""Politica di rete dell'indagine (spec §4.3, §7 «Ritmo», §12 «Blocchi» e «Motore»)."""

import httpx
import pytest
from ddgs.exceptions import DDGSException, RatelimitException

from searchjob.inquiry import policy
from searchjob.inquiry.policy import BlockedSites, EngineGuard, InquiryLimiter, blocked
from searchjob.jobs import websearch
from tests.inquiry.fakes import CAPTCHA_PAGE, CLOUDFLARE, LOGIN_WALL, FakeClock

REVIEWS = "<html><body>" + "".join(
    f"<article><h2>Recensione {i}</h2><p>Ambiente sereno, turni regolari e stipendio puntuale ogni mese. "
    f"Il responsabile ascolta le proposte del gruppo e i colloqui sono chiari fin dall'inizio.</p></article>"
    for i in range(40)) + "</body></html>"


def test_review_sites_cover_the_three_protected_sites_and_linkedin_only_by_engine() -> None:
    sites = policy.review_sites()
    assert {sites[s].mode for s in ("glassdoor", "indeed", "trustpilot")} == {"pagina"}
    assert sites["linkedin"].mode == "motore"
    assert all(r.max_pages == 3 and r.interval == 5.0 for r in sites.values())
    assert policy.site_key("https://www.glassdoor.it/Recensioni/x") == policy.site_key("glassdoor.com") == "glassdoor"
    assert policy.site_key("https://news.example.it/a") == "news.example.it"
    assert not policy.direct_read_allowed("https://it.linkedin.com/company/acme")
    assert policy.direct_read_allowed("https://it.trustpilot.com/review/acme.it")
    assert policy.direct_read_allowed("https://news.example.it/a")


@pytest.mark.parametrize(("status", "html", "headers"), [
    (200, CLOUDFLARE, {}),
    (200, "<html><body>x</body></html>", {"cf-mitigated": "challenge"}),
    (200, CAPTCHA_PAGE, {}),
    (200, LOGIN_WALL, {}),
    (403, "", {}),
    (429, "<html><body>Riprova</body></html>", {}),
    (401, "", {}),
])
def test_block_pages_are_recognised(status: int, html: str, headers: dict[str, str]) -> None:
    hit, why = blocked(status, html, headers)
    assert hit and why
    assert "Exception" not in why and "Error" not in why


def test_real_review_page_with_hidden_login_and_captcha_word_is_not_a_block() -> None:
    """Falso positivo: pagina lunga di recensioni con un modulo d'accesso nascosto e «captcha» in un commento."""
    html = REVIEWS.replace("</body>", "<div hidden><input type='password'></div><p>Il captcha del portale "
                                      "interno era lento.</p><iframe src='https://www.google.com/recaptcha/api2/"
                                      "anchor'></iframe></body>")
    assert blocked(200, html) == (False, "")
    assert blocked(200, REVIEWS) == (False, "")


def test_json_answer_mentioning_captcha_or_password_is_not_a_block() -> None:
    body = '{"hits": [{"title": "Show HN: a captcha solver", "story_text": "<input type=password>"}]}'
    assert blocked(200, body, {"content-type": "application/json; charset=utf-8"}) == (False, "")
    assert blocked(200, body, {"content-type": "text/html"})[0] is True  # come pagina corta resta un muro
    assert blocked(403, body, {"content-type": "application/json"})[0] is True


def test_block_reads_only_the_html_of_a_live_page() -> None:
    class Page:
        actions: list[str] = []

        def content(self) -> str:
            return CAPTCHA_PAGE

        def click(self, *_: object) -> None:
            self.actions.append("click")

    page = Page()
    assert blocked(None, "", None, page)[0]
    assert page.actions == []

    class Closed:
        def content(self) -> str:
            raise RuntimeError("pagina chiusa")

    assert blocked(None, "", None, Closed()) == (False, "")


def test_blocked_sites_group_hosts_of_the_same_site() -> None:
    sites = BlockedSites()
    assert "https://it.trustpilot.com/review/a" not in sites
    sites.add("https://it.trustpilot.com/review/a", "CAPTCHA")
    sites.add("https://www.trustpilot.com/review/b", "altro motivo")
    assert "https://www.trustpilot.com/x" in sites and "trustpilot.com" in sites
    assert sites.reason("trustpilot.com") == "CAPTCHA"
    assert "https://glassdoor.it" not in sites
    assert sites.sites() == {"trustpilot": "CAPTCHA"}


def test_limiter_waits_five_seconds_per_site_and_stops_at_three_pages() -> None:
    clock = FakeClock()
    limiter = InquiryLimiter(clock=clock, sleep=clock.sleep)
    grants = []
    for path in ("a", "b", "c", "d"):
        with limiter.slot(f"https://it.trustpilot.com/review/{path}") as ok:
            grants.append(ok)
    assert grants == [True, True, True, False]
    assert clock.slept == [5.0, 5.0]
    with limiter.slot("https://news.example.it/a") as ok:  # un altro sito non aspetta
        assert ok
    assert clock.slept == [5.0, 5.0]


def test_limiter_pace_is_per_site_not_per_host() -> None:
    """www.glassdoor.it, glassdoor.it e glassdoor.com sono lo stesso sito: 5 s anche cambiando host."""
    clock = FakeClock()
    limiter = InquiryLimiter(clock=clock, sleep=clock.sleep)
    for url in ("https://www.glassdoor.it/a", "https://glassdoor.com/b", "https://glassdoor.it/c"):
        with limiter.slot(url) as ok:
            assert ok
    assert clock.slept == [5.0, 5.0]
    assert limiter.pending("https://www.glassdoor.com/d") == 5.0
    limiter.slow_down("https://glassdoor.it/robots.txt", 30.0)
    assert limiter.pending("https://www.glassdoor.com/d") == 30.0


def test_limiter_refuses_a_page_past_the_deadline() -> None:
    clock = FakeClock()
    limiter = InquiryLimiter(clock=clock, sleep=clock.sleep)
    with limiter.slot("https://glassdoor.it/a", deadline=clock() + 60) as ok:
        assert ok
    with limiter.slot("https://glassdoor.it/b", deadline=clock() + 2) as ok:  # servirebbero 5 s
        assert not ok
    assert clock.slept == [] and limiter.pages_left("glassdoor.com") == 2


def test_estimate_uses_fixed_caps() -> None:
    assert policy.SYNTHESIS_TOKENS == 8000
    assert policy.estimate(["azienda"]).model_dump() == {"searches": 14, "pages": 9, "tokens": 8000}
    assert policy.estimate(["azienda", "agenzia", "persona"]).model_dump() == {
        "searches": 28, "pages": 15, "tokens": 8000}
    assert policy.estimate(["persona"]).pages == 0
    assert policy.estimate([]).searches == 0


class _RaisingDDGS:
    def __init__(self, exc: Exception) -> None:
        self.exc = exc

    def __call__(self) -> _RaisingDDGS:
        return self

    def text(self, *_: object, **__: object) -> list[dict[str, str]]:
        raise self.exc


def _ddgs_error(monkeypatch: pytest.MonkeyPatch, exc: Exception) -> str | None:
    """`last_error` vero di `DdgsBackend` per l'eccezione della libreria."""
    monkeypatch.setattr(websearch, "DDGS", _RaisingDDGS(exc))
    backend = websearch.DdgsBackend()
    assert backend.search("acme recensioni") == []
    return backend.last_error


def test_engine_without_results_is_empty_not_blocked(monkeypatch: pytest.MonkeyPatch) -> None:
    error = _ddgs_error(monkeypatch, DDGSException("No results found."))
    guard = EngineGuard()
    assert [guard.check(error, 0) for _ in range(4)] == ["vuota"] * 4
    assert not guard.stopped and guard.status() is None
    assert guard.check(None, 0) == "vuota"


def test_engine_rate_limit_blocks_at_once(monkeypatch: pytest.MonkeyPatch) -> None:
    error = _ddgs_error(monkeypatch, RatelimitException("202 Ratelimit"))
    guard = EngineGuard()
    assert guard.check(error, 0) == "bloccata"
    assert guard.stopped and guard.check(None, 5) == "bloccata"
    status = guard.status()
    assert status is not None and status.site == "motore" and status.status == "bloccata" and status.detail


def test_engine_blocks_after_two_errors_in_a_row(monkeypatch: pytest.MonkeyPatch) -> None:
    error = _ddgs_error(monkeypatch, httpx.ConnectError("rete giù"))
    guard = EngineGuard()
    assert guard.check(error, 0) == "errore"
    assert guard.check(None, 3) == "letta"  # un risultato azzera il conto
    assert guard.check(error, 0) == "errore"
    assert guard.check(error, 0) == "bloccata"
