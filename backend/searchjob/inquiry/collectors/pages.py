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
from searchjob.inquiry.types import CollectContext, Evidence, SourceStatus, Subject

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
        with self.ctx.limiter.slot(url, self.ctx.deadline) as ok:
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
            return Outcome("blocked", url, status=status, reason=why)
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


def robots_allow(url: str, ctx: CollectContext, cache: dict[str, Any]) -> bool:
    """robots.txt conta solo con l'interruttore «Rispetto di robots.txt» acceso (spento di serie, §4.3)."""
    from searchjob.jobs import respects_robots, robots_for

    if not respects_robots():
        return True
    return bool(robots_for(url, ctx.client, cache).can_fetch("*", url))


class SiteCollector:
    """Un sito di recensioni letto col browser. Una sottoclasse dice dove cominciare (`start`), dove andare dopo
    una pagina (`follow`, es. dalla ricerca alla scheda) e il link da aprire a mano (`link`)."""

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
        try:
            if not robots_allow(first, ctx, {}):
                return [], [self._status("saltata", link, "robots.txt vieta la lettura automatica: apri il link")]
        except Exception:  # noqa: BLE001 - robots.txt illeggibile: come assente (`robots_for`)
            pass
        return self._read(subject, ctx, first, link)

    def _read(self, subject: Subject, ctx: CollectContext, first: str,
              link: str | None) -> tuple[list[Evidence], list[SourceStatus]]:
        from searchjob.inquiry.handoff import Handoff

        reader: Any = BrowserReader(ctx)
        visible: Handoff | None = None
        found: list[Evidence] = []
        queue, seen, final = [first], set(), self._status("vuota", link, "nessuna recensione trovata")
        try:
            while queue:
                url = queue.pop(0)
                if url in seen or not direct_read_allowed(url):
                    continue
                seen.add(url)
                outcome = reader.read(url)
                if outcome.kind == "blocked" and visible is None:
                    ctx.blocked.add(url, outcome.reason)  # niente nuovi tentativi automatici su questo sito
                    reader.close()
                    visible = reader = Handoff(ctx, site=self.site, link=link or url, reason=outcome.reason)
                    outcome = visible.start(url)
                if outcome.kind == "blocked":
                    final = self._status("bloccata", link or url, outcome.reason)
                    break
                if outcome.kind == "failed":
                    final = self._status("errore", link or url, outcome.reason)
                    break
                if outcome.kind == "skipped":
                    if not found:
                        final = self._status("saltata", link or url, outcome.reason)
                    break
                if outcome.status is None or outcome.status < 400:
                    found += page_evidence(url, self.about(subject), self.label, reviews_in(outcome.html))
                queue += self.follow(outcome, subject)
        except Exception:  # noqa: BLE001 - contratto: mai eccezioni fuori dal raccoglitore
            final = self._status("errore", link, "lettura non riuscita")
        finally:
            reader.close()
        if found and final.status != "errore":
            final = self._status("letta", link)
        if visible is not None:
            visible.finish(final)
        return found, [final]
