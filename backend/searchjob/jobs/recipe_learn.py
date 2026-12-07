"""Apprendimento della ricetta di un sito con il Cacciatore (spec Fonti intelligenti §4.2).

Una sola chiamata AI per sito (più un nuovo tentativo con l'errore); poi la lettura è senza token."""

import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from pydantic import ValidationError
from sqlmodel import Session

from searchjob.ai.runner import run_role
from searchjob.jobs.htmlreduce import reduce_html
from searchjob.jobs.limits import limits
from searchjob.jobs.recipe import Recipe, run_recipe, validate_run
from searchjob.privacy import strip_hidden

Fetch = Callable[[str], str]
PREVIEW = 3  # annunci di prova
_LINK = re.compile(r"<a\b[^>]*\bhref=", re.I)


class NeedsCostConfirmation(Exception):
    def __init__(self, estimate: int) -> None:
        super().__init__(f"Imparare la lettura di questo sito costa circa {estimate} token: confermi?")
        self.estimate = estimate


@dataclass
class LearnResult:
    recipe: Recipe | None
    preview: list[dict[str, Any]] = field(default_factory=list)
    reason: str = ""


def estimate_tokens(html: str) -> int:
    """HTML ridotto (~4 caratteri a token) più istruzioni e risposta."""
    return len(reduce_html(html)) // 4 + 2_000


def _default_http(session: Session) -> Fetch:
    from searchjob.jobs.manual import fetch_page

    respect, robots = limits(session).respect_robots, {}  # un client per lettura, chiuso da fetch_page
    return lambda url: fetch_page(url, None, robots, respect_robots=respect)


def _default_browser(session: Session) -> Fetch:
    """Pagina resa col browser (`render.read_page`), con i limiti delle fonti."""
    from searchjob.jobs.render import read_page

    lim, robots = limits(session), dict[str, Any]()
    return lambda url: read_page(url, lim, "recipe_page", robots=robots)[0]


def _pick_render(url: str, fetch_http: Fetch, fetch_browser: Fetch) -> tuple[str, str]:
    """Idea di Crawlee: si prova la lettura statica e, se la pagina è quasi vuota, il browser."""
    html = fetch_http(url)
    links = len(_LINK.findall(reduce_html(html)))
    if links >= 3:
        return "http", html
    try:
        rendered = fetch_browser(url)
    except Exception:  # noqa: BLE001 - senza browser si resta sulla lettura statica
        return "http", html
    return ("browser", rendered) if len(_LINK.findall(reduce_html(rendered))) > links else ("http", html)


def _host(url: str) -> str:
    from urllib.parse import urlsplit

    return (urlsplit(url).hostname or "").lower().removeprefix("www.")


def learn_recipe(session: Session, profile_id: uuid.UUID, url: str, *, confirmed: bool,
                 fetch_http: Fetch | None = None, fetch_browser: Fetch | None = None) -> LearnResult:
    fetch_http = fetch_http or _default_http(session)
    fetch_browser = fetch_browser or _default_browser(session)
    render, html = _pick_render(url, fetch_http, fetch_browser)
    reduced = reduce_html(strip_hidden(html))  # il testo nascosto della pagina non arriva all'AI
    if limits(session).confirm_cost and not confirmed:
        raise NeedsCostConfirmation(estimate_tokens(html))
    fetch = fetch_browser if render == "browser" else fetch_http
    from searchjob.jobs.contacts import strip_people

    payload: dict[str, Any] = {"compito": "ricetta", "url": url, "html": strip_people(reduced), "ruoli": []}
    error = ""
    for _attempt in range(2):
        out = run_role("cacciatore", payload | ({"errore_precedente": error} if error else {}),
                       profile_id=profile_id, session=session, skills=["recipe"])
        if not out.get("recipe"):
            error = out.get("reason") or "Nessuna ricetta restituita"
            continue
        try:
            proposed = {k: v for k, v in out["recipe"].items() if k != "login"}  # l'accesso lo decide il codice
            recipe = Recipe.model_validate({**proposed, "render": render})
        except ValidationError as exc:
            error = "Ricetta non valida: " + "; ".join(e["msg"] for e in exc.errors())[:400]
            continue
        if _host(recipe.start_url) != _host(url):  # la ricetta parte sempre dal sito confermato dall'utente
            recipe = recipe.model_copy(update={"start_url": url})
        probe = recipe.model_copy(update={"start_url": url, "pagination": None})
        items = run_recipe(probe, lambda u: html if u == url else fetch(u), "", "", max_details=PREVIEW)
        if validate_run(items):
            return LearnResult(recipe, items[:PREVIEW], "Ricetta pronta: controlla l'anteprima e conferma")
        error = f"La ricetta trova {len(items)} elementi ma meno dell'80% ha titolo e indirizzo"
    return LearnResult(None, [], f"Non riesco a leggere questo sito ({error}). Si può seguire come «solo "
                                 "avviso email» oppure scartare.")
