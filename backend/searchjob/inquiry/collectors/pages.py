"""Lettura diretta delle pagine di recensioni col browser (spec §4.3, §5, §10 scelta 2B): Trustpilot, Glassdoor e
Indeed si leggono sempre in pagina, oltre agli estratti dei motori.

Regole di rete, una volta qui per i tre siti:
- un contesto del browser **nuovo e vuoto** per sito (`EMPTY_CONTEXT`): nessun cookie, profilo, account o identità
  finta; user agent normale di Chromium; `guard_requests` tiene il browser fuori dalla rete di casa;
- ritmo e tetti di `InquiryLimiter.slot` (una pagina alla volta per sito, ≥ 5 s, max 3 pagine per sito);
- LinkedIn e i siti `motore` mai in pagina (`direct_read_allowed`); robots.txt solo con l'interruttore acceso;
- un blocco (anti-bot, CAPTCHA, muro di accesso, 401/403/429) ferma la lettura automatica di quel sito
  (`ctx.blocked`) e passa al capo nel browser visibile (`inquiry/handoff.py`).
Le prove escono `incerta` (la decide `relevance.apply`); mai il nome di chi scrive una recensione."""

import json
import re
from dataclasses import dataclass, field
from datetime import date
from functools import partial
from html.parser import HTMLParser
from typing import Any, Literal

from searchjob.inquiry.collectors.common import (
    clean,
    evidence,
    query_name,
    wants_company,
)
from searchjob.inquiry.policy import blocked, direct_read_allowed
from searchjob.inquiry.relevance import fold, name_words
from searchjob.inquiry.types import (
    CollectContext,
    Evidence,
    PendingHandoff,
    SourceStatus,
    Subject,
)

EMPTY_CONTEXT: dict[str, Any] = {"service_workers": "block", "accept_downloads": False}  # nient'altro, di proposito
PAGE_TIMEOUT_MS = 30_000
QUOTES = 3  # recensioni citate nell'estratto della pagina
QUOTE_MAX = 160


@dataclass
class Outcome:
    """Esito della lettura di una pagina: `page` (letta, anche 404), `blocked`, `skipped` (tempo o tetto finiti),
    `failed` (il browser non apre la pagina)."""

    kind: Literal["page", "blocked", "skipped", "failed"]
    url: str
    html: str = ""
    status: int | None = None
    reason: str = ""
    fresh: bool = False  # blocco visto adesso da questa lettura (non un sito già bloccato da un'altra)


class BrowserReader:
    """Il Chromium nascosto del lavoro (`ctx.browser()`), con un contesto nuovo e vuoto aperto alla prima pagina e
    chiuso alla fine. La pagina si carica e se ne legge l'HTML: nessun clic, tasto o script."""

    def __init__(self, ctx: CollectContext) -> None:
        self.ctx = ctx
        self._context: Any = None
        self._page: Any = None

    def _open(self, url: str) -> Any:
        if self._page is None:
            from searchjob.jobs import guard_requests

            self._context = self.ctx.browser().new_context(**EMPTY_CONTEXT)
            self._page = self._context.new_page()
            guard_requests(self._page, url, block_media=True)
        return self._page

    def read(self, url: str) -> Outcome:
        """Il controllo di `ctx.blocked` e la registrazione del blocco stanno dentro lo `slot` (un solo lettore per
        sito alla volta): due soggetti in parallelo non riprovano mai un sito appena bloccato."""
        if url in self.ctx.blocked:
            return Outcome("blocked", url, reason=self.ctx.blocked.reason(url))
        with self.ctx.limiter.slot(url, self.ctx.deadline) as ok:
            if url in self.ctx.blocked:
                return Outcome("blocked", url, reason=self.ctx.blocked.reason(url))
            if not ok:
                return Outcome("skipped", url, reason="tempo finito")
            try:
                page = self._open(url)
                response = page.goto(url, wait_until="domcontentloaded", timeout=PAGE_TIMEOUT_MS)
                html = page.content() or ""
            except Exception:  # noqa: BLE001 - Chromium assente, rete o pagina in crash: resta su questo sito
                return Outcome("failed", url, reason="pagina non raggiungibile")
            status = getattr(response, "status", None)
            hit, why = blocked(status, html, dict(getattr(response, "headers", None) or {}))
            if hit:
                self.ctx.blocked.add(url, why)  # niente nuovi tentativi automatici su questo sito
                return Outcome("blocked", url, status=status, reason=why, fresh=True)
        return Outcome("page", url, html=html, status=status)

    def close(self) -> None:
        if self._context is not None:
            try:
                self._context.close()
            except Exception:  # noqa: BLE001 - chiusura «best effort»
                pass
        self._context = self._page = None


