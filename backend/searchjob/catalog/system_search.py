"""«Cerca con il sistema» (spec Selezione rapida §4): ricerca locale estesa, poi web, poi AI sotto un tetto.
Restituisce solo proposte da confermare: nulla viene attivato o salvato qui."""

import difflib
import threading
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlmodel import Session, select

from searchjob.catalog.registry import (
    CatalogItem,
    Entry,
    SystemSearch,
    entries,
    fold,
    system_search_mode,
)

ROLE = "esploratore"
ROME = ZoneInfo("Europe/Rome")
# controllo del tetto e chiamata AI una alla volta: due richieste insieme non lo superano entrambe
_AI_LOCK = threading.Lock()
MAX_PROPOSALS = 5
WEB_RESULTS = 8
WEB_HINTS = {"connettori": "connettore server MCP", "plugin": "plugin open source",
             "portali": "portale offerte di lavoro Italia", "agenzie": "agenzia per il lavoro Italia"}


class CatalogProposal(BaseModel):
    label: str
    description: str = ""
    source: str | None = None
    kind: str | None = None
    permissions: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    license: str | None = None
    item: CatalogItem | None = None  # voce del catalogo trovata in locale


class CatalogSearchOutcome(BaseModel):
    mode: SystemSearch
    proposals: list[CatalogProposal] = Field(default_factory=list)
    ai_used: bool = False
    cap_reached: bool = False
    cost_eur: float = 0.0
    message: str | None = None


class CatalogSearchStatus(BaseModel):
    cap_eur: float
    spent_eur: float
    cap_reached: bool
    ai_available: bool


class NotSearchable(Exception):
    """Il tipo di catalogo non prevede «Cerca con il sistema»."""


def _month_start(now: datetime | None = None) -> datetime:
    """Mezzanotte del 1° del mese in ora italiana, espressa in UTC come `AiCall.created_at`."""
    local = (now or datetime.now(UTC)).astimezone(ROME)
    return local.replace(day=1, hour=0, minute=0, second=0, microsecond=0).astimezone(UTC)


def _month_spend(session: Session) -> float:
    from searchjob.ai.models import AiCall

    start = _month_start()
    q = select(func.coalesce(func.sum(AiCall.cost_eur), 0.0)).where(AiCall.role == ROLE, AiCall.created_at >= start)
    return float(session.exec(q).one())


def status(session: Session, user_id: Any = None) -> CatalogSearchStatus:
    """`user_id`: chi chiede; un abbonamento conta solo per il suo proprietario."""
    from searchjob.ai import roles, runner
    from searchjob.settings.service import get_settings

    cap, spent = get_settings(session).system_search_monthly_cap_eur, _month_spend(session)
    available = bool(runner.model_chain(session, roles.load_role(ROLE, runner.ROLES_DIR), user_id=user_id))
    return CatalogSearchStatus(cap_eur=cap, spent_eur=round(spent, 4), cap_reached=spent >= cap, ai_available=available)


# --- ricerca locale estesa: parole simili (errori di battitura) e parole in qualunque sinonimo ---

def _words(entry: Entry) -> set[str]:
    return set(entry.text().split())


def local_search(tipo: str, q: str) -> list[CatalogProposal]:
    found = entries(tipo)
    words = fold(q).split()
    if not words or not found:
        return []
    vocab = sorted(set().union(*(_words(e) for e in found)))
    accepted = [{w, *difflib.get_close_matches(w, vocab, n=20, cutoff=0.75), *(v for v in vocab
                 if len(w) >= 3 and v.startswith(w))} for w in words]
    scored: list[tuple[float, int, Entry]] = []
    for pos, entry in enumerate(found):
        mine = _words(entry)
        score = sum(1 for options in accepted if options & mine) / len(words)
        if score >= 0.5 and (score == 1 or len(words) > 1):
            scored.append((score, pos, entry))
    scored.sort(key=lambda s: (-s[0], s[1]))
    return [CatalogProposal(label=e.item.label, description=e.item.description, item=e.item)
            for _, _, e in scored[:MAX_PROPOSALS]]


# --- ricerca web e riassunto AI ---

def _web_results(tipo: str, q: str) -> list[dict[str, str]]:
    from searchjob.jobs import websearch
    from searchjob.privacy.sanitize import sanitize_external

    out = []
    for r in websearch.get_backend().search(f"{q} {WEB_HINTS.get(tipo, '')}".strip(), WEB_RESULTS):
        title, _ = sanitize_external(r.title or "")
        snippet, flags = sanitize_external(r.snippet or "")
        if any("istruzione" in f for f in flags):
            snippet = ""  # un estratto che parla all'AI non arriva all'AI
        out.append({"url": r.url, "titolo": title[:200], "estratto": snippet[:400]})
    return out


