"""Passaggio al capo nel browser visibile (spec §4.3, §10 scelta 3B, §12): la pagina bloccata si apre in una finestra
visibile con un contesto nuovo e vuoto; durante l'attesa l'automazione rilegge solo l'HTML ogni 2 s (nessun clic,
tasto o script); sbloccata, la lettura continua da sola; dopo 3 minuti o con la finestra chiusa: `bloccata` con il
link e «Incolla il testo». I passaggi partono dopo la raccolta automatica, uno alla volta."""

import time
from typing import Any

import pytest

from searchjob.inquiry import handoff
from searchjob.inquiry.collectors.indeed import IndeedCollector
from searchjob.inquiry.collectors.pages import LATER
from searchjob.inquiry.collectors.trustpilot import TrustpilotCollector
from searchjob.inquiry.policy import HANDOFF_POLL_SECONDS, HANDOFF_SECONDS
from searchjob.inquiry.types import PendingHandoff, Subject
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

    def new_page(self, **options: Any) -> ScriptedPage:
        self.contexts.append(options)
        return self.page

    def close(self) -> None:
        self.closed = True


class HeadlessWithDriver(FakeBrowser):
    """Il Chromium nascosto del lavoro; da `browser_type` si apre quello visibile (stesso Playwright)."""

    def __init__(self, web: FakeWeb, visible: VisibleBrowser) -> None:
        super().__init__(web)
        self.browser_type = visible


def _setup(blocked_reads: int, solved: dict[str, str] | None = None, close_after: int | None = None,
           status: int = 200, html: str = CLOUDFLARE) -> tuple[Any, FakeWorld, VisibleBrowser, ScriptedPage]:
    ctx, world = make_ctx()
    page = ScriptedPage(world.web, [], blocked_reads, solved or {}, close_after)
    visible = VisibleBrowser(page)
    headless = HeadlessWithDriver(world.web, visible)
    ctx.browser = lambda: headless
    world.web.route("it.trustpilot.com", status, html)
    return ctx, world, visible, page


def _collect_then_boss(ctx: Any, subject: Subject) -> tuple[list[Any], Any, list[Any]]:
    """La raccolta automatica finisce senza aspettare il capo; il passaggio parte dopo, come nel servizio."""
    evidence, statuses = TrustpilotCollector().collect(subject, ctx)
    assert statuses[-1].status == "bloccata" and LATER in statuses[-1].detail and len(ctx.handoffs) == 1
    return evidence, statuses[-1], handoff.run_pending(ctx)


def test_the_automatic_collection_never_waits_for_the_boss() -> None:
    ctx, world, visible, _page = _setup(blocked_reads=10_000)
    start = world.clock()
    _evidence, statuses = TrustpilotCollector().collect(COMPANY, ctx)
    assert visible.launches == [] and world.clock() == start, "nessuna finestra né attesa durante la raccolta"
    assert statuses[-1].status == "bloccata" and len(ctx.handoffs) == 1 and world.statuses == []
    assert IndeedCollector().collect(COMPANY, ctx)[1][0].status in ("vuota", "letta"), "le altre fonti proseguono"


def test_once_the_boss_solves_it_the_reading_goes_on_alone() -> None:
    ctx, world, visible, page = _setup(blocked_reads=3, solved={TP_SEARCH: pages.TRUSTPILOT_SEARCH})
    world.web.route(TP_REVIEW, 200, pages.TRUSTPILOT_REVIEWS)
    _evidence, _status, done = _collect_then_boss(ctx, NO_DOMAIN)
    [(key, evidence, final)] = done
    assert key == NO_DOMAIN.key() and [ev.rating for ev in evidence] == [3.4] and final.status == "letta"
    assert [s.status for s in world.statuses] == ["attesa_capo", "letta"] and world.statuses[0].url == TP_SEARCH
    assert world.web.requests == [TP_SEARCH, TP_SEARCH, TP_REVIEW], "il capo vede la pagina, poi la lettura va avanti"
    assert visible.launches and all(o.get("headless") is False for o in visible.launches)
    assert all(set(c) <= {"service_workers", "accept_downloads"} for c in visible.contexts), "contesto vuoto"
    assert set(page.actions) <= ALLOWED_ACTIONS, "durante l'attesa nessun clic, tasto o script"
    assert world.clock.slept.count(HANDOFF_POLL_SECONDS) == 3 and 5.0 in world.clock.slept
    assert visible.closed and "close" in page.actions and ctx.handoffs == []
    assert TP_SEARCH in ctx.blocked, "la lettura automatica di quel sito resta ferma per l'indagine"


