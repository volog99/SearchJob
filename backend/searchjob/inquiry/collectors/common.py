"""Pezzi comuni dei raccoglitori: estratti ripuliti, nome da cercare, una chiamata JSON nel rispetto della politica.

Un estratto passa sempre da `sanitize_external`; se contiene istruzioni rivolte all'AI la prova non si crea."""

from collections.abc import Callable
from datetime import date
from typing import Any

import httpx

from searchjob.inquiry.policy import EXCERPT_MAX, blocked, host_of, site_rule
from searchjob.inquiry.relevance import is_legal_form
from searchjob.inquiry.types import (
    Category,
    CollectContext,
    Evidence,
    SourceStatus,
    Subject,
)
from searchjob.privacy import sanitize_external

TITLE_MAX = 300
USER_AGENT = "SearchJob/1.0 (strumento personale di ricerca lavoro)"


REQUEST_SECONDS = 20.0


def request_timeout(ctx: CollectContext) -> float:
    """Tempo di una richiesta: 20 s, mai oltre la scadenza della raccolta (almeno 1 s)."""
    return max(1.0, min(REQUEST_SECONDS, ctx.deadline - ctx.clock()))


def clean(text: str | None, limit: int = EXCERPT_MAX) -> str | None:
    """Testo esterno ripulito e tagliato a `limit` caratteri; `None` se contiene istruzioni per l'AI."""
    plain, flags = sanitize_external(text or "")
    if any("istruzione" in f for f in flags):
        return None
    plain = " ".join(plain.split())
    if len(plain) > limit:
        plain = plain[: limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"
    return plain


def evidence(category: Category, url: str | None, title: str | None, excerpt: str | None, *,
             site: str | None = None, published_at: date | None = None) -> Evidence | None:
    """Una prova `incerta` (la decide `relevance.apply`), oppure `None` se il testo è vuoto o sospetto."""
    head, body = clean(title, TITLE_MAX), clean(excerpt)
    if head is None or body is None:
        return None
    body = body or head[:EXCERPT_MAX]
    if not body:
        return None
    rule = site_rule(url) if url else None
    return Evidence(category=rule.category if rule else category,  # type: ignore[arg-type]
                    site=site or host_of(url or "") or "web", url=url, title=head, excerpt=body,
                    published_at=published_at)


def each(items: Any, make: Callable[[dict[str, Any]], Evidence | None]) -> list[Evidence]:
    """Una prova per voce di una risposta JSON; una voce rotta (URL malformato, campi strani) salta solo lei."""
    out: list[Evidence] = []
    for item in items if isinstance(items, list) else []:
        try:
            ev = make(item) if isinstance(item, dict) else None
        except (ValueError, TypeError, KeyError):
            continue
        if ev is not None:
            out.append(ev)
    return out


def query_name(name: str | None) -> str:
    """Nome per le domande: senza virgolette né forma societaria («Acme Finta S.r.l.» → «Acme Finta»)."""
    words = (name or "").replace('"', " ").split()
    core = list(words)
    while core and is_legal_form(core[-1]):
        core.pop()
    return " ".join(core or words)[:100].strip(" ,;-")


def wants_company(subject: Subject) -> bool:
    """Reddit, GDELT, HN lavorano solo per azienda e agenzia, mai con il nome di una persona (§5, §7)."""
    return subject.kind in ("azienda", "agenzia") and bool(query_name(subject.name))


def get_json(ctx: CollectContext, url: str, *, params: dict[str, Any] | None = None, site: str,
             link: str | None = None, headers: dict[str, str] | None = None
             ) -> tuple[Any | None, SourceStatus | None]:
    """Una richiesta GET a un'API dentro il ritmo dell'indagine. Ritorna (JSON, None) oppure (None, stato):
    `bloccata` (pagina anti-bot, 401/403/429; il sito va in `ctx.blocked`), `errore` o `saltata` (tempo finito)."""
    if url in ctx.blocked:
        return None, SourceStatus(site=site, status="bloccata", url=link, detail=ctx.blocked.reason(url))
    if ctx.expired():
        return None, SourceStatus(site=site, status="saltata", url=link, detail="tempo finito")
    try:
        with ctx.limiter.slot(url, ctx.deadline) as ok:
            if not ok:
                return None, SourceStatus(site=site, status="saltata", url=link, detail="tempo finito")
            response = ctx.client.get(url, params=params, timeout=request_timeout(ctx),
                                      headers={"User-Agent": USER_AGENT, **(headers or {})})
    except httpx.HTTPError:
        return None, SourceStatus(site=site, status="errore", url=link, detail="servizio non raggiungibile")
    return read_json(ctx, response, url=url, site=site, link=link)


def read_json(ctx: CollectContext, response: httpx.Response, *, url: str, site: str, link: str | None
              ) -> tuple[Any | None, SourceStatus | None]:
    hit, why = blocked(response.status_code, response.text, response.headers)
    if hit:
        ctx.blocked.add(url, why)
        return None, SourceStatus(site=site, status="bloccata", url=link, detail=why)
    if response.status_code >= 400:
        return None, SourceStatus(site=site, status="errore", url=link,
                                  detail=f"il servizio non risponde (HTTP {response.status_code})")
    try:
        return response.json(), None
    except ValueError:
        return None, SourceStatus(site=site, status="errore", url=link, detail="risposta non valida")