def _links(results: list[dict[str, str]]) -> list[CatalogProposal]:
    return [CatalogProposal(label=r["titolo"] or r["url"], description=r["estratto"][:240], source=r["url"])
            for r in results[:MAX_PROPOSALS]]


def _ai_proposals(session: Session, tipo: str, q: str, results: list[dict[str, str]],
                  profile_id: Any, user_id: Any = None) -> list[CatalogProposal]:
    from searchjob.ai.runner import run_role

    out = run_role(ROLE, {"tipo": tipo, "richiesta": q, "risultati": results}, profile_id=profile_id,
                   session=session, level="economico", actor_id=user_id)
    urls = {r["url"] for r in results}
    return [CatalogProposal(label=p["nome"], description=p.get("descrizione") or "", source=p.get("fonte"),
                     kind=p.get("tipo"), permissions=p.get("permessi") or [], risks=p.get("rischi") or [],
                     license=p.get("licenza"))
            for p in out.get("proposte") or [] if p.get("fonte") in urls][:MAX_PROPOSALS]


def _web_search(session: Session, tipo: str, q: str, profile_id: Any, user_id: Any = None) -> CatalogSearchOutcome:

    results = _web_results(tipo, q)
    outcome = CatalogSearchOutcome(mode="web", proposals=_links(results))
    if not results or profile_id is None:
        return outcome
    with _AI_LOCK:
        return _ai_step(session, tipo, q, results, profile_id, outcome, user_id)


def _ai_step(session: Session, tipo: str, q: str, results: list[dict[str, str]], profile_id: Any,
             outcome: CatalogSearchOutcome, user_id: Any = None) -> CatalogSearchOutcome:
    from searchjob.ai.runner import AllModelsFailed

    state = status(session, user_id)
    outcome.cap_reached = state.cap_reached
    if state.cap_reached:
        outcome.message = f"Tetto del mese raggiunto ({state.cap_eur:g} €): alzalo nelle Impostazioni"
    if state.cap_reached or not state.ai_available:
        return outcome
    try:
        outcome.proposals, outcome.ai_used = _ai_proposals(session, tipo, q, results, profile_id, user_id), True
    except (AllModelsFailed, ValueError, KeyError, TypeError):
        outcome.message = "L'AI non ha risposto: ecco i link trovati"
    outcome.cost_eur = round(_month_spend(session) - state.spent_eur, 4)
    return outcome


def _sources_search(session: Session, profile: Any) -> CatalogSearchOutcome:
    from searchjob.jobs.find_sources import find_sites

    if profile is None:
        return CatalogSearchOutcome(mode="fonti", message="Scegli un profilo per cercare nuove fonti")
    sites = find_sites(session, profile).sites
    return CatalogSearchOutcome(mode="fonti", proposals=[CatalogProposal(label=s.name, description=s.reason, source=s.url,
                                                           kind=s.kind) for s in sites[:MAX_PROPOSALS]])


def search(session: Session, tipo: str, q: str, profile: Any = None, owner_id: Any = None) -> CatalogSearchOutcome:
    """Proposte per `q` nel catalogo `tipo`, senza quelle scartate da `owner_id` negli ultimi 90 giorni
    (KeyError se il tipo non esiste, NotSearchable se non previsto)."""
    outcome = _search(session, tipo, q, profile, owner_id)
    if owner_id is not None and outcome.proposals:
        from searchjob.catalog.decisions import dismissed_keys, proposal_key

        hidden = dismissed_keys(session, owner_id, tipo)
        outcome.proposals = [p for p in outcome.proposals if proposal_key(p.source, p.label) not in hidden]
    return outcome


def _search(session: Session, tipo: str, q: str, profile: Any, user_id: Any = None) -> CatalogSearchOutcome:
    mode = system_search_mode(tipo)
    if mode is None:
        raise NotSearchable(tipo)
    if not (q or "").strip():
        return CatalogSearchOutcome(mode=mode)
    if mode == "locale":
        return CatalogSearchOutcome(mode=mode, proposals=local_search(tipo, q))
    if mode == "fonti":
        return _sources_search(session, profile)
    return _web_search(session, tipo, q.strip(), profile.id if profile else None, user_id)
