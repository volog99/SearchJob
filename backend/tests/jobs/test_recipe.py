from pathlib import Path
from typing import Any

import httpx
import pytest
from pydantic import ValidationError
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.jobs.models import Source, SourceRecipe
from searchjob.jobs.recipe import Recipe, run_recipe, validate_run
from searchjob.jobs.recipe_repair import fingerprint, repair
from searchjob.jobs.sources import SearchQuery, fetch_source, recipe_page
from searchjob.models import User
from searchjob.profiles.models import Profile

FIX = Path(__file__).parents[1] / "fixtures" / "sources"
BASE = "https://dittafinta.it"
RECIPE = {
    "version": 1,
    "start_url": BASE + "/lavora?q={query}&loc={location}",
    "list_item": "div.job-card",
    "fields": {
        "title": {"css": "h2 a", "attr": "text"},
        "url": {"css": "h2 a", "attr": "href"},
        "location": {"css": ".place", "attr": "text"},
        "date": {"css": "time", "attr": "datetime"},
    },
    "pagination": {"next": "a[rel=next]", "max_pages": 3},
}


def _page(name: str) -> str:
    return (FIX / name).read_text(encoding="utf-8")


def _site(first: str = "recipe_p1.html") -> dict[str, str]:
    return {BASE + "/lavora?q=magazziniere&loc=Bergamo": _page(first), BASE + "/lavora?p=2": _page("recipe_p2.html"),
            **{f"{BASE}/j/{i}": _page("recipe_detail.html") for i in range(1, 6)}}


def test_valid_recipe_with_pagination() -> None:
    site = _site()
    items = run_recipe(Recipe.model_validate(RECIPE), site.__getitem__, "magazziniere", "Bergamo")
    assert [i["title"] for i in items] == ["Magazziniere", "Cuoco", "Autista", "Cameriere", "Elettricista"]
    assert items[0]["url"] == BASE + "/j/1" and items[0]["date"] == "2026-11-01"
    assert items[0]["location"] == "Bergamo"
    assert validate_run(items)


def test_detail_fields() -> None:
    recipe = Recipe.model_validate({**RECIPE, "detail": {"fields": {
        "description": {"css": ".job-body", "attr": "html"}, "email": {"css": "a[href^='mailto:']", "attr": "href"},
        "apply_url": {"css": "a.apply", "attr": "href"}}}})
    item = run_recipe(recipe, _site().__getitem__, "magazziniere", "Bergamo")[0]
    assert item["email"] == "mailto:hr@dittafinta.it"
    assert item["apply_url"] == BASE + "/candidati/1"
    assert "Carico merci" in item["description"]


def test_validate_run_threshold() -> None:
    good = {"title": "A", "url": "https://x.it/1"}
    assert validate_run([good] * 4 + [{"title": "B"}])  # 80%
    assert not validate_run([good] * 3 + [{"title": "B"}] * 2)
    assert not validate_run([])


