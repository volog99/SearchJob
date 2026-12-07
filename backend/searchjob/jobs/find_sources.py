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

from searchjob import monitor
from searchjob.jobs import site_session, websearch
from searchjob.jobs.classify import Classification, classify_site
from searchjob.jobs.limits import api_catalog, blocked_portals, limits
from searchjob.jobs.models import (
    Source,
    SourceRecipe,
    SourceReputation,
    clear_off_state,
)
from searchjob.jobs.recipe_learn import (
    NeedsCostConfirmation,
    estimate_tokens,
    learn_recipe,
)
from searchjob.jobs.sources.ats.detect import detect_ats
from searchjob.jobs.sources.base import (
    RawJob,
    SearchQuery,
    SourceDeferred,
    expand_roles,
    mark_read_with,
)
from searchjob.jobs.webpolicy import host
from searchjob.monitor import DiscoveryEvent, FallbackEvent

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
    robots: dict[str, Any] = {}  # un client per lettura, chiuso da fetch_page
    return lambda url: fetch_page(url, None, robots, respect_robots=respect)


def site_domain(url: str) -> str:
    """Dominio del sito: per i portali noti il loro dominio (it.indeed.com → indeed.com)."""
    name = host(url)
    known = list(blocked_portals()["delicati"]) + [p["dominio"] for p in blocked_portals()["lista"]]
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
        # pagina che non risponde: una piattaforma di selezione nota si riconosce già dall'indirizzo
        return (first, "") if first.kind == "jsonld_ats" else None
    return classify_site(url, html, None, lim), html


class SearchUnavailable(Exception):
    """La ricerca web non ha risposto: il motivo va mostrato in chiaro, non come errore 500."""


def _site(session: Session, profile: Any, url: str, title: str, snippet: str, c: Classification,
          html: str) -> FoundSite:
    rep = session.get(SourceReputation, site_domain(url))
    text = f"{title} {snippet} {_TAGS.sub(' ', html)}"
    return FoundSite(domain=site_domain(url), name=title or site_domain(url), url=url, kind=c.kind, reason=c.reason,
                     pertinence=pertinence(profile, text), score=rep.score if rep else None,
                     summary=rep.summary if rep else "", cost=estimate_tokens(html) if c.kind == "layout" else 0,
                     guide=c.guide)


def find_sites(session: Session, profile: Any, roles: list[str] | None = None, zone: str | None = None) -> FindResult:
    with monitor.track(DiscoveryEvent, operation="siti") as row:
        result = _find_sites(session, profile, roles, zone)
        row.update(found=len(result.sites))
    return result


def _find_sites(session: Session, profile: Any, roles: list[str] | None, zone: str | None) -> FindResult:
    from searchjob.core import tasks
    from searchjob.jobs.discovery import discovery_queries

    lim, fetch, backend = limits(session), _fetch(session), websearch.get_backend()
    seen: set[str] = set()
    found: list[FoundSite] = []
    queries, answered = discovery_queries(profile, roles, zone), 0
    for n, query in enumerate(queries):
        tasks.report(5 + 85 * n // max(1, len(queries)),
                     f"Ricerca {n + 1} di {len(queries)}: {len(seen)} siti controllati, {len(found)} utili")
        results = backend.search(query, max_results=10)
        answered += bool(results)
        for result in results:
            domain = site_domain(result.url)
            if not domain or domain in seen or len(seen) >= MAX_CHECKED:
                continue
            seen.add(domain)
            classified = _classify(result.url, fetch, lim)
            if classified is None or classified[0].kind == "vietato":
                continue
            c, html = classified
            found.append(_site(session, profile, result.url, result.title or "", result.snippet or "", c, html))
            _propose(session, profile.id, found[-1], c, html)
    if not answered and backend.last_error:
        raise SearchUnavailable(f"{backend.last_error}: controlla il servizio di ricerca web in Collegamenti")
    found.sort(key=lambda s: (s.pertinence is None, -(s.pertinence or 0)))
    top = found[:MAX_SITES]
    _drop_extra_proposals(session, profile.id, {s.domain for s in top})
    unreviewed = [s for s in top if session.get(SourceReputation, s.domain) is None]
    return FindResult(top, REVIEW_TOKENS * len(unreviewed))


def add_by_hand(session: Session, profile: Any, url: str) -> Source:
    """«Aggiungi a mano»: un sito o una pagina «lavora con noi» classificata come le altre proposte.

    Nel monitor solo l'host dell'indirizzo, mai il percorso o la query."""
    with monitor.track(DiscoveryEvent, operation="a_mano", name=_monitor_host(url)) as row:
        source = _add_by_hand(session, profile, url)
        row.update(found=1)
    return source


