"""Adattatore `recipe_page`: legge un sito con la sua ricetta (spec Fonti intelligenti §4.3), senza AI.

Se la lettura non è valida prova la riparazione locale; due letture non valide di fila mettono la fonte
«da aggiornare» (in pausa) con il costo stimato della riscrittura. I siti che si riempiono con JavaScript (`serve_js`
nella `Source.config`) o con ricetta `render = "browser"` passano sempre dal browser (`render.read_page`): agli annunci
della ricetta o del modello locale si aggiungono quelli già nei dati della pagina (JSON), senza AI. Le pagine rese
finiscono nei dati grezzi della fonte (`rawdata`) e ogni annuncio dice con che cosa è stato letto («Letto con»)."""

from datetime import UTC, datetime
from typing import Any

import httpx
from parsel import Selector
from sqlmodel import Session, select

from searchjob.core.db import engine
from searchjob.core.vault import VaultLocked
from searchjob.jobs import limits as round_limits
from searchjob.jobs import rawdata, render, site_session
from searchjob.jobs.limits import limits
from searchjob.jobs.manual import USER_AGENT, fetch_page
from searchjob.jobs.models import Source, SourceRecipe
from searchjob.jobs.recipe import Recipe, run_recipe, validate_run
from searchjob.jobs.recipe_learn import estimate_tokens
from searchjob.jobs.recipe_repair import empty_listing, fingerprint, repair
from searchjob.jobs.sources.base import (
    RawJob,
    SearchQuery,
    SourcePaused,
    expand_roles,
    mark_read_with,
    matches_roles,
)

MAX_FAILURES = 2
# scelta per sito «Leggi con l'AI invece della ricetta» (spec estrazione locale §4b, Provider AI liberi §3): la chiave
# salvata resta quella di quando la lettura era solo sul PC, nessuna migrazione dei dati
AI_READING = "modello_locale"


def uses_browser(source: Source, recipe: Recipe | None) -> bool:
    """Il sito si legge col browser: pagina che si riempie con JavaScript o ricetta imparata sulla pagina resa."""
    return bool(source.config.get(render.SERVE_JS)) or (recipe is not None and recipe.render == "browser")


def _raw(item: dict[str, Any]) -> RawJob:
    email = item.get("email", "")
    contacts = {k: item[k] for k in ("phone", "contact_name") if item.get(k)}
    return RawJob(source_kind="recipe_page", fetched_at=datetime.now(UTC), title=item["title"], url=item["url"],
                  company=item.get("company"), location=item.get("location"), posted_at=item.get("date"),
                  description=item.get("description"), salary_text=item.get("salary"),
                  apply_email=email.removeprefix("mailto:").split("?")[0] or None, apply_url=item.get("apply_url"),
                  raw={"contatti": contacts} if contacts else {})


def _session_cookies(source: Source, recipe: Recipe, browser: bool) -> list[dict[str, Any]] | None:
    """Cookie dell'accesso salvato (cassaforte chiusa): None se la ricetta non prevede un accesso."""
    if recipe.login is None:
        return None
    if browser:
        raise SourcePaused("Questo sito richiede l'accesso e per ora si legge solo senza browser: rifai l'accesso")
    try:
        cookies = site_session.load(source.id)
    except VaultLocked:
        raise SourcePaused("Per leggere questo sito serve la cassaforte aperta: sbloccala") from None
    if not cookies:
        raise SourcePaused("L'accesso al sito non c'è più: usa «Rifai accesso» nelle fonti")
    return cookies


def _fetch_logged(url: str, cookies: list[dict[str, Any]], robots: dict[str, Any], respect: bool, lim: Any, *,
                  origin: str) -> str:
    with site_session.client(cookies, origin=origin, timeout=20, headers={"User-Agent": USER_AGENT}) as own:
        return fetch_page(url, own, robots, respect_robots=respect, lim=lim)