def test_after_three_minutes_the_site_is_blocked_with_the_link() -> None:
    ctx, world, visible, page = _setup(blocked_reads=10_000)
    _evidence, _status, done = _collect_then_boss(ctx, COMPANY)
    [(_key, evidence, final)] = done
    assert evidence == [] and final.status == "bloccata" and final.url == TP_REVIEW and "Incolla il testo" in final.detail
    assert HANDOFF_SECONDS <= sum(world.clock.slept) <= HANDOFF_SECONDS + 5 + 2 * HANDOFF_POLL_SECONDS
    assert set(world.clock.slept) <= {HANDOFF_POLL_SECONDS, 5.0}, "solo le riletture e il ritmo del sito"
    assert [s.status for s in world.statuses] == ["attesa_capo", "bloccata"]
    assert set(page.actions) <= ALLOWED_ACTIONS and visible.closed


@pytest.mark.parametrize("status", [401, 403, 429])
def test_a_plain_error_page_that_never_changes_is_never_unblocked(status: int) -> None:
    plain = "<html><body>" + "<p>Pagina del sito.</p>" * 300 + "</body></html>"
    ctx, _world, _visible, _page = _setup(blocked_reads=0, status=status, html=plain)
    _evidence, _status, done = _collect_then_boss(ctx, COMPANY)
    [(_key, evidence, final)] = done
    assert evidence == [] and final.status == "bloccata" and "3 minuti" in final.detail


PLAIN = "<html><body>" + "<p>Pagina del sito.</p>" * 300 + "</body></html>"


def _after_two_reads(page: ScriptedPage, event: Any) -> None:
    """Dalla terza rilettura la pagina mostra le recensioni; `event` dice che cosa è successo nel browser."""
    original, reads = page.content, {"n": 0}

    def content() -> str:
        reads["n"] += 1
        if reads["n"] <= 2:
            return original()
        if reads["n"] == 3:
            event()
        return pages.TRUSTPILOT_REVIEWS

    page.content = content  # type: ignore[method-assign]


@pytest.mark.parametrize("event", ["new_document", "new_address"])
def test_an_error_page_is_read_after_a_navigation(event: str) -> None:
    ctx, world, _visible, page = _setup(blocked_reads=0, status=403, html=PLAIN)

    def navigate() -> None:
        if event == "new_document":
            page.load(TP_REVIEW, 200)
        else:
            page.url = TP_REVIEW + "/ok"  # cambio di indirizzo senza un nuovo documento

    _after_two_reads(page, navigate)
    _evidence, _status, done = _collect_then_boss(ctx, COMPANY)
    [(_key, evidence, final)] = done
    assert [ev.rating for ev in evidence] == [3.4] and final.status == "letta"
    assert world.clock.slept.count(HANDOFF_POLL_SECONDS) == 2


@pytest.mark.parametrize("event", ["countdown", "reload_still_403", "resource", "frame"])
def test_an_error_page_that_only_changes_its_text_stays_blocked(event: str) -> None:
    ctx, _world, _visible, page = _setup(blocked_reads=0, status=403, html=PLAIN)
    events = {"countdown": lambda: None, "reload_still_403": lambda: page.load(TP_REVIEW, 403),
              "resource": lambda: page.load(TP_REVIEW + "/a.js", 200, document=False),
              "frame": lambda: page.load(TP_REVIEW + "/box", 200, frame=object())}
    _after_two_reads(page, events[event])
    _evidence, _status, done = _collect_then_boss(ctx, COMPANY)
    [(_key, evidence, final)] = done
    assert evidence == [] and final.status == "bloccata" and "3 minuti" in final.detail


def test_closing_the_window_ends_the_wait() -> None:
    ctx, world, _visible, _page = _setup(blocked_reads=10_000, close_after=2)
    _evidence, _status, done = _collect_then_boss(ctx, COMPANY)
    [(_key, evidence, final)] = done
    assert evidence == [] and final.status == "bloccata" and "chius" in final.detail
    assert world.clock.slept.count(HANDOFF_POLL_SECONDS) <= 2


