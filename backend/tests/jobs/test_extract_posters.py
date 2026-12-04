"""Locandine (spec JS e formati §5): pagina d'annuncio con poco testo → le immagini grandi (al massimo 3) si leggono
con l'OCR o con l'AI sul PC; il testo va all'Estrattore ripulito, e un titolo letto solo nella locandina vale."""

import io
import json

import httpx
import pytest
from PIL import Image
from sqlmodel import Session

from searchjob.ai import runner
from searchjob.documents import ocr
from searchjob.jobs import manual
from searchjob.jobs.limits import Limits
from searchjob.jobs.models import Source
from searchjob.jobs.sources import extract_ai
from searchjob.jobs.sources.extract_ai import extract_postings, poster_urls
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider
from tests.jobs.test_extract_ai import URL, profile  # noqa: F401  (fixture condivisa)

PAGE = '<html><body><h1>Lavora con noi</h1><img src="/locandina.png" alt="offerta"></body></html>'
ANSWER = {"postings": [{"title": "Pizzaiolo", "company": None, "location": "Lecco", "description": None,
                        "url": None, "apply_email": "lavoro@pizzeria-finta.it"}]}


def _png(size: tuple[int, int]) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, "white").save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture()
def served(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    asked: list[str] = []

    def fake_fetch(url: str, *args: object, **kwargs: object) -> httpx.Response:
        asked.append(url)
        body = _png((40, 40)) if "icona" in url else _png((900, 1200))
        return httpx.Response(200, content=body, headers={"content-type": "image/png"},
                              request=httpx.Request("GET", url))

    monkeypatch.setattr(manual, "fetch_response", fake_fetch)
    monkeypatch.setattr(ocr, "ocr_best", lambda image, psm=3: (
        "Cercasi Pizzaiolo a Lecco. Referente: Mario Rossi, lavoro@pizzeria-finta.it", 90.0))
    return asked


def test_poster_text_reaches_the_extractor_clean(db: Session, profile: Profile,  # noqa: F811
                                                 served: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeProvider([json.dumps(ANSWER)])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    jobs = extract_postings(db, profile.id, PAGE, URL)
    assert served == ["https://agenzia-finta.it/locandina.png"]
    assert [j.title for j in jobs] == ["Pizzaiolo"] and jobs[0].apply_email == "lavoro@pizzeria-finta.it"
    sent = json.loads(fake.calls[0]["messages"][0]["content"])["testo"]
    assert "Cercasi Pizzaiolo a Lecco" in sent and "Mario Rossi" not in sent


def test_posters_follow_the_source_limits(db: Session, profile: Profile,  # noqa: F811
                                          served: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[tuple] = []
    original = manual.fetch_response

    def spy(url: str, client: object = None, robots: object = None, **kwargs: object) -> httpx.Response:
        seen.append((client, robots, kwargs))
        return original(url)

    monkeypatch.setattr(manual, "fetch_response", spy)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: FakeProvider([json.dumps(ANSWER)]))
    lim, cache, client = Limits(respect_robots=False), {"x": 1}, httpx.Client()
    extract_postings(db, profile.id, PAGE, URL, client=client, robots=cache, lim=lim, deadline=123.0)
    assert seen == [(client, cache, {"respect_robots": False, "lim": lim, "deadline": 123.0})]


def test_rich_page_does_not_fetch_images(db: Session, profile: Profile,  # noqa: F811
                                         served: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner, "provider_factory", lambda conn: FakeProvider([json.dumps({"postings": []})]))
    rich = PAGE.replace("Lavora con noi", "Lavora con noi " + "testo dell'annuncio " * 40)
    assert extract_postings(db, profile.id, rich, URL) == [] and served == []


def test_small_images_and_failures_are_skipped(db: Session, profile: Profile,  # noqa: F811
                                               served: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    page = '<img src="/icona.png"><img src="https://altro.it/rotta.png">'
    original = manual.fetch_response

    def broken(url: str, *args: object, **kwargs: object) -> httpx.Response:
        if "rotta" in url:
            raise httpx.ConnectError("giù")
        return original(url, *args, **kwargs)

    monkeypatch.setattr(manual, "fetch_response", broken)
    assert extract_ai._poster_text(db, profile.id, page, URL) == ""
    assert served == ["https://agenzia-finta.it/icona.png"]


def test_poster_urls_picks_up_to_three_large_images() -> None:
    page = ('<img src="logo.svg"><img src="data:image/png;base64,AA"><img src="/a.jpg" width="64" height="64">'
            '<img data-src="/b.jpg" src="/placeholder.gif"><img src="/b.jpg"><img src="c.png" width="800">'
            '<img src="//cdn.x.it/d.webp"><img src="/e.jpg">')
    assert poster_urls(page, "https://ente.it/bandi/") == [
        "https://ente.it/b.jpg", "https://ente.it/bandi/c.png", "https://cdn.x.it/d.webp"]
    assert extract_ai.MAX_POSTERS == 3


# --- locandine di una pagina uguale al giro prima (seguito di J3, fatto in J2) ------------------------------------

def _source(db: Session, profile: Profile) -> Source:  # noqa: F811
    src = Source(profile_id=profile.id, kind="jsonld", name="Agenzia Finta", config={"url": URL})
    db.add(src)
    db.commit()
    return src


def test_unchanged_page_does_not_read_its_posters_again(db: Session, profile: Profile,  # noqa: F811
                                                        served: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeProvider([json.dumps(ANSWER)] * 4)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    src = _source(db, profile)
    assert [j.title for j in extract_ai.source_postings(db, src, PAGE, URL, ["pizzaiolo"])] == ["Pizzaiolo"]
    assert len(served) == 1 and db.get(Source, src.id).config[extract_ai.POSTER_DIGEST]  # type: ignore[union-attr]
    extract_ai.source_postings(db, src, PAGE, URL, ["pizzaiolo"])  # pagina uguale: la locandina non si rilegge
    assert len(served) == 1
    sent = json.loads(fake.calls[1]["messages"][0]["content"])["testo"]
    assert "Cercasi Pizzaiolo" not in sent
    extract_ai.source_postings(db, src, PAGE, URL, ["cuoco"])  # mansioni cambiate: si rilegge
    changed = PAGE.replace("Lavora con noi", "Lavora con noi: nuove offerte")
    extract_ai.source_postings(db, src, changed, URL, ["cuoco"])  # pagina cambiata: si rilegge
    assert len(served) == 3


def test_poster_that_failed_is_read_again_next_time(db: Session, profile: Profile,  # noqa: F811
                                                    served: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner, "provider_factory", lambda conn: FakeProvider([json.dumps(ANSWER)] * 2))
    original, calls = manual.fetch_response, []

    def down_once(url: str, *args: object, **kwargs: object) -> httpx.Response:
        calls.append(url)
        if len(calls) == 1:
            raise httpx.ConnectError("giù")
        return original(url, *args, **kwargs)

    monkeypatch.setattr(manual, "fetch_response", down_once)
    src = _source(db, profile)
    extract_ai.source_postings(db, src, PAGE, URL, [])
    assert extract_ai.POSTER_DIGEST not in db.get(Source, src.id).config  # type: ignore[union-attr]
    extract_ai.source_postings(db, src, PAGE, URL, [])
    assert len(calls) == 2 and db.get(Source, src.id).config[extract_ai.POSTER_DIGEST]  # type: ignore[union-attr]
