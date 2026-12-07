"""Passaggio al capo nel browser visibile (spec §4.3, §10 scelta 3B, §12): la pagina bloccata si apre in una finestra
visibile con un contesto nuovo e vuoto; durante l'attesa l'automazione rilegge solo l'HTML ogni 2 s (nessun clic,
tasto o script); sbloccata, la lettura continua da sola; dopo 3 minuti o con la finestra chiusa: `bloccata` con il
link e «Incolla il testo». Un sito alla volta in attesa; le altre fonti intanto finiscono."""

import threading
from typing import Any

import pytest

from searchjob.inquiry import handoff
from searchjob.inquiry.collectors.indeed import IndeedCollector
from searchjob.inquiry.collectors.trustpilot import TrustpilotCollector
from searchjob.inquiry.policy import HANDOFF_POLL_SECONDS, HANDOFF_SECONDS
from searchjob.inquiry.types import Subject
from tests.inquiry import pages
from tests.inquiry.fakes import (
    CLOUDFLARE,
    FakeBrowser,
    FakePage,
    FakeWeb,
    FakeWorld,
    make_ctx,
)

COMPANY = Subject(kind="azienda", name="Acme Finta S.r.l.", domain="acme-finta.it", city="Bologna")
NO_DOMAIN = Subject(kind="azienda", name="Acme Finta S.r.l.", city="Bologna")
TP_REVIEW = "https://it.trustpilot.com/review/acme-finta.it"
TP_SEARCH = "https://it.trustpilot.com/search?query=Acme+Finta"
ALLOWED_ACTIONS = {"route", "goto", "close"}  # tutto il resto toccherebbe la pagina


class ScriptedPage(FakePage):
    """Pagina della finestra visibile: resta bloccata per `blocked_reads` letture (il capo sta risolvendo), poi
    mostra `solved`; con `close_after` il capo chiude la finestra dopo tante letture."""

    def __init__(self, web: FakeWeb, actions: list[str], blocked_reads: int, solved: dict[str, str],
                 close_after: int | None = None) -> None:
        super().__init__(web, actions)
        self.blocked_reads, self.solved, self.close_after, self.reads = blocked_reads, solved, close_after, 0

    def content(self) -> str:
        if self.closed:
            raise RuntimeError("Target page, context or browser has been closed")
        self.reads += 1
        if self.close_after is not None and self.reads >= self.close_after:
            self.closed = True
        if self.reads <= self.blocked_reads:
            return CLOUDFLARE
        return self.solved.get(self.url, self._html)


class VisibleBrowser:
    """Chromium visibile finto: registra le opzioni di avvio e del contesto."""

    def __init__(self, page: ScriptedPage) -> None:
        self.page, self.launches, self.contexts, self.closed = page, [], [], False

    def launch(self, **options: Any) -> VisibleBrowser:
        self.launches.append(options)
        return self

    def new_context(self, **options: Any) -> VisibleBrowser:
        self.contexts.append(options)
        return self

    def new_page(self) -> ScriptedPage:
        return self.page

    def close(self) -> None:
        self.closed = True


class HeadlessWithDriver(FakeBrowser):
    """Il Chromium nascosto del lavoro; da `browser_type` si apre quello visibile (stesso Playwright)."""

    def __init__(self, web: FakeWeb, visible: VisibleBrowser) -> None:
        super().__init__(web)
        self.browser_type = visible


def _setup(blocked_reads: int, solved: dict[str, str] | None = None, close_after: int | None = None,
           ) -> tuple[Any, FakeWorld, VisibleBrowser, ScriptedPage]:
    ctx, world = make_ctx()
    page = ScriptedPage(world.web, [], blocked_reads, solved or {}, close_after)
    visible = VisibleBrowser(page)
    headless = HeadlessWithDriver(world.web, visible)
    ctx.browser = lambda: headless
    world.web.route("it.trustpilot.com", 200, CLOUDFLARE)
    return ctx, world, visible, page


def test_once_the_boss_solves_it_the_reading_goes_on_alone() -> None:
    ctx, world, visible, page = _setup(blocked_reads=3, solved={TP_SEARCH: pages.TRUSTPILOT_SEARCH})
    world.web.route(TP_REVIEW, 200, pages.TRUSTPILOT_REVIEWS)
    evidence, statuses = TrustpilotCollector().collect(NO_DOMAIN, ctx)
    assert [ev.rating for ev in evidence] == [3.4] and statuses[-1].status == "letta"
    assert [s.status for s in world.statuses] == ["attesa_capo", "letta"] and world.statuses[0].url == TP_SEARCH
    assert world.web.requests == [TP_SEARCH, TP_SEARCH, TP_REVIEW], "il capo vede la pagina, poi la lettura va avanti"
    assert visible.launches == [{"headless": False}] or all(not o.get("headless", True) for o in visible.launches)
    assert all(set(c) <= {"service_workers", "accept_downloads"} for c in visible.contexts), "contesto vuoto"
    assert set(page.actions) <= ALLOWED_ACTIONS, "durante l'attesa nessun clic, tasto o script"
    assert world.clock.slept.count(HANDOFF_POLL_SECONDS) == 3 and 5.0 in world.clock.slept
    assert visible.closed and "close" in page.actions
    assert TP_SEARCH in ctx.blocked, "la lettura automatica di quel sito resta ferma per l'indagine"