def test_without_a_visible_browser_the_site_is_simply_blocked() -> None:
    ctx, world = make_ctx()
    world.web.route("it.trustpilot.com", 200, CLOUDFLARE)
    _evidence, _status, done = _collect_then_boss(ctx, COMPANY)
    [(_key, evidence, final)] = done
    assert evidence == [] and final.status == "bloccata" and final.url == TP_REVIEW
    assert world.web.requests == [TP_REVIEW] and "attesa_capo" not in [s.status for s in world.statuses]


def test_another_open_window_means_busy_at_once() -> None:
    ctx, world, visible, _page = _setup(blocked_reads=0, solved={TP_REVIEW: pages.TRUSTPILOT_REVIEWS})
    began = time.monotonic()
    with handoff.ONE_AT_A_TIME:
        _evidence, _status, done = _collect_then_boss(ctx, COMPANY)
    [(_key, evidence, final)] = done
    assert evidence == [] and final.status == "bloccata" and "un altro sito" in final.detail
    assert visible.launches == [] and world.clock.slept == []
    assert time.monotonic() - began < 1, "il turno non si aspetta: nessun lavoro resta fermo"


def test_one_handoff_per_site_even_if_two_subjects_were_blocked() -> None:
    ctx, _world, _visible, _page = _setup(blocked_reads=10_000)
    TrustpilotCollector().collect(COMPANY, ctx)
    TrustpilotCollector().collect(Subject(kind="agenzia", name="Agenzia Finta"), ctx)
    calls: list[str] = []
    assert len(ctx.handoffs) == 1, "il secondo soggetto trova il sito già bloccato: nessun nuovo tentativo"
    ctx.handoffs.append(PendingHandoff("altra", "it.trustpilot.com", lambda: (calls.append("x"), ([], None))[1]))
    done = handoff.run_pending(ctx)
    assert len(done) == 1 and calls == []


WAIT_PHRASE, GO_PHRASE = "Aspetto il tuo controllo su it.trustpilot.com", "Continuo la lettura di it.trustpilot.com"


def test_the_running_job_says_when_it_waits_for_the_boss_and_when_it_goes_on() -> None:
    """La frase è un contratto con l'avviso in tutta l'app (`useHandoffWarning.ts`)."""
    ctx, world, _visible, _page = _setup(blocked_reads=3, solved={TP_SEARCH: pages.TRUSTPILOT_SEARCH})
    world.web.route(TP_REVIEW, 200, pages.TRUSTPILOT_REVIEWS)
    _collect_then_boss(ctx, NO_DOMAIN)
    assert [r for r in world.reports if r in (WAIT_PHRASE, GO_PHRASE)] == [WAIT_PHRASE, GO_PHRASE]


def test_a_block_that_comes_back_is_announced_again() -> None:
    ctx, world, _visible, page = _setup(blocked_reads=0, solved={TP_SEARCH: pages.TRUSTPILOT_SEARCH,
                                                                TP_REVIEW: pages.TRUSTPILOT_REVIEWS})
    boss = handoff.Handoff(ctx, site="it.trustpilot.com", link=TP_SEARCH, reason="")
    boss.read(TP_SEARCH)
    world.reports.clear()
    page.blocked_reads = page.reads + 2  # il controllo ricompare sulla pagina dopo
    assert boss.read(TP_REVIEW).kind == "page"
    boss.close()
    assert world.reports == [WAIT_PHRASE, GO_PHRASE]


def test_a_wait_that_breaks_still_turns_the_warning_off(monkeypatch: pytest.MonkeyPatch) -> None:
    ctx, world, _visible, _page = _setup(blocked_reads=0)
    boss = handoff.Handoff(ctx, site="it.trustpilot.com", link=TP_SEARCH, reason="")

    def broken(url: str) -> Any:
        raise RuntimeError("finto")

    monkeypatch.setattr(boss, "_wait", broken)
    with pytest.raises(RuntimeError):
        boss.read(TP_SEARCH)
    boss.close()
    assert world.reports[-1] == "Controllo non risolto su it.trustpilot.com: continuo l'indagine"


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


