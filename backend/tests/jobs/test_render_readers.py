"""I lettori usano il browser (spec js-formati §4): `serve_js` nella `Source.config` o ricetta `render = "browser"`
passano sempre da `render.read_page`; gli annunci già nei dati della pagina si aggiungono senza AI. Browser finto."""

import json
from typing import Any

import httpx
import pytest
from sqlmodel import Session, select

from searchjob.jobs import find_sources, limits, render
from searchjob.jobs.models import Source, SourceRecipe
from searchjob.jobs.recipe_learn import _default_browser
from searchjob.jobs.sources import (
    SearchQuery,
    extract_ai,
    fetch_source,
    jsonld,
    recipe_page,
)
from searchjob.jobs.sources.base import RawJob, SourceDeferred
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.settings.service import update_settings
from tests.jobs.test_recipe import BASE, QUERY, _site, no_ai, source  # noqa: F401  (fixture condivise)

JSON_JOBS = [{"title": "Magazziniere notturno", "url": "/j/9"}, {"title": "Grafico", "url": "/j/10"}]


def _no_static(*args: Any, **kwargs: Any) -> str:
    raise AssertionError("la pagina di un sito che serve JavaScript non si legge senza browser")


@pytest.fixture()
def browser(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """`render_page` finto: serve `pages`, conta nel tetto del giro come quello vero, mette `JSON_JOBS` nello stato
    JavaScript della prima pagina resa (`reason`: pagina che il browser non legge)."""
    state: dict[str, Any] = {"pages": {}, "rendered": [], "reason": ""}

    def fake(url: str, lim: Any = None, *, client: Any = None, robots: Any = None) -> render.Rendered:
        if not limits.render_room():
            raise SourceDeferred(limits.refuse_render())
        limits.use_rendered_page()
        js = {"__NUXT__": json.dumps({"offerte": JSON_JOBS})} if not state["rendered"] else {}
        state["rendered"].append(url)
        if state["reason"]:
            return render.Rendered(reason=state["reason"])
        return render.Rendered(html=state["pages"].get(url, "<html></html>"), status=200, state=js)

    monkeypatch.setattr(render, "render_page", fake)
    return state


def _flag(db: Session, src: Source, **config: Any) -> Source:
    src.config = {**src.config, **config}
    db.add(src)
    db.commit()
    return src


def test_serve_js_recipe_goes_through_the_browser(db: Session, source: Source, no_ai: list[str],  # noqa: F811
                                                  browser: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(recipe_page, "fetch_page", _no_static)
    browser["pages"] = _site()
    _flag(db, source, serve_js=True)
    with httpx.Client() as client:
        jobs = fetch_source(db, source, QUERY, client)
    titles = [j.title for j in jobs]
    assert titles == ["Magazziniere", "Cuoco", "Autista", "Cameriere", "Elettricista", "Magazziniere notturno"]
    assert jobs[-1].url == f"{BASE}/j/9" and jobs[-1].company == "Ditta Finta" and no_ai == []


def test_recipe_learned_on_the_rendered_page_goes_through_the_browser(db: Session, source: Source,  # noqa: F811
                                                                     no_ai: list[str], browser: dict[str, Any],  # noqa: F811
                                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(recipe_page, "fetch_page", _no_static)
    browser["pages"] = _site()
    row = db.exec(select(SourceRecipe).where(SourceRecipe.source_id == source.id)).one()
    row.recipe = {**row.recipe, "render": "browser"}
    db.add(row)
    db.commit()
    with httpx.Client() as client:
        assert len(fetch_source(db, source, QUERY, client)) == 6


@pytest.mark.parametrize("flag", [None, False])
def test_without_the_flag_only_static_reading(db: Session, source: Source, no_ai: list[str],  # noqa: F811
                                              browser: dict[str, Any], monkeypatch: pytest.MonkeyPatch,
                                              flag: bool | None) -> None:
    pages = _site()
    monkeypatch.setattr(recipe_page, "fetch_page", lambda url, client, robots=None, **kw: pages.get(url, ""))
    if flag is not None:
        _flag(db, source, serve_js=flag)
    with httpx.Client() as client:
        assert len(fetch_source(db, source, QUERY, client)) == 5
    assert browser["rendered"] == []


def test_browser_cap_keeps_the_page_already_read(db: Session, source: Source, no_ai: list[str],  # noqa: F811
                                                 browser: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(recipe_page, "fetch_page", _no_static)
    browser["pages"] = _site()
    _flag(db, source, serve_js=True)
    update_settings(db, {"rendered_pages_per_run": 1})
    try:
        with limits.search_round(db) as rnd, httpx.Client() as client:
            jobs = fetch_source(db, source, QUERY, client)
            assert len(browser["rendered"]) == 1  # la seconda pagina della lista aspetta: nessun errore
            assert [j.title for j in jobs][:3] == ["Magazziniere", "Cuoco", "Autista"] and source.status != "errore"
            assert fetch_source(db, source, QUERY, client) == []  # tetto pieno: la fonte aspetta il giro dopo
        assert source.status != "errore" and "col browser" in (rnd.note() or "") and "Ditta Finta" in rnd.note()
    finally:
        update_settings(db, {"rendered_pages_per_run": None})


def test_protected_page_error_stays_on_its_source(db: Session, source: Source, no_ai: list[str],  # noqa: F811
                                                  browser: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(recipe_page, "fetch_page", _no_static)
    browser["reason"] = render.PROTECTED.format("Cloudflare (attesa)")
    _flag(db, source, serve_js=True)
    with httpx.Client() as client:
        assert fetch_source(db, source, QUERY, client) == []
    assert source.status == "errore" and "protetto" in (source.last_error or "")
    assert "RenderFailed" not in (source.last_error or "")


def _fake_extractor(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Estrattore finto: registra l'HTML ricevuto e trova «Saldatore»."""
    seen: list[str] = []

    def extract(session: Session, profile_id: Any, html: str, url: str, **kw: Any) -> list[RawJob]:
        seen.append(html)
        from datetime import UTC, datetime

        return [RawJob(source_kind="jsonld", fetched_at=datetime.now(UTC), title="Saldatore", url=url)]

    monkeypatch.setattr(extract_ai, "extract_postings", extract)
    monkeypatch.setattr(extract_ai, "local_turn", lambda *a, **kw: None)
    return seen


def test_local_model_reading_with_serve_js(db: Session, source: Source, browser: dict[str, Any],  # noqa: F811
                                           monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(recipe_page, "fetch_page", _no_static)
    seen = _fake_extractor(monkeypatch)
    browser["pages"] = {BASE + "/lavora": "<html><body>Pagina resa</body></html>"}
    _flag(db, source, serve_js=True, **{recipe_page.LOCAL_READING: True})
    with httpx.Client() as client:
        jobs = fetch_source(db, source, SearchQuery(), client)
    assert seen == ["<html><body>Pagina resa</body></html>"]
    assert [j.title for j in jobs] == ["Saldatore", "Magazziniere notturno", "Grafico"]


def _jsonld_source(db: Session, **config: Any) -> Source:
    owner = db.exec(select(User)).first()
    assert owner is not None
    profile = Profile(owner_id=owner.id, name="Dati strutturati")
    db.add(profile)
    db.commit()
    src = Source(profile_id=profile.id, kind="jsonld", name="Agenzia Finta",
                 config={"url": "https://agenzia-finta.it/offerte", "serve_js": True, **config})
    db.add(src)
    db.commit()
    return src


def _no_sitemap() -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(404)))


def test_jsonld_with_serve_js(db: Session, browser: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(jsonld, "fetch_page", _no_static)
    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(0))
    posting = {"@context": "https://schema.org", "@type": "JobPosting", "title": "Operaio",
               "url": "https://agenzia-finta.it/offerte/1"}
    browser["pages"] = {"https://agenzia-finta.it/offerte":
                        f'<html><script type="application/ld+json">{json.dumps(posting)}</script></html>'}
    src = _jsonld_source(db)
    with _no_sitemap() as client:
        jobs = fetch_source(db, src, SearchQuery(), client)
    assert [j.title for j in jobs] == ["Operaio", "Magazziniere notturno", "Grafico"]


def test_jsonld_without_structured_data_and_serve_js(db: Session, browser: dict[str, Any],
                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(jsonld, "fetch_page", _no_static)
    seen = _fake_extractor(monkeypatch)
    browser["pages"] = {"https://agenzia-finta.it/offerte": "<html><body>Resa</body></html>"}
    src = _jsonld_source(db, non_strutturata=True)
    with _no_sitemap() as client:
        jobs = fetch_source(db, src, SearchQuery(), client)
    assert seen == ["<html><body>Resa</body></html>"] and len(jobs) == 3


def test_fallback_of_an_outdated_source_with_serve_js(db: Session, source: Source,  # noqa: F811
                                                     browser: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    import searchjob.jobs.manual as manual

    monkeypatch.setattr(manual, "fetch_page", _no_static)
    seen = _fake_extractor(monkeypatch)
    browser["pages"] = {BASE + "/lavora": "<html><body>Resa</body></html>"}
    _flag(db, source, serve_js=True)
    source.status = "da_aggiornare"
    with _no_sitemap() as client:
        jobs = find_sources.fallback_fetch(db, source, SearchQuery(roles=["saldatore"]), client)
    assert seen == ["<html><body>Resa</body></html>"] and [j.title for j in jobs] == ["Saldatore"]


JS_SHELL = ('<html><head><meta charset="utf-8"><title>Lavora con noi</title></head>'
            '<body><div id="root"></div><script src="/app.js"></script></body></html>')
STATIC = ('<html><head><meta charset="utf-8"><title>Lavora con noi</title></head><body><h1>Posizioni aperte</h1>'
          + "".join(f'<a href="/lavora-con-noi/{i}">Offerta di lavoro {i}</a>' for i in range(5)) + "</body></html>")


@pytest.mark.parametrize(("page", "expected"), [(JS_SHELL, True), (STATIC, False)])
def test_found_site_remembers_serve_js(db: Session, monkeypatch: pytest.MonkeyPatch, page: str,
                                       expected: bool) -> None:
    owner = db.exec(select(User)).first()
    assert owner is not None
    profile = Profile(owner_id=owner.id, name="Trova fonti")
    db.add(profile)
    db.commit()
    monkeypatch.setattr(find_sources, "_fetch", lambda session: lambda url: page)
    src = find_sources.add_by_hand(db, profile, "https://ditta-finta.it/lavora-con-noi")
    assert src.config["classe"] == "layout" and src.config["serve_js"] is expected


def test_learning_uses_the_browser_with_the_source_limits(db: Session, browser: dict[str, Any]) -> None:
    browser["pages"] = {"https://ditta-finta.it/": "<html><body>Resa</body></html>"}
    assert _default_browser(db)("https://ditta-finta.it/") == "<html><body>Resa</body></html>"
    assert browser["rendered"] == ["https://ditta-finta.it/"]