def _monitor_host(url: str) -> str | None:
    try:
        return site_domain(url) or None
    except ValueError:  # indirizzo malformato: l'errore lo dà la funzione, come senza monitor
        return None


def _add_by_hand(session: Session, profile: Any, url: str) -> Source:
    classified = _classify(url, _fetch(session), limits(session))
    if classified is None:
        raise ValueError("Il sito non risponde: controlla l'indirizzo e riprova")
    c, html = classified
    if c.kind == "vietato":
        raise ValueError(c.reason)
    site = _site(session, profile, url, "", "", c, html)
    _propose(session, profile.id, site, c, html)
    source = _proposal(session, profile.id, site.domain)
    assert source is not None
    return source


def _proposal(session: Session, profile_id: uuid.UUID, domain: str) -> Source | None:
    rows = session.exec(select(Source).where(Source.profile_id == profile_id)).all()
    return next((s for s in rows if s.config.get("domain") == domain), None)


def _propose(session: Session, profile_id: uuid.UUID, site: FoundSite, c: Classification, html: str = "") -> None:
    """`serve_js` (spec js-formati §4): la pagina statica di un sito da ricetta è vuota, si leggerà sempre col browser."""
    from searchjob.jobs.render import SERVE_JS
    from searchjob.jobs.site_survey import needs_js

    existing = _proposal(session, profile_id, site.domain)
    if existing is not None and existing.status != "proposta":
        return  # già attiva o in uso: non si tocca
    source = existing or Source(profile_id=profile_id, kind="sito", status="proposta")
    source.name = site.name[:200]
    source.config = {"url": site.url, "domain": site.domain, "classe": c.kind, "api": c.api, "guida": c.guide,
                     "pertinenza": site.pertinence, "costo": site.cost, "motivo": c.reason,
                     SERVE_JS: c.kind == "layout" and needs_js(html) is not None}
    session.add(source)
    session.commit()


def _drop_extra_proposals(session: Session, profile_id: uuid.UUID, keep: set[str]) -> None:
    for source in session.exec(select(Source).where(Source.profile_id == profile_id, Source.status == "proposta",
                                                    Source.kind == "sito")).all():
        if source.config.get("domain") not in keep:
            session.delete(source)
            site_session.forget(source.id)
    session.commit()


def _portal_guide(domain: str, profile: Any) -> str:
    from searchjob.jobs.search import build_query

    query = build_query(profile)
    for portal in blocked_portals()["lista"]:
        if portal["dominio"] == domain:
            link = portal.get("ricerca", f"https://www.{domain}").format(
                q=quote_plus(query.roles[0] if query.roles else ""), l=quote_plus(query.zone or ""))
            return (f"{portal['avviso_email']} Ricerca già compilata: {link}. Gli avvisi arrivano all'indirizzo "
                    "collegato in Collegamenti › Email, nella cartella indicata per gli avvisi.")
    return f"Attiva gli avvisi email su {domain} e inoltrali all'indirizzo collegato in Collegamenti › Email."


def _activate_one(session: Session, profile: Any, source: Source, kind: str, confirmed: bool) -> Activation:
    domain, url = source.config["domain"], source.config["url"]
    api = source.config.get("api") or {}
    if kind == "jsonld_ats":
        found = detect_ats(api.get("url") or url) or detect_ats(url)
        source.kind = "ats" if found else "jsonld"
        source.config = {**source.config, **({"vendor": found[0], "tenant": found[1]} if found else {})}
        source.status = "attiva"
    elif kind == "endpoint_pubblico" and api.get("url") and api_catalog().get(str(api.get("vendor")), {}).get(
            "formato", "json") == "json":
        params = dict(parse_qsl(urlsplit(api["url"]).query))
        source.kind, source.status = "public_endpoint", "attiva"
        source.config = {**source.config, "endpoint": {"url": api["url"], "method": "GET", "params": params,
                                                       "key_kind": "nessuna", "headers": {}}}
    elif kind == "api_ufficiale":
        source.kind, source.status = "api", "in_attesa_chiave"
        guide = (f"Registrati come sviluppatore su {api.get('url') or domain}, richiedi una chiave di ricerca e "
                 "incollala in Collegamenti. Usa solo chiavi tue: mai chiavi trovate in rete.")
        source.config = {**source.config, "guida": guide}
    elif kind == "solo_email":
        source.kind, source.status = "portale", "solo_email"
        source.config = {**source.config, "guida": _portal_guide(domain, profile)}
        _email_alerts_on(session, profile.id)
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