def test_after_three_minutes_the_site_is_blocked_with_the_link() -> None:
    ctx, world, visible, page = _setup(blocked_reads=10_000)
    start = world.clock()
    evidence, statuses = TrustpilotCollector().collect(COMPANY, ctx)
    assert evidence == [] and statuses[-1].status == "bloccata" and statuses[-1].url == TP_REVIEW
    assert "Incolla il testo" in statuses[-1].detail
    assert HANDOFF_SECONDS <= world.clock() - start <= HANDOFF_SECONDS + 2 * HANDOFF_POLL_SECONDS
    assert set(world.clock.slept) <= {HANDOFF_POLL_SECONDS, 5.0}, "solo le riletture e il ritmo del sito"
    assert [s.status for s in world.statuses] == ["attesa_capo", "bloccata"]
    assert set(page.actions) <= ALLOWED_ACTIONS and visible.closed


def test_closing_the_window_ends_the_wait() -> None:
    ctx, world, visible, _page = _setup(blocked_reads=10_000, close_after=2)
    evidence, statuses = TrustpilotCollector().collect(COMPANY, ctx)
    assert evidence == [] and statuses[-1].status == "bloccata" and "chius" in statuses[-1].detail
    assert world.clock.slept.count(HANDOFF_POLL_SECONDS) <= 2


def test_without_a_visible_browser_the_site_is_simply_blocked() -> None:
    ctx, world = make_ctx()
    world.web.route("it.trustpilot.com", 200, CLOUDFLARE)
    evidence, statuses = TrustpilotCollector().collect(COMPANY, ctx)
    assert evidence == [] and statuses[-1].status == "bloccata" and statuses[-1].url == TP_REVIEW
    assert world.web.requests == [TP_REVIEW] and "attesa_capo" not in [s.status for s in world.statuses]


def test_one_site_at_a_time_waits_for_the_boss(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(handoff, "QUEUE_SECONDS", 0.01)
    ctx, world, visible, _page = _setup(blocked_reads=0, solved={TP_REVIEW: pages.TRUSTPILOT_REVIEWS})
    with handoff.ONE_AT_A_TIME:
        evidence, statuses = TrustpilotCollector().collect(COMPANY, ctx)
    assert evidence == [] and statuses[-1].status == "bloccata" and "un altro sito" in statuses[-1].detail
    assert visible.launches == []


def test_the_other_sources_finish_while_the_boss_is_awaited() -> None:
    ctx, world, _visible, _page = _setup(blocked_reads=10_000)
    world.web.route("https://it.indeed.com/cmp/Acme-Finta/reviews", 200, pages.INDEED_REVIEWS)
    gate, real_sleep = threading.Event(), ctx.limiter.sleep

    def slow_sleep(seconds: float) -> None:
        gate.wait(timeout=10)
        real_sleep(seconds)

    ctx.limiter.sleep = slow_sleep
    result: list[Any] = []
    waiting = threading.Thread(target=lambda: result.append(TrustpilotCollector().collect(COMPANY, ctx)))
    waiting.start()
    try:
        for _ in range(200):
            if world.statuses:
                break
            threading.Event().wait(0.01)
        other, other_statuses = IndeedCollector().collect(COMPANY, ctx)
        assert other and other_statuses[0].status == "letta" and waiting.is_alive()
        assert world.statuses[0].status == "attesa_capo"
    finally:
        gate.set()
        waiting.join(timeout=10)
    assert result and result[0][1][-1].status == "bloccata"


def test_no_evasion_tool_in_the_inquiry_code() -> None:
    """Test di architettura (§1, §4.3, §12): niente stealth, proxy, risolutori, finte identità, cookie o profili
    salvati; nessuna azione sulla pagina; LinkedIn mai aperto."""
    import re
    from pathlib import Path

    root = Path(handoff.__file__).parent
    forbidden = re.compile(r"storage_state|user_data_dir|launch_persistent_context|add_cookies|add_init_script|"
                           r"(?-i:user_agent)\s*=|proxy|stealth|captcha_solver|2captcha|anticaptcha|\.click\(|\.fill\(|"
                           r"\.press\(|\.type\(|\.evaluate\(|\.keyboard|\.mouse|linkedin\.com/(?:in|company)/\{",
                           re.I)
    hits = [f"{p.name}:{m.group(0)}" for p in root.rglob("*.py") for m in forbidden.finditer(p.read_text("utf-8"))]
    assert hits == []
