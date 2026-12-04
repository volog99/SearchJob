"""Adattatore `recipe_page`: legge un sito con la sua ricetta (spec Fonti intelligenti §4.3), senza AI.

Se la lettura non è valida prova la riparazione locale; due letture non valide di fila mettono la fonte
«da aggiornare» (in pausa) con il costo stimato della riscrittura."""

from datetime import UTC, datetime
from typing import Any

import httpx
from sqlmodel import Session, select

from searchjob.core.db import engine
from searchjob.jobs import webpolicy
from searchjob.jobs.limits import limits
from searchjob.jobs.manual import fetch_page
from searchjob.jobs.models import Source, SourceRecipe
from searchjob.jobs.recipe import Recipe, run_recipe, validate_run
from searchjob.jobs.recipe_learn import estimate_tokens
from searchjob.jobs.recipe_repair import empty_listing, fingerprint, repair
from searchjob.jobs.sources.base import (
    RawJob,
    SearchQuery,
    SourcePaused,
    expand_roles,
    matches_roles,
)

MAX_FAILURES = 2
LOCAL_READING = "modello_locale"  # scelta per sito «Leggi con il modello locale» (spec estrazione locale §4b)


def _browser_page(url: str) -> str:
    from playwright.sync_api import sync_playwright

    from searchjob.core.browser import launch_chromium, new_page

    if webpolicy.private(url):
        raise PermissionError("Indirizzo non pubblico: lettura non consentita")
    with sync_playwright() as p:
        browser = launch_chromium(p)
        try:
            page = new_page(browser)
            webpolicy.guard_requests(page, url)  # redirect, iframe e script non escono verso la rete di casa
            page.goto(url, wait_until="networkidle", timeout=30_000)
            return page.content()
        finally:
            browser.close()


def _raw(item: dict[str, Any]) -> RawJob:
    email = item.get("email", "")
    contacts = {k: item[k] for k in ("phone", "contact_name") if item.get(k)}
    return RawJob(source_kind="recipe_page", fetched_at=datetime.now(UTC), title=item["title"], url=item["url"],
                  company=item.get("company"), location=item.get("location"), posted_at=item.get("date"),
                  description=item.get("description"), salary_text=item.get("salary"),
                  apply_email=email.removeprefix("mailto:").split("?")[0] or None, apply_url=item.get("apply_url"),
                  raw={"contatti": contacts} if contacts else {})


class RecipePageAdapter:
    kind = "recipe_page"

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        if source.config.get(LOCAL_READING):
            return self._with_local_model(source, query, client)
        with Session(engine) as session:
            row = session.exec(select(SourceRecipe).where(SourceRecipe.source_id == source.id)).first()
            if row is None:
                raise ValueError("Questa fonte non ha ancora una ricetta di lettura")
            lim = limits(session)
            respect = lim.respect_robots
            recipe = Recipe.model_validate(row.recipe)
            robots: dict[str, Any] = {}
            first: list[str] = []

            def fetch(url: str) -> str:
                html = fetch_page(url, client, robots, respect_robots=respect, lim=lim)  # robots, rete privata, ritmo
                if recipe.render == "browser":
                    html = _browser_page(url)
                first.append(html)
                return html

            what, where = (query.roles[0] if query.roles else ""), (query.zone or "")
            items = run_recipe(recipe, fetch, what, where)
            if not items and first and empty_listing(row.fingerprint, first[0]):
                return []  # «nessuna posizione aperta»: la ricetta funziona, oggi non ci sono annunci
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
        return [_raw(i) for i in items if i.get("title") and i.get("url")]

    @staticmethod
    def _with_local_model(source: Source, query: SearchQuery, client: httpx.Client) -> list[RawJob]:
        """La pagina la legge l'Estrattore con un modello sul PC (NuExtract) invece della ricetta: regge i cambi del
        sito ma occupa la GPU, e conta nel tetto di pagine per giro. Senza modello locale la fonte va in errore."""
        from searchjob.jobs.sources.extract_ai import extract_postings, local_turn

        url = source.config.get("url")
        if not url:
            raise ValueError("Indica l'indirizzo della pagina degli annunci")
        with Session(engine) as session:
            row = session.exec(select(SourceRecipe).where(SourceRecipe.source_id == source.id)).first()
            local_turn(session, source.profile_id, local_only=True)  # tetto pieno: la pagina non si scarica
            lim = limits(session)
            robots: dict[str, Any] = {}  # robots.txt condiviso tra la pagina e le sue locandine
            html = fetch_page(url, client, robots, respect_robots=lim.respect_robots, lim=lim)
            if row is not None and Recipe.model_validate(row.recipe).render == "browser":
                html = _browser_page(url)
            jobs = extract_postings(session, source.profile_id, html, url, local_only=True, client=client,
                                    robots=robots, lim=lim)
        roles = expand_roles(query.roles)
        return [j.model_copy(update={"source_kind": "recipe_page"}) for j in jobs if matches_roles(j.title, roles)]
