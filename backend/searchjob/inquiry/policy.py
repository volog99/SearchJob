"""Politica di rete dell'indagine online (spec `2026-12-07-indagine-online.md` §4.3, §7 «Ritmo», §9).

- `review_sites.yaml`: per sito il modo di lettura (`motore` = solo estratti dei motori, `pagina` = lettura diretta),
  il tetto di pagine e l'attesa minima. Vale **solo** per l'indagine: le regole delle fonti di annunci non cambiano.
- `InquiryLimiter`: ritmo proprio (non il singleton delle fonti di annunci): seriale sullo stesso sito, ≥ 5 s tra due
  pagine, max 3 pagine per sito, fino a 4 siti diversi in parallelo.
- `BlockedSites`: i siti bloccati **in questa indagine** (vive nel lavoro, non nel database): niente nuovi tentativi.
- `blocked(...)`: pagina di blocco anti-bot, CAPTCHA, muro di accesso, 401/403/429.
- `EngineGuard`: quando un motore di ricerca è davvero bloccato (limite di richieste o 2 errori di fila).
Nessuno strumento di evasione: un blocco si rileva e passa al capo (`handoff.py`, tappa N2)."""

import re
import threading
import time
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal
from urllib.parse import urlsplit

import yaml  # type: ignore[import-untyped]

from searchjob.jobs import DomainRateLimiter, is_blocked, without_scripts

if TYPE_CHECKING:
    from searchjob.inquiry.types import Estimate, SourceStatus

REVIEW_SITES = Path(__file__).parent / "data" / "review_sites.yaml"

EXCERPT_MAX = 400  # caratteri di un estratto
MAX_EVIDENCE = 60  # prove che arrivano alla sintesi
SYNTHESIS_TOKENS = MAX_EVIDENCE * EXCERPT_MAX // 4 + 2000  # tetto fisso della stima (8 000), caso peggiore
SEARCH_CAPS = {"azienda": 14, "agenzia": 8, "persona": 6}  # domande ai motori per soggetto (§5)
MAX_PAGES_TOTAL = 15  # pagine lette per indagine (§9)
COLLECT_SECONDS = 180.0  # raccolta automatica; l'attesa del capo non conta
HANDOFF_SECONDS = 180.0  # attesa del capo su un sito bloccato, poi `bloccata` con link e «Incolla il testo»
HANDOFF_POLL_SECONDS = 2.0  # durante l'attesa si rilegge solo l'HTML
WALL_TEXT_MAX = 3000  # sotto questi caratteri visibili CAPTCHA e password indicano un muro, non un modulo a margine


@dataclass(frozen=True)
class SiteRule:
    name: str
    hosts: tuple[str, ...]
    mode: Literal["motore", "pagina"]
    category: str
    max_pages: int
    interval: float


@cache
def review_sites() -> dict[str, SiteRule]:
    data = yaml.safe_load(REVIEW_SITES.read_text(encoding="utf-8")) or {}
    pages, interval = int(data.get("max_pages", 3)), float(data.get("interval", 5.0))
    return {name: SiteRule(name=name, hosts=tuple(item["hosts"]), mode=item["mode"], category=item["category"],
                           max_pages=int(item.get("max_pages", pages)), interval=float(item.get("interval", interval)))
            for name, item in (data.get("sites") or {}).items()}


def host_of(url: str) -> str:
    """Host senza `www.`; accetta anche un host nudo."""
    raw = url if "://" in url else f"//{url}"
    return (urlsplit(raw).hostname or "").lower().removeprefix("www.")


def site_rule(url: str) -> SiteRule | None:
    name = host_of(url)
    for rule in review_sites().values():
        if any(name == h or name.endswith("." + h) for h in rule.hosts):
            return rule
    return None


def site_key(url: str) -> str:
    """Nome del sito per ritmo, tetti e blocchi: «glassdoor» per glassdoor.it e glassdoor.com, altrimenti l'host."""
    rule = site_rule(url)
    return rule.name if rule else host_of(url)


