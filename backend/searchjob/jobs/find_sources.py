"""«Trova fonti» e «Attiva selezionati» (spec Fonti intelligenti §3.1–3.2).

La ricerca e la classificazione sono senza AI. L'AI si usa solo per imparare una ricetta (layout) e per
le recensioni, e solo con conferma del costo se l'interruttore è acceso."""

import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qsl, quote_plus, urlsplit

import httpx
from sqlmodel import Session, select

from searchjob.jobs import websearch
from searchjob.jobs.classify import USER_AGENT, Classification, classify_site
from searchjob.jobs.limits import api_catalog, blocked_portals, limits
from searchjob.jobs.models import Source, SourceRecipe, SourceReputation
from searchjob.jobs.recipe_learn import (
    NeedsCostConfirmation,
    estimate_tokens,
    learn_recipe,
)
from searchjob.jobs.sources.ats.detect import detect_ats
from searchjob.jobs.sources.base import RawJob, SearchQuery, expand_roles
from searchjob.jobs.webpolicy import host

MAX_SITES = 20
MAX_CHECKED = 40
REVIEW_TOKENS = 9_000  # stima per sito: ~50 estratti di recensione più istruzioni e risposta
_TAGS = re.compile(r"<[^>]+>")


class _Disallow:
    def can_fetch(self, *_: Any) -> bool:
        return False


@dataclass
class FoundSite:
    domain: str
    name: str
    url: str
    kind: str
    reason: str
    pertinence: int | None
    score: int | None
    summary: str
    cost: int
    guide: str | None = None


@dataclass
class FindResult:
    sites: list[FoundSite]
    review_cost_estimate: int


@dataclass
class Activation:
    domain: str
    status: str
    source_id: uuid.UUID | None = None
    guide: str | None = None
    preview: list[dict[str, Any]] = field(default_factory=list)
    estimate: int | None = None
    reason: str = ""


def _fetch(session: Session) -> Callable[[str], str]:
    from searchjob.jobs.manual import (
        fetch_page,  # import ritardato: manual → score → contatti
    )

    respect = limits(session).respect_robots
    client = httpx.Client(timeout=20, headers={"User-Agent": USER_AGENT})
    return lambda url: fetch_page(url, client, respect_robots=respect)


def site_domain(url: str) -> str:
    """Dominio del sito: per i portali noti il loro dominio (it.indeed.com → indeed.com)."""
    name = host(url)
    known = list(blocked_portals()["sempre"]) + [p["dominio"] for p in blocked_portals()["lista"]]
    return next((d for d in known if name == d or name.endswith("." + d)), name)


def pertinence(profile: Any, text: str) -> int | None:
    """Stima locale 0–100: mansioni cercate (con sinonimi) e zona nel testo. Profilo vuoto → None («n.d.»)."""
    from searchjob.jobs.search import (
        build_query,  # import ritardato: search usa questo modulo
    )

    query = build_query(profile)
    if not query.roles:
        return None
    folded = text.lower()
    hit = any(r.lower() in folded for r in expand_roles(query.roles))
    near = bool(query.zone) and query.zone.lower() in folded  # type: ignore[union-attr]
    return (70 if hit else 0) + (30 if near else 0)


def _classify(url: str, fetch: Callable[[str], str], lim: Any) -> tuple[Classification, str] | None:
    first = classify_site(url, "", None, lim)
    if first.kind in ("vietato", "solo_email"):
        return first, ""
    try:
        html = fetch(url)
    except PermissionError:  # robots.txt lo vieta
        return classify_site(url, "", _Disallow(), lim), ""  # type: ignore[arg-type]
    except (httpx.HTTPError, ValueError, OSError):
        return None
    return classify_site(url, html, None, lim), html


def find_sites(session: Session, profile: Any) -> FindResult:
    from searchjob.jobs.discovery import discovery_queries

    lim, fetch, backend = limits(session), _fetch(session), websearch.get_backend()
    seen: set[str] = set()
    found: list[FoundSite] = []
    for query in discovery_queries(profile):
        for result in backend.search(query, max_results=10):
            domain = site_domain(result.url)
            if not domain or domain in seen or len(seen) >= MAX_CHECKED:
                continue
            seen.add(domain)
            classified = _classify(result.url, fetch, lim)
            if classified is None or classified[0].kind == "vietato":
                continue
            c, html = classified
            rep = session.get(SourceReputation, domain)
            text = f"{result.title} {result.snippet} {_TAGS.sub(' ', html)}"
            found.append(FoundSite(domain=domain, name=result.title or domain, url=result.url, kind=c.kind,
                                   reason=c.reason, pertinence=pertinence(profile, text),
                                   score=rep.score if rep else None, summary=rep.summary if rep else "",
                                   cost=estimate_tokens(html) if c.kind == "layout" else 0, guide=c.guide))
            _propose(session, profile.id, found[-1], c)
    found.sort(key=lambda s: (s.pertinence is None, -(s.pertinence or 0)))
    top = found[:MAX_SITES]
    _drop_extra_proposals(session, profile.id, {s.domain for s in top})
    unreviewed = [s for s in top if session.get(SourceReputation, s.domain) is None]
    return FindResult(top, REVIEW_TOKENS * len(unreviewed))


def _proposal(session: Session, profile_id: uuid.UUID, domain: str) -> Source | None:
    rows = session.exec(select(Source).where(Source.profile_id == profile_id)).all()
    return next((s for s in rows if s.config.get("domain") == domain), None)