# --- recensioni nella pagina: JSON-LD e microdati di schema.org ------------------------------------------------

@dataclass
class Review:
    text: str
    rating: float | None = None
    published: date | None = None


@dataclass
class ReviewPage:
    rating: float | None = None  # su 5
    count: int | None = None
    reviews: list[Review] = field(default_factory=list)

    @property
    def empty(self) -> bool:
        return self.rating is None and not self.reviews


# Adattato da searchjob/jobs/sources/jsonld.py (_LdScripts, _nodes): stesso progetto, qui anche i nodi annidati
class _LdScripts(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.blocks: list[str] = []
        self._in = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._in = tag == "script" and (dict(attrs).get("type") or "").lower() == "application/ld+json"
        if self._in:
            self.blocks.append("")

    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            self._in = False

    def handle_data(self, data: str) -> None:
        if self._in:
            self.blocks[-1] += data


def _walk(data: Any) -> Any:
    if isinstance(data, list):
        for item in data:
            yield from _walk(item)
    elif isinstance(data, dict):
        yield data
        for value in data.values():
            if isinstance(value, (list, dict)):
                yield from _walk(value)


def _types(node: dict[str, Any]) -> set[str]:
    kind = node.get("@type")
    return {str(k) for k in (kind if isinstance(kind, list) else [kind]) if k}


def _number(value: Any) -> float | None:
    if isinstance(value, dict):
        value = value.get("ratingValue")
    try:
        return float(str(value).strip().replace(",", ".")) if value not in (None, "") else None
    except ValueError:
        return None


def _day(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10]) if value else None
    except ValueError:
        return None


def _out_of_five(value: float | None, best: Any) -> float | None:
    top = _number(best) or 5.0
    return round(value * 5.0 / top, 1) if value is not None and 0 < top and 0 <= value <= top else None


def _from_jsonld(html: str) -> ReviewPage:
    parser = _LdScripts()
    parser.feed(html)
    page = ReviewPage()
    for block in parser.blocks:
        try:
            data = json.loads(block)
        except ValueError:
            continue
        for node in _walk(data):
            kinds = _types(node)
            aggregate = node if kinds & {"AggregateRating", "EmployerAggregateRating"} else node.get("aggregateRating")
            if page.rating is None and isinstance(aggregate, dict):
                page.rating = _out_of_five(_number(aggregate.get("ratingValue")), aggregate.get("bestRating"))
                count = _number(aggregate.get("reviewCount") or aggregate.get("ratingCount"))
                page.count = int(count) if count is not None else None
            if kinds & {"Review", "EmployerReview"}:
                text = str(node.get("reviewBody") or node.get("description") or "").strip()
                if text:
                    page.reviews.append(Review(text, _number(node.get("reviewRating")),
                                               _day(node.get("datePublished"))))
    return page


_ITEMPROP = re.compile(r"<(\w+)\b[^>]*\bitemprop=[\"'](\w+)[\"'][^>]*>", re.I)
_CONTENT = re.compile(r"\bcontent=[\"']([^\"']*)[\"']", re.I)
_TAGS = re.compile(r"<[^>]+>")


def _from_microdata(html: str) -> ReviewPage:
    """Microdati `itemprop` (Indeed e molti siti): voto medio, numero di recensioni, testi e date in ordine."""
    page, current = ReviewPage(), None
    for match in _ITEMPROP.finditer(html):
        tag, prop = match.group(1).lower(), match.group(2)
        attr = _CONTENT.search(match.group(0))
        if attr is not None:
            value = attr.group(1)
        else:
            end = html.find(f"</{tag}", match.end())
            value = _TAGS.sub(" ", html[match.end(): end if end != -1 else match.end()])
        value = " ".join(value.split())
        if prop == "review":
            current = Review("")
            page.reviews.append(current)
        elif prop == "reviewBody" and current is not None:
            current.text = value
        elif prop == "datePublished" and current is not None:
            current.published = _day(value)
        elif prop == "ratingValue":
            if current is not None:
                current.rating = _number(value)
            elif page.rating is None:
                page.rating = _out_of_five(_number(value), 5)
        elif prop in ("reviewCount", "ratingCount") and page.count is None and _number(value) is not None:
            page.count = int(_number(value) or 0)
    page.reviews = [r for r in page.reviews if r.text]
    return page