def direct_read_allowed(url: str) -> bool:
    """Un sito `motore` (LinkedIn, scelta 1A) non si legge mai in pagina: solo estratti dei motori e link."""
    rule = site_rule(url)
    return rule is None or rule.mode == "pagina"


def estimate(kinds: Iterable[str]) -> Estimate:
    """Stima **prima della raccolta**, al tetto fisso (§4.5), per i tipi di soggetto da raccogliere."""
    from searchjob.inquiry.types import Estimate

    kinds = list(kinds)
    per_subject = sum(r.max_pages for r in review_sites().values() if r.mode == "pagina")
    pages = min(MAX_PAGES_TOTAL, per_subject * sum(1 for k in kinds if k != "persona"))
    return Estimate(searches=sum(SEARCH_CAPS.get(k, 0) for k in kinds), pages=pages, tokens=SYNTHESIS_TOKENS)


class InquiryLimiter(DomainRateLimiter):
    """Ritmo dell'indagine. Si legge una pagina solo dentro `slot(url, deadline)`: un sito alla volta per sito
    (lucchetto), al massimo `max_parallel` siti insieme, l'attesa minima e il tetto di pagine del sito."""

    def __init__(self, interval: float = 5.0, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep, max_parallel: int = 4) -> None:
        super().__init__(interval=interval, clock=clock, sleep=sleep)
        self.set_pace(interval, {h: r.interval for r in review_sites().values() for h in r.hosts})
        self._guard = threading.Lock()
        self._locks: dict[str, threading.Lock] = {}
        self._used: dict[str, int] = {}
        self._parallel = threading.BoundedSemaphore(max_parallel)

    # Ritmo per **sito** (`site_key`), non per host: www.glassdoor.it, glassdoor.it e glassdoor.com sono uno solo
    def slow_down(self, url: str, seconds: float) -> None:
        key = site_key(url)
        self._slow[key] = max(seconds, self._slow.get(key, 0.0))

    def pending(self, url: str) -> float:
        key = site_key(url)
        if (last := self._last.get(key)) is None:
            return 0.0
        return max(0.0, last + max(self._interval(host_of(url)), self._slow.get(key, 0.0)) - self.clock())

    def wait(self, url: str) -> None:
        if (delay := self.pending(url)) > 0:
            self.sleep(delay)
        self._last[site_key(url)] = self.clock()

    def pages_left(self, url: str) -> int:
        rule = site_rule(url)
        return (rule.max_pages if rule else 3) - self._used.get(site_key(url), 0)

    def _lock(self, key: str) -> threading.Lock:
        with self._guard:
            return self._locks.setdefault(key, threading.Lock())

    @contextmanager
    def slot(self, url: str, deadline: float | None = None) -> Iterator[bool]:
        """`True`: si può leggere `url` adesso (attesa già fatta, pagina contata). `False`: tetto di pagine o
        scadenza raggiunti, la pagina non si legge."""
        key = site_key(url)
        with self._parallel, self._lock(key):
            if self.pages_left(url) <= 0 or not self.fits(url, deadline):
                yield False
                return
            self.wait(url)
            self._used[key] = self._used.get(key, 0) + 1
            yield True


class BlockedSites:
    """Siti bloccati in questa indagine, con il motivo: dopo un blocco nessuna richiesta automatica a quel sito."""

    def __init__(self) -> None:
        self._why: dict[str, str] = {}
        self._lock = threading.Lock()

    def add(self, url: str, reason: str) -> None:
        with self._lock:
            self._why.setdefault(site_key(url), reason)

    def __contains__(self, url: object) -> bool:
        return isinstance(url, str) and site_key(url) in self._why

    def reason(self, url: str) -> str:
        return self._why.get(site_key(url), "")

    def sites(self) -> dict[str, str]:
        return dict(self._why)


