"""I lettori tengono i dati grezzi delle pagine rese e dicono con che cosa hanno letto ogni annuncio («Letto con»,
spec js-formati §6). Browser finto, dati finti."""

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlmodel import Session, select

from searchjob.jobs import find_sources, rawdata
from searchjob.jobs.dedup import upsert_jobs
from searchjob.jobs.models import Job, Source
from searchjob.jobs.sources import SearchQuery, fetch_source, jsonld, recipe_page
from searchjob.profiles.models import Profile
from tests.jobs.test_recipe import BASE, QUERY, _site, no_ai, source  # noqa: F401  (fixture condivise)
from tests.jobs.test_render_readers import (  # noqa: F401  (fixture condivise)
    _fake_extractor,
    _flag,
    _jsonld_source,
    _no_sitemap,
    _no_static,
    browser,
)


@pytest.fixture()
def raw_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(rawdata, "RAW_DIR", tmp_path / "grezzi")
    return tmp_path / "grezzi"


def _pages(src: Source) -> list[str]:
    data = rawdata.read(src.id)
    assert data is not None
    return [p["url"] for p in json.loads(data)["pages"]]


def test_serve_js_recipe_keeps_raw_data_and_says_how(db: Session, source: Source, no_ai: list[str],  # noqa: F811
                                                     browser: dict[str, Any], raw_dir: Path,  # noqa: F811
                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(recipe_page, "fetch_page", _no_static)
    browser["pages"] = _site()
    _flag(db, source, serve_js=True)
    with httpx.Client() as client:
        jobs = fetch_source(db, source, QUERY, client)
    assert _pages(source) == browser["rendered"]  # tutte le pagine rese di questo giro, nell'ordine
    assert [j.read_with for j in jobs] == ["browser"] * 5 + ["json"]
    with httpx.Client() as client:  # giro dopo: resta solo quello nuovo
        fetch_source(db, source, QUERY, client)
    assert len(_pages(source)) == len(browser["rendered"]) // 2


def test_recipe_writes_once_outside_the_session(db: Session, source: Source, no_ai: list[str],  # noqa: F811
                                                browser: dict[str, Any], raw_dir: Path,  # noqa: F811
                                                monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(recipe_page, "fetch_page", _no_static)
    browser["pages"] = _site()
    _flag(db, source, serve_js=True)
    opened: list[int] = []

    class Tracked(Session):  # sessioni dell'adattatore aperte in questo momento
        def __enter__(self) -> Tracked:
            opened.append(1)
            return super().__enter__()

        def __exit__(self, *args: Any) -> None:
            opened.pop()
            super().__exit__(*args)

    monkeypatch.setattr(recipe_page, "Session", Tracked)
    open_at_write: list[int] = []
    real = rawdata._write
    monkeypatch.setattr(rawdata, "_write", lambda sid, data: open_at_write.append(len(opened)) or real(sid, data))
    with httpx.Client() as client:
        fetch_source(db, source, QUERY, client)
    assert open_at_write == [0]  # una scrittura per giro, con la sessione dell'adattatore già chiusa
    assert len(_pages(source)) == len(browser["rendered"])


def test_static_recipe_reads_the_page_without_raw_data(db: Session, source: Source, no_ai: list[str],  # noqa: F811
                                                       browser: dict[str, Any], raw_dir: Path,  # noqa: F811
                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    pages = _site()
    monkeypatch.setattr(recipe_page, "fetch_page", lambda url, client, robots=None, **kw: pages.get(url, ""))
    with httpx.Client() as client:
        jobs = fetch_source(db, source, QUERY, client)
    assert {j.read_with for j in jobs} == {"pagina"} and rawdata.info(source.id) is None


def test_local_model_reading_says_how(db: Session, source: Source, browser: dict[str, Any],  # noqa: F811
                                      raw_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(recipe_page, "fetch_page", _no_static)
    _fake_extractor(monkeypatch)
    browser["pages"] = {BASE + "/lavora": "<html><body>Pagina resa</body></html>"}
    _flag(db, source, serve_js=True, **{recipe_page.LOCAL_READING: True})
    with httpx.Client() as client:
        jobs = fetch_source(db, source, SearchQuery(), client)
    assert [j.read_with for j in jobs] == ["browser", "json", "json"] and _pages(source) == [BASE + "/lavora"]


def test_jsonld_says_how_and_keeps_raw_data(db: Session, browser: dict[str, Any], raw_dir: Path,  # noqa: F811
                                            monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(jsonld, "fetch_page", _no_static)
    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(0))
    posting = {"@context": "https://schema.org", "@type": "JobPosting", "title": "Operaio",
               "url": "https://agenzia-finta.it/offerte/1"}
    page = f'<html><script type="application/ld+json">{json.dumps(posting)}</script></html>'
    browser["pages"] = {"https://agenzia-finta.it/offerte": page}
    src = _jsonld_source(db)
    with _no_sitemap() as client:
        jobs = fetch_source(db, src, SearchQuery(), client)
    assert [j.read_with for j in jobs] == ["browser", "json", "json"]
    assert _pages(src) == ["https://agenzia-finta.it/offerte"]
    src.config = {**src.config, "serve_js": False}
    monkeypatch.setattr(jsonld, "fetch_page", lambda url, client, robots=None, **kw: page)
    with _no_sitemap() as client:
        assert [j.read_with for j in fetch_source(db, src, SearchQuery(), client)] == ["pagina"]


def test_jsonld_with_ai_says_how(db: Session, browser: dict[str, Any], raw_dir: Path,  # noqa: F811
                                 monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(jsonld, "fetch_page", _no_static)
    _fake_extractor(monkeypatch)
    src = _jsonld_source(db, non_strutturata=True)
    with _no_sitemap() as client:
        jobs = fetch_source(db, src, SearchQuery(), client)
    assert [j.read_with for j in jobs] == ["browser", "json", "json"] and rawdata.info(src.id) is not None


@pytest.mark.parametrize("serve_js", [True, False])
def test_fallback_of_an_outdated_source_says_how(db: Session, source: Source, browser: dict[str, Any],  # noqa: F811
                                                 raw_dir: Path, monkeypatch: pytest.MonkeyPatch,
                                                 serve_js: bool) -> None:
    import searchjob.jobs.manual as manual

    monkeypatch.setattr(manual, "fetch_page", lambda url, client=None, robots=None, **kw: "<html>Statica</html>")
    _fake_extractor(monkeypatch)
    browser["pages"] = {BASE + "/lavora": "<html><body>Resa</body></html>"}
    _flag(db, source, serve_js=serve_js)
    source.status = "da_aggiornare"  # ripiego con l'Estrattore: anche qui dati grezzi e «Letto con»
    with _no_sitemap() as client:
        jobs = find_sources.fallback_fetch(db, source, SearchQuery(), client)
    if serve_js:
        assert [j.read_with for j in jobs] == ["browser", "json", "json"] and _pages(source) == [BASE + "/lavora"]
    else:
        assert [j.read_with for j in jobs] == ["pagina"] and rawdata.info(source.id) is None


def test_read_with_is_saved_in_the_job(db: Session, source: Source, no_ai: list[str],  # noqa: F811
                                       browser: dict[str, Any], raw_dir: Path,  # noqa: F811
                                       monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(recipe_page, "fetch_page", _no_static)
    browser["pages"] = _site()
    _flag(db, source, serve_js=True)
    with httpx.Client() as client:
        jobs = fetch_source(db, source, QUERY, client)
    profile = db.get(Profile, source.profile_id)
    upsert_jobs(db, profile, jobs, source.id)
    saved = db.exec(select(Job).where(Job.source_id == source.id)).all()
    assert {j.data["title"]: j.data["read_with"] for j in saved}["Magazziniere notturno"] == "json"