class RecipePageAdapter:
    kind = "recipe_page"

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        raw = rawdata.RawRun(source.id)  # pagine rese del giro, scritte una volta sola fuori dalla sessione
        try:
            if source.config.get(AI_READING):
                return self._with_ai(source, query, client, raw)
            return self._with_recipe(source, query, client, raw)
        finally:
            raw.flush()  # anche quando la fonte va «da aggiornare»: la pagina resa aiuta a capire perché

    def _with_recipe(self, source: Source, query: SearchQuery, client: httpx.Client,
                     raw: rawdata.RawRun) -> list[RawJob]:
        with Session(engine) as session:
            row = session.exec(select(SourceRecipe).where(SourceRecipe.source_id == source.id)).first()
            if row is None:
                raise ValueError("Questa fonte non ha ancora una ricetta di lettura")
            lim = limits(session)
            respect = lim.respect_robots
            recipe = Recipe.model_validate(row.recipe)
            respect = respect and recipe.login is None  # sito con accesso imparato dall'utente: robots solo informazione
            robots: dict[str, Any] = {}
            first: list[str] = []
            browser = uses_browser(source, recipe)
            cookies = _session_cookies(source, recipe, browser)
            found: list[RawJob] = []  # annunci già nei dati delle pagine rese

            def fetch(url: str) -> str:
                if not browser and cookies is not None:
                    html = _fetch_logged(url, cookies, robots, respect, lim, origin=recipe.start_url)
                    if recipe.login and recipe.login.logged_in and not first and not Selector(text=html).css(
                            recipe.login.logged_in):
                        raise SourcePaused("L'accesso al sito è scaduto: usa «Rifai accesso» nelle fonti")
                elif not browser:
                    html = fetch_page(url, client, robots, respect_robots=respect, lim=lim)  # robots, rete privata, ritmo
                elif first and not round_limits.render_room():
                    return ""  # tetto del browser pieno: paginazione e dettagli si fermano, resta la lista già letta
                else:
                    html, jobs = render.read_page(url, lim, self.kind, client=client, robots=robots,
                                                  company=source.name or None, raw=raw)
                    found.extend(jobs)
                first.append(html)
                return html

            what, where = (query.roles[0] if query.roles else ""), (query.zone or "")
            items = run_recipe(recipe, fetch, what, where)
            if not items and first and empty_listing(row.fingerprint, first[0]):
                return _matching(found, query)  # «nessuna posizione aperta»: la ricetta funziona, oggi niente annunci
            if not validate_run(items) and first and (fixed := repair(recipe, row.fingerprint, first[0],
                                                                        recipe.start_url)):
                recipe, first = fixed, []
                items = run_recipe(recipe, fetch, what, where)
                row.recipe, row.version = recipe.model_dump(exclude_none=True), row.version + 1
            if validate_run(items):
                row.failures, row.status, row.fingerprint = 0, "valida", fingerprint(recipe, first[0])
            else:
                row.failures += 1
                if row.failures >= MAX_FAILURES:
                    row.status = "da_aggiornare"
            session.add(row)
            session.commit()
            if row.status == "da_aggiornare":
                cost = estimate_tokens(first[0] if first else "")
                raise SourcePaused(f"Da aggiornare: il sito è cambiato e la ricetta non legge più gli annunci. "
                                   f"Riscriverla costa circa {cost} token.")
        read = mark_read_with([_raw(i) for i in items if i.get("title") and i.get("url")],
                              "browser" if browser else "pagina")
        return read + _matching(found, query)

    @staticmethod
    def _with_ai(source: Source, query: SearchQuery, client: httpx.Client,
                 raw: rawdata.RawRun | None = None) -> list[RawJob]:
        """La pagina la legge l'Estrattore con il suo provider invece della ricetta: regge i cambi del sito. Finché
        manca la scelta iniziale solo con un modello sul PC (NuExtract), che occupa la GPU e conta nel tetto di
        pagine per giro; senza modello locale la fonte va in errore con il motivo."""
        from searchjob.jobs.sources.extract_ai import local_turn, source_postings

        url = source.config.get("url")
        if not url:
            raise ValueError("Indica l'indirizzo della pagina degli annunci")
        with Session(engine) as session:
            row = session.exec(select(SourceRecipe).where(SourceRecipe.source_id == source.id)).first()
            local_turn(session, source.profile_id, per_site=True)  # tetto pieno: la pagina non si scarica
            lim = limits(session)
            recipe = Recipe.model_validate(row.recipe) if row is not None else None
        robots: dict[str, Any] = {}  # robots.txt condiviso tra la pagina e le sue locandine
        found: list[RawJob] = []
        browser = uses_browser(source, recipe)
        if browser:  # fuori dalla sessione: nessuna lettura aperta durante la rete
            html, found = render.read_page(url, lim, "recipe_page", client=client, robots=robots,
                                           company=source.name or None, raw=raw)
        else:
            html = fetch_page(url, client, robots, respect_robots=lim.respect_robots, lim=lim)
        with Session(engine) as session:
            jobs = source_postings(session, source, html, url, query.roles, per_site=True, client=client,
                                   robots=robots, lim=lim)
        roles = expand_roles(query.roles)
        read = mark_read_with([j.model_copy(update={"source_kind": "recipe_page"}) for j in jobs
                               if matches_roles(j.title, roles)], "browser" if browser else "pagina")
        return read + _matching(found, query)


def _matching(jobs: list[RawJob], query: SearchQuery) -> list[RawJob]:
    roles = expand_roles(query.roles)
    return [j for j in jobs if matches_roles(j.title, roles)]