# Segnali di `applications/forms/agent.py::_blocker`, letti sull'HTML invece che sulla pagina viva
_CAPTCHA_TEXT = re.compile(r"non sono un robot|i.?m not a robot|captcha", re.I)
_CAPTCHA_FRAME = re.compile(r"<iframe\b[^>]*\b(?:src=[\"'][^\"']*(?:recaptcha|hcaptcha)|title=[\"'][^\"']*captcha)",
                            re.I)
_PASSWORD = re.compile(r"<input\b[^>]*\btype=[\"']?password", re.I)
_TAGS = re.compile(r"<[^>]+>")
_STATUS = {401: "accesso richiesto (HTTP 401)", 403: "il sito rifiuta la lettura (HTTP 403)",
           407: "accesso richiesto (HTTP 407)", 429: "troppe richieste (HTTP 429)"}


def blocked(status: int | None, html: str, headers: Mapping[str, str] | None = None,
            page: Any = None) -> tuple[bool, str]:
    """(bloccato, motivo in italiano). Con `page` (Playwright) e senza `html` legge solo l'HTML della pagina:
    nessun clic, tasto o script. CAPTCHA e campo password contano solo su una pagina corta (un muro): una pagina di
    recensioni con un modulo di accesso nascosto o la parola «captcha» in un commento resta leggibile."""
    if page is not None and not html:
        try:
            html = page.content() or ""
        except Exception:  # noqa: BLE001 - pagina chiusa o in navigazione: si riprova al giro dopo
            return False, ""
    html = html or ""
    if status in _STATUS:
        return True, _STATUS[status]
    hit, why = is_blocked(status, html, headers)
    if hit:
        return True, why
    content_type = next((v for k, v in (headers or {}).items() if k.lower() == "content-type"), "")
    if "json" in content_type.lower():  # risposta di un'API: un testo che cita «captcha» o un campo password è un dato
        return False, ""
    if len(" ".join(_TAGS.sub(" ", without_scripts(html)).split())) < WALL_TEXT_MAX:
        if _CAPTCHA_FRAME.search(html) or _CAPTCHA_TEXT.search(_TAGS.sub(" ", without_scripts(html))):
            return True, "CAPTCHA"
        if _PASSWORD.search(html):
            return True, "accesso richiesto"
    return False, ""


_RATE_LIMIT = re.compile(r"rate\s*limit|troppe richieste|\b(?:429|202)\b", re.I)
# ddgs mette `last_error` anche per «nessun risultato» (DDGSException → «il motore di ricerca non ha risposto»)
_NO_RESULTS = re.compile(r"no results|nessun risultato|motore di ricerca non ha risposto", re.I)


class EngineGuard:
    """Esito di ogni domanda a un backend di ricerca (§4.3). Domanda senza risultati = `vuota`, non un blocco.
    Il motore è `bloccata` solo se l'errore cita un limite di richieste o dopo `errors_in_row` errori di fila;
    da lì `stopped` resta vero e le domande a quel backend si fermano."""

    errors_in_row = 2

    def __init__(self) -> None:
        self.stopped, self.detail, self._errors = False, "", 0

    def check(self, last_error: str | None, results: int) -> Literal["letta", "vuota", "errore", "bloccata"]:
        if self.stopped:
            return "bloccata"
        if results:
            self._errors = 0
            return "letta"
        if not last_error or (_NO_RESULTS.search(last_error) and not _RATE_LIMIT.search(last_error)):
            self._errors = 0
            return "vuota"
        if _RATE_LIMIT.search(last_error):
            self.stopped, self.detail = True, "il motore limita le richieste"
            return "bloccata"
        self._errors += 1
        if self._errors >= self.errors_in_row:
            self.stopped, self.detail = True, "il motore non risponde"
            return "bloccata"
        return "errore"

    def status(self) -> SourceStatus | None:
        """Stato da riportare per il motore (`site="motore"`) se è bloccato."""
        from searchjob.inquiry.types import SourceStatus

        return SourceStatus(site="motore", status="bloccata", detail=self.detail) if self.stopped else None