@pytest.mark.parametrize("change", [
    {"fields": {**RECIPE["fields"], "salary_code": {"css": "b", "attr": "text"}}},  # campo sconosciuto
    {"start_url": "javascript:alert(1)"},
    {"list_item": "div<script>alert(1)</script>"},
    {"list_item": "div<img src=x onerror=alert(1)"},
    {"fields": {**RECIPE["fields"], "title": {"css": "h2 a", "attr": "onclick"}}},
    {"pagination": {"next": "a[rel=next]", "max_pages": 11}},
    {"script": "import os"},  # chiave sconosciuta
    {"fields": {"title": {"css": "h2", "attr": "text"}}},  # manca url
])
def test_hostile_recipes_rejected(change: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        Recipe.model_validate({**RECIPE, **change})


def test_javascript_urls_dropped_from_results() -> None:
    page = '<div class="job-card"><h2><a href="javascript:steal()">Truffa</a></h2></div>'
    items = run_recipe(Recipe.model_validate(RECIPE), lambda _u: page, "x", "y")
    assert items == [{"title": "Truffa"}]


def test_repair_after_layout_change() -> None:
    recipe = Recipe.model_validate(RECIPE)
    fp = fingerprint(recipe, _page("recipe_p1.html"))
    fixed = repair(recipe, fp, _page("recipe_v2.html"), BASE + "/lavora")
    assert fixed is not None
    items = run_recipe(fixed, lambda _u: _page("recipe_v2.html"), "x", "y")
    assert [i["title"] for i in items] == ["Magazziniere", "Cuoco", "Autista"]
    assert all(i["url"].startswith(BASE + "/j/") for i in items)
    assert repair(recipe, fp, _page("recipe_broken.html"), BASE) is None
    menu = '<ul class="menu">' + "".join(f'<li><a href="/p{i}">Pagina {i}</a></li>' for i in range(5)) + "</ul>"
    assert repair(recipe, fp, menu, BASE) is None  # una lista qualsiasi di link non diventa la lista annunci


# --- adattatore recipe_page -------------------------------------------------------------------------------

@pytest.fixture
def source(db: Session) -> Source:
    owner = db.exec(select(User)).first()
    assert owner is not None
    profile = Profile(owner_id=owner.id, name="Ricette")
    db.add(profile)
    db.commit()
    src = Source(profile_id=profile.id, kind="recipe_page", name="Ditta Finta", config={"url": BASE + "/lavora"})
    db.add(src)
    db.commit()
    db.add(SourceRecipe(source_id=src.id, recipe=RECIPE))
    db.commit()
    return src


@pytest.fixture
def no_ai(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    calls: list[str] = []
    monkeypatch.setattr(runner, "run_role", lambda *a, **k: calls.append("ai"))
    return calls


def _serve(monkeypatch: pytest.MonkeyPatch, pages: dict[str, str]) -> None:
    monkeypatch.setattr(recipe_page, "fetch_page",
                        lambda url, client, robots=None, **kw: pages.get(url, "<html></html>"))


QUERY = SearchQuery(roles=["magazziniere"], zone="Bergamo")


def test_adapter_reads_and_saves_fingerprint(db: Session, source: Source, no_ai: list[str],
                                             monkeypatch: pytest.MonkeyPatch) -> None:
    _serve(monkeypatch, _site())
    with httpx.Client() as client:
        jobs = fetch_source(db, source, QUERY, client)
    assert [j.title for j in jobs][:2] == ["Magazziniere", "Cuoco"] and len(jobs) == 5
    assert jobs[0].source_kind == "recipe_page" and jobs[0].posted_at == "2026-11-01"
    saved = db.exec(select(SourceRecipe).where(SourceRecipe.source_id == source.id)).one()
    assert saved.fingerprint and saved.failures == 0
    assert no_ai == []


def test_adapter_repairs_without_tokens(db: Session, source: Source, no_ai: list[str],
                                        monkeypatch: pytest.MonkeyPatch) -> None:
    _serve(monkeypatch, _site())
    with httpx.Client() as client:
        fetch_source(db, source, QUERY, client)
        _serve(monkeypatch, _site("recipe_v2.html"))
        jobs = fetch_source(db, source, QUERY, client)
    assert [j.title for j in jobs] == ["Magazziniere", "Cuoco", "Autista"]
    saved = db.exec(select(SourceRecipe).where(SourceRecipe.source_id == source.id)).one()
    db.refresh(saved)
    assert saved.version == 2 and saved.recipe["list_item"] != "div.job-card"
    assert source.status == "attiva" and no_ai == []


def test_broken_selectors_outdated_on_second_read(db: Session, source: Source, no_ai: list[str],
                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    _serve(monkeypatch, _site("recipe_broken.html"))
    with httpx.Client() as client:
        assert fetch_source(db, source, QUERY, client) == []
        assert source.status == "attiva"
        assert fetch_source(db, source, QUERY, client) == []
    assert source.status == "da_aggiornare"
    assert source.last_error and "token" in source.last_error
    saved = db.exec(select(SourceRecipe).where(SourceRecipe.source_id == source.id)).one()
    db.refresh(saved)
    assert saved.status == "da_aggiornare" and saved.failures == 2
    assert no_ai == []


# --- revisione finale: confini del sito ed errori di una sola pagina ---------------------------------------

def test_detail_pages_only_on_same_site_and_errors_skipped() -> None:
    html = ('<div class="lista"><div class="job-card"><h2><a href="https://www.altro-sito.example/x">A</a></h2></div>'
            '<div class="job-card"><h2><a href="/j/1">B</a></h2></div><div class="job-card"><h2>'
            '<a href="/j/404">C</a></h2></div></div>')
    asked: list[str] = []

    def fetch(url: str) -> str:
        asked.append(url)
        if url.endswith("/j/404"):
            raise PermissionError("vietato da robots")
        return html if "lavora" in url else _page("recipe_detail.html")

    recipe = Recipe.model_validate({**RECIPE, "pagination": None, "detail": {"fields": {
        "description": {"css": ".job-body", "attr": "html"}}}})
    items = run_recipe(recipe, fetch, "magazziniere", "Bergamo")
    assert [i["title"] for i in items] == ["B", "C"]  # l'annuncio su un altro sito non si segue
    assert not [u for u in asked if "altro-sito" in u] and "Carico merci" in items[0]["description"]


def test_literal_brace_in_start_url_does_not_crash() -> None:
    recipe = Recipe.model_validate({**RECIPE, "start_url": BASE + "/lavora?f={%22a%22}&q={query}", "pagination": None})
    assert run_recipe(recipe, lambda url: "<html></html>", "magazziniere", "") == []


@pytest.mark.parametrize("selector", ["div.job:first", "div.job[", "a:contains(x"])
def test_unsupported_selectors_rejected_at_validation(selector: str) -> None:
    with pytest.raises(ValidationError):
        Recipe.model_validate({**RECIPE, "list_item": selector})


def test_empty_listing_is_not_a_changed_site(db: Session, source: Source, no_ai: list[str],
                                            monkeypatch: pytest.MonkeyPatch) -> None:
    _serve(monkeypatch, _site())
    with httpx.Client() as client:
        fetch_source(db, source, QUERY, client)
        empty = '<html><body><h1>Lavora con noi</h1><div class="lista"><p>Nessuna posizione aperta</p></div></body></html>'
        _serve(monkeypatch, {BASE + "/lavora?q=magazziniere&loc=Bergamo": empty})
        for _ in range(3):
            assert fetch_source(db, source, QUERY, client) == []
    assert source.status == "attiva"