def _email_alerts_on(session: Session, profile_id: uuid.UUID) -> None:
    """«Solo avviso email» accende davvero la fonte degli avvisi (spec Fase 10 §10.1)."""
    from searchjob.jobs.sources import ensure_default_sources

    ensure_default_sources(session, profile_id)
    alerts = session.exec(select(Source).where(Source.profile_id == profile_id, Source.kind == "email_alert")).first()
    if alerts is not None and alerts.status != "attiva":
        alerts.status = "attiva"
        session.add(alerts)


def relearn(session: Session, profile: Any, source: Source, *, confirmed: bool) -> Activation:
    """«Reimpara» un sito letto con una ricetta che non funziona più; riuscito, la fonte torna attiva."""
    source.config = {"domain": site_domain(source.config.get("url") or ""), **source.config}
    with monitor.track(DiscoveryEvent, operation="reimpara", name=source.name or source.config["domain"]) as row:
        done = _activate_one(session, profile, source, "layout", confirmed)
        if done.status == "proposta":
            clear_off_state(source)
            source.status = "attiva"
            session.add(source)
            session.commit()
        row.update(**_activation_outcome([done]))
    return done


def _activation_outcome(done: list[Activation]) -> dict[str, Any]:
    """Quanti siti sono andati avanti; «errore» se nessuno e almeno uno non si è letto o trovato."""
    failed = [d for d in done if d.status in ("non_trovata", "non_leggibile")]
    found = sum(d.status != "conferma_costo" for d in done) - len(failed)
    return {"found": found, **({"outcome": "errore"} if failed and not found else {})}


def activate(session: Session, profile: Any, items: list[tuple[str, str]], *, confirmed: bool) -> list[Activation]:
    out: list[Activation] = []
    name = items[0][0] if len(items) == 1 else None
    with monitor.track(DiscoveryEvent, operation="attiva", name=name) as row:
        for domain, kind in items:
            source = _proposal(session, profile.id, domain)
            if source is None or source.status != "proposta":
                out.append(Activation(domain, "non_trovata", reason="Sito non presente tra quelli trovati"))
                continue
            out.append(_activate_one(session, profile, source, kind, confirmed))
        row.update(**_activation_outcome(out))
    return out


def fallback_fetch(session: Session, source: Source, query: SearchQuery, client: httpx.Client) -> list[RawJob]:
    """Ripiego temporaneo con l'Estrattore AI per una fonte «da aggiornare» (solo dopo la conferma)."""
    with monitor.track(FallbackEvent, name=source.name or "") as row:
        try:
            jobs = _fallback_fetch(session, source, query, client)
        except SourceDeferred:
            row.update(outcome="rimandata")  # al giro dopo: non è un errore
            raise
        row.update(jobs=len(jobs))
    return jobs


def _fallback_fetch(session: Session, source: Source, query: SearchQuery, client: httpx.Client) -> list[RawJob]:
    from searchjob.jobs import rawdata, render
    from searchjob.jobs.manual import fetch_page
    from searchjob.jobs.recipe import Recipe
    from searchjob.jobs.sources.extract_ai import local_turn, source_postings
    from searchjob.jobs.sources.recipe_page import AI_READING, uses_browser

    url = source.config.get("url") or ""
    per_site = bool(source.config.get(AI_READING))  # «Leggi con l'AI»: sul PC finché manca la scelta iniziale
    local_turn(session, source.profile_id, per_site=per_site)  # tetto pieno: la pagina non si scarica
    lim = limits(session)
    row = session.exec(select(SourceRecipe).where(SourceRecipe.source_id == source.id)).first()
    found: list[RawJob] = []  # annunci già nei dati della pagina resa, senza AI
    browser = uses_browser(source, Recipe.model_validate(row.recipe) if row is not None and row.recipe else None)
    if browser:
        with rawdata.RawRun(source.id) as raw:  # la sessione è di chi chiama: si scrive subito, una volta
            html, found = render.read_page(url, lim, source.kind, client=client, company=source.name or None,
                                           raw=raw)
    else:
        html = fetch_page(url, client, respect_robots=lim.respect_robots, lim=lim)
    roles = expand_roles(query.roles)
    read = mark_read_with(source_postings(session, source, html, url, query.roles, per_site=per_site,
                                          client=client, lim=lim), "browser" if browser else "pagina")
    return [j for j in read + found if not roles or any(r.lower() in (j.title or "").lower() for r in roles)]


def fallback_allowed(session: Session, source: Source) -> bool:
    return source.status == "da_aggiornare" and (not limits(session).confirm_cost
                                                 or bool(source.config.get("ripiego_confermato")))