def reviews_in(html: str) -> ReviewPage:
    """Voto e recensioni di una pagina: prima il JSON-LD, poi i microdati per ciò che manca. Pagina senza
    recensioni = `ReviewPage` vuota, mai un errore (un sito che cambia struttura dà `vuota`)."""
    page = _from_jsonld(html)
    if page.rating is None or not page.reviews:
        extra = _from_microdata(html)
        page.rating = page.rating if page.rating is not None else extra.rating
        page.count = page.count if page.count is not None else extra.count
        page.reviews = page.reviews or extra.reviews
    unique: dict[str, Review] = {}
    for review in page.reviews:
        unique.setdefault(review.text, review)
    page.reviews = list(unique.values())
    return page


def _italian(value: float) -> str:
    return f"{value:.1f}".replace(".", ",")


def page_evidence(url: str, about: str, label: str, found: ReviewPage) -> list[Evidence]:
    """Una prova per pagina: voto medio e le recensioni più recenti citate tra «», con la data della più recente.
    La deduplicazione per URL (`relevance.apply`) terrebbe una sola prova per pagina comunque."""
    if found.empty:
        return []
    parts = []
    if found.rating is not None:
        count = f" ({found.count} recensioni)" if found.count else ""
        parts.append(f"Voto medio {_italian(found.rating)} su 5{count}.")
    recent = sorted(found.reviews, key=lambda r: r.published or date.min, reverse=True)[:QUOTES]
    for review in recent:
        quote = clean(review.text, QUOTE_MAX)
        if quote:
            voto = f" ({_italian(review.rating)}/5)" if review.rating is not None else ""
            parts.append(f"«{quote}»{voto}")
    newest = max((r.published for r in recent if r.published), default=None)
    ev = evidence("clienti", url, f"{about} su {label}", " ".join(parts), published_at=newest)
    return [ev.model_copy(update={"rating": found.rating})] if ev is not None else []


# --- il raccoglitore di un sito -------------------------------------------------------------------------------

def name_in(text: str, subject: Subject) -> bool:
    """Un indirizzo o un'etichetta col **solo** nome del soggetto (forma societaria a parte, spazi e trattini
    ignorati): «Acme-Finta-Srl» e «acmefinta» sono «Acme Finta S.r.l.»; «Acme-Finta-Bis» e «altra-ditta» no."""
    core = name_words(subject.name).replace(" ", "")
    return bool(core) and name_words(fold(text)).replace(" ", "") == core


ROBOTS_DENIED = "robots.txt vieta la lettura automatica: apri il link"
LATER = "aspetta il tuo controllo, dopo le altre fonti"


def robots_allow(url: str, ctx: CollectContext) -> bool:
    """robots.txt conta solo con l'interruttore «Rispetto di robots.txt» acceso (spento di serie, §4.3). Vale per
    ogni pagina, non solo la prima; un robots.txt per sito in tutta l'indagine (`ctx.robots`)."""
    from searchjob.jobs import respects_robots, robots_for

    if not respects_robots():
        return True
    try:
        return bool(robots_for(url, ctx.client, ctx.robots).can_fetch("*", url))
    except Exception:  # noqa: BLE001 - robots.txt illeggibile: come assente (`robots_for`)
        return True


@dataclass
class _Walk:
    """Lettura di un sito per un soggetto: pagine da leggere, già viste e prove trovate. Sopravvive al rinvio del
    passaggio al capo, così la lettura riprende da dove si era fermata."""

    queue: list[str]
    seen: set[str] = field(default_factory=set)
    found: list[Evidence] = field(default_factory=list)