def _propose(session: Session, profile_id: uuid.UUID, site: FoundSite, c: Classification) -> None:
    existing = _proposal(session, profile_id, site.domain)
    if existing is not None and existing.status != "proposta":
        return  # già attiva o in uso: non si tocca
    source = existing or Source(profile_id=profile_id, kind="sito", status="proposta")
    source.name = site.name[:200]
    source.config = {"url": site.url, "domain": site.domain, "classe": c.kind, "api": c.api, "guida": c.guide,
                     "pertinenza": site.pertinence, "costo": site.cost, "motivo": c.reason}
    session.add(source)
    session.commit()


def _drop_extra_proposals(session: Session, profile_id: uuid.UUID, keep: set[str]) -> None:
    for source in session.exec(select(Source).where(Source.profile_id == profile_id, Source.status == "proposta",
                                                    Source.kind == "sito")).all():
        if source.config.get("domain") not in keep:
            session.delete(source)
    session.commit()


def _portal_guide(domain: str, profile: Any) -> str:
    from searchjob.jobs.search import build_query

    query = build_query(profile)
    for portal in blocked_portals()["lista"]:
        if portal["dominio"] == domain:
            link = portal.get("ricerca", f"https://www.{domain}").format(
                q=quote_plus(query.roles[0] if query.roles else ""), l=quote_plus(query.zone or ""))
            return (f"{portal['avviso_email']} Ricerca già compilata: {link}. Gli avvisi arrivano all'indirizzo "
                    "collegato in Impostazioni → Posta, nella cartella indicata per gli avvisi.")
    return f"Attiva gli avvisi email su {domain} e inoltrali all'indirizzo collegato in Impostazioni → Posta."


def _activate_one(session: Session, profile: Any, source: Source, kind: str, confirmed: bool) -> Activation:
    domain, url = source.config["domain"], source.config["url"]
    api = source.config.get("api") or {}
    if kind == "jsonld_ats":
        found = detect_ats(api.get("url") or url) or detect_ats(url)
        source.kind = "ats" if found else "jsonld"
        source.config = {**source.config, **({"vendor": found[0], "tenant": found[1]} if found else {})}
        source.status = "attiva"
    elif kind == "endpoint_pubblico" and api.get("url") and api_catalog().get(api.get("vendor"), {}).get(
            "formato", "json") == "json":
        params = dict(parse_qsl(urlsplit(api["url"]).query))
        source.kind, source.status = "public_endpoint", "attiva"
        source.config = {**source.config, "endpoint": {"url": api["url"], "method": "GET", "params": params,
                                                       "key_kind": "nessuna", "headers": {}}}
    elif kind == "api_ufficiale":
        source.kind, source.status = "api", "in_attesa_chiave"
        guide = (f"Registrati come sviluppatore su {api.get('url') or domain}, richiedi una chiave di ricerca e "
                 "incollala in Impostazioni → Fonti. Usa solo chiavi tue: mai chiavi trovate in rete.")
        source.config = {**source.config, "guida": guide}
    elif kind == "solo_email":
        source.kind, source.status = "portale", "solo_email"
        source.config = {**source.config, "guida": _portal_guide(domain, profile)}
    else:  # layout (o un catalogo non JSON): si impara la ricetta
        try:
            learned = learn_recipe(session, profile.id, url, confirmed=confirmed, fetch_http=_fetch(session))
        except NeedsCostConfirmation as exc:
            return Activation(domain, "conferma_costo", source.id, estimate=exc.estimate, reason=str(exc))
        if learned.recipe is None:
            return Activation(domain, "non_leggibile", source.id, reason=learned.reason)
        source.kind = "recipe_page"  # resta «proposta» finché l'utente conferma l'anteprima
        row = session.exec(select(SourceRecipe).where(SourceRecipe.source_id == source.id)).first()
        row = row or SourceRecipe(source_id=source.id)
        row.recipe, row.status, row.failures = learned.recipe.model_dump(exclude_none=True), "valida", 0
        session.add(row)
        session.add(source)
        session.commit()
        return Activation(domain, "proposta", source.id, preview=learned.preview, reason=learned.reason)
    session.add(source)
    session.commit()
    return Activation(domain, source.status, source.id, guide=source.config.get("guida"))


def activate(session: Session, profile: Any, items: list[tuple[str, str]], *, confirmed: bool) -> list[Activation]:
    out: list[Activation] = []
    for domain, kind in items:
        source = _proposal(session, profile.id, domain)
        if source is None or source.status != "proposta":
            out.append(Activation(domain, "non_trovata", reason="Sito non presente tra quelli trovati"))
            continue
        out.append(_activate_one(session, profile, source, kind, confirmed))
    return out


def fallback_fetch(session: Session, source: Source, query: SearchQuery, client: httpx.Client) -> list[RawJob]:
    """Ripiego temporaneo con l'Estrattore AI per una fonte «da aggiornare» (solo dopo la conferma)."""
    from searchjob.jobs.manual import fetch_page
    from searchjob.jobs.sources.extract_ai import extract_postings

    url = source.config.get("url") or ""
    lim = limits(session)
    html = fetch_page(url, client, respect_robots=lim.respect_robots, lim=lim)
    roles = expand_roles(query.roles)
    return [j for j in extract_postings(session, source.profile_id, html, url)
            if not roles or any(r.lower() in (j.title or "").lower() for r in roles)]


def fallback_allowed(session: Session, source: Source) -> bool:
    return source.status == "da_aggiornare" and (not limits(session).confirm_cost
                                                 or bool(source.config.get("ripiego_confermato")))