class SiteCollector:
    """Un sito di recensioni letto col browser. Una sottoclasse dice dove cominciare (`start`), dove andare dopo
    una pagina (`follow`, es. dalla ricerca alla scheda) e il link da aprire a mano (`link`).
    Un blocco non fa aspettare nessuno: la fonte esce `bloccata` e il passaggio al capo va in `ctx.handoffs`, che
    il servizio esegue dopo la raccolta automatica (`handoff.run_pending`)."""

    name = "pagine"
    site = ""  # host per lo stato della fonte
    label = ""  # nome del sito nelle prove

    def start(self, subject: Subject) -> str | None:
        raise NotImplementedError

    def follow(self, page: Outcome, subject: Subject) -> list[str]:
        return []

    def link(self, subject: Subject) -> str | None:
        return self.start(subject)

    def about(self, subject: Subject) -> str:
        return query_name(subject.name)

    def _status(self, state: str, url: str | None, detail: str = "") -> SourceStatus:
        return SourceStatus(site=self.site, status=state, url=url, detail=detail)  # type: ignore[arg-type]

    def _final(self, final: SourceStatus, walk: _Walk, link: str | None) -> SourceStatus:
        return self._status("letta", link) if walk.found and final.status != "errore" else final

    def collect(self, subject: Subject, ctx: CollectContext) -> tuple[list[Evidence], list[SourceStatus]]:
        if not wants_company(subject):
            return [], []
        try:
            first, link = self.start(subject), self.link(subject)
        except Exception:  # noqa: BLE001 - contratto: mai eccezioni fuori dal raccoglitore
            return [], []
        if not first:
            return [], []
        if not direct_read_allowed(first):
            return [], [self._status("saltata", link, "questo sito non si legge in automatico: apri il link")]
        if first in ctx.blocked:
            return [], [self._status("bloccata", link, ctx.blocked.reason(first))]
        if ctx.expired():
            return [], [self._status("saltata", link, "tempo finito")]
        if not robots_allow(first, ctx):
            return [], [self._status("saltata", link, ROBOTS_DENIED)]
        walk, reader = _Walk([first]), BrowserReader(ctx)
        try:
            final, stopped = self._walk(subject, ctx, reader, walk, link, visible=False)
        except Exception:  # noqa: BLE001 - contratto: mai eccezioni fuori dal raccoglitore
            final, stopped = self._status("errore", link, "lettura non riuscita"), None
        finally:
            reader.close()
        if stopped is not None:
            ctx.handoffs.append(PendingHandoff(subject.key(), self.site,
                                               partial(self._resume, subject, ctx, walk, link, stopped)))
        return list(walk.found), [self._final(final, walk, link)]

    def _walk(self, subject: Subject, ctx: CollectContext, reader: Any, walk: _Walk, link: str | None, *,
              visible: bool) -> tuple[SourceStatus, str | None]:
        """Legge la coda con `reader` (nascosto o la finestra del capo). Ritorna lo stato e, per un blocco appena
        visto dalla lettura automatica, il motivo da passare al capo (la pagina resta in testa alla coda)."""
        final = self._status("vuota", link, "nessuna recensione trovata")
        while walk.queue:
            url = walk.queue.pop(0)
            if url in walk.seen or not direct_read_allowed(url):
                continue
            walk.seen.add(url)
            if not robots_allow(url, ctx):
                final = self._status("saltata", link or url, ROBOTS_DENIED)
                continue
            outcome = reader.read(url)
            if outcome.kind == "blocked":
                if not visible and outcome.fresh:
                    walk.queue.insert(0, url)
                    walk.seen.discard(url)
                    return self._status("bloccata", link or url, f"{outcome.reason}; {LATER}"), outcome.reason
                return self._status("bloccata", link or url, outcome.reason), None
            if outcome.kind == "failed":
                return self._status("errore", link or url, outcome.reason), None
            if outcome.kind == "skipped":
                return (final if walk.found else self._status("saltata", link or url, outcome.reason)), None
            if outcome.status is None or outcome.status < 400:
                walk.found += page_evidence(url, self.about(subject), self.label, reviews_in(outcome.html))
            walk.queue += self.follow(outcome, subject)
        return final, None

    def _resume(self, subject: Subject, ctx: CollectContext, walk: _Walk, link: str | None,
                reason: str) -> tuple[list[Evidence], SourceStatus]:
        """Dopo la raccolta automatica: la finestra visibile sulla pagina bloccata, poi la lettura continua da sola.
        Ritorna solo le prove nuove e lo stato finale della fonte."""
        from searchjob.inquiry.handoff import Handoff

        before = len(walk.found)
        visible = Handoff(ctx, site=self.site, link=link or walk.queue[0], reason=reason)
        try:
            final, _ = self._walk(subject, ctx, visible, walk, link, visible=True)
        except Exception:  # noqa: BLE001 - contratto: mai eccezioni fuori dal raccoglitore
            final = self._status("errore", link, "lettura non riuscita")
        finally:
            visible.close()
        final = self._final(final, walk, link)
        visible.finish(final)
        return walk.found[before:], final
