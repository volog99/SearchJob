import uuid
from pathlib import Path

import httpx
import pytest
from sqlmodel import Session, select

from searchjob.jobs.models import Job, Source
from searchjob.jobs.sources import SearchQuery, get_adapter, gu_concorsi, inpa, jsonld
from searchjob.models import User
from searchjob.profiles.models import Profile

FIX = Path(__file__).parents[1] / "fixtures" / "concorsi"
SITEMAP = (FIX / "inpa_sitemap.xml").read_text(encoding="utf-8")
BANDO = (FIX / "inpa_bando.html").read_text(encoding="utf-8")
FEED = (FIX / "gu_s4.xml").read_text(encoding="utf-8")
IDS = ["e39349fbdd9b4ea4b335c532c43f4a0c", "b69fdb01d9ce42c894f328bae40c53f4", "1adb2e7bc9b24a90803efde195f1b893"]


def _bando_url(cid: str) -> str:
    return f"https://inpa.gov.it/bandi-e-avvisi/dettaglio-bando-avviso/?concorso_id={cid}"


@pytest.fixture(autouse=True)
def _fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(0))
    monkeypatch.setattr(gu_concorsi, "_sleep", lambda s: None)


def _client(routes: dict[str, httpx.Response], asked: list[str] | None = None) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if asked is not None:
            asked.append(url)
        return routes.get(url, httpx.Response(404))

    return httpx.Client(transport=httpx.MockTransport(handler))


def _inpa_routes(**over: httpx.Response) -> dict[str, httpx.Response]:
    routes = {inpa.SITEMAP: httpx.Response(200, text=SITEMAP)}
    routes |= {_bando_url(c): httpx.Response(200, text=BANDO) for c in IDS}
    return routes | over


def _source(**config: object) -> Source:
    return Source(profile_id=uuid.uuid4(), kind="inpa", name="inPA", config=dict(config))


def test_inpa_reads_new_ids_with_labels() -> None:
    source = _source(visti=[IDS[0]])
    asked: list[str] = []
    with _client(_inpa_routes(), asked) as client:
        jobs = get_adapter("inpa").fetch(source, SearchQuery(), client=client)
    assert _bando_url(IDS[0]) not in asked  # già visto
    assert len(jobs) == 2
    job = jobs[0]
    assert job.company == "Comune di Citta’ di Castello" and job.location == "Umbria"
    assert job.posted_at == "2026-11-09" and job.expires_at == "2026-11-30"
    assert job.title and job.title.startswith("AVVISO PUBBLICO")
    assert job.raw["posti"] == "1"
    assert any("Titolo di studio" in r and "da verificare" in r for r in job.requirements)
    assert set(source.config["visti"]) == set(IDS)


def test_inpa_detail_not_readable() -> None:
    source = _source(visti=IDS[:2])
    routes = _inpa_routes(**{_bando_url(IDS[2]): httpx.Response(500)})
    with _client(routes) as client:
        [job] = get_adapter("inpa").fetch(source, SearchQuery(), client=client)
    assert job.url == _bando_url(IDS[2]) and "dettagli sul sito inPA" in (job.description or "")


@pytest.mark.usefixtures("robots_on")
def test_inpa_pdf_never_read_because_robots_forbids() -> None:
    asked: list[str] = []
    robots = {"https://portale.inpa.gov.it/robots.txt": httpx.Response(200, text="User-agent: *\nDisallow: /")}
    with _client(_inpa_routes(**robots), asked) as client:
        get_adapter("inpa").fetch(_source(visti=IDS[1:]), SearchQuery(), client=client)
    assert not any("/api/media/" in u for u in asked)


def test_gu_feed_with_retry() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url) == gu_concorsi.FEED:
            calls["n"] += 1
            if calls["n"] == 1:
                raise httpx.RemoteProtocolError("connessione chiusa")
            return httpx.Response(200, text=FEED)
        return httpx.Response(404)

    source = Source(profile_id=uuid.uuid4(), kind="gu_concorsi", name="Gazzetta Ufficiale")
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        jobs = get_adapter("gu_concorsi").fetch(source, SearchQuery(), client=client)
    assert calls["n"] == 2 and len(jobs) == 3
    first = jobs[0]
    assert first.company == "MINISTERO DELLA SALUTE" and first.expires_at == "2026-12-06"
    assert first.url == "https://www.gazzettaufficiale.it/eli/id/2026/11/06/26E05994/S4"
    assert "direzione scientifica" in (first.description or "")


def test_gu_dedup_with_inpa(db: Session) -> None:
    owner = db.exec(select(User)).first()
    assert owner is not None
    profile = Profile(owner_id=owner.id, name=f"Concorsi {uuid.uuid4().hex[:12]}")
    db.add(profile)
    db.commit()
    db.add(Job(profile_id=profile.id, source="inpa",
               data={"title": "Dirigente", "company": "Ministero della Salute", "expires_at": "2026-12-06"}))
    db.commit()
    source = Source(profile_id=profile.id, kind="gu_concorsi", name="Gazzetta Ufficiale")
    with _client({gu_concorsi.FEED: httpx.Response(200, text=FEED)}) as client:
        jobs = get_adapter("gu_concorsi").fetch(source, SearchQuery(), client=client)
    assert [j.company for j in jobs] == [
        "CONSIGLIO NAZIONALE DELLE RICERCHE - ISTITUTO DI CHIMICA DELLA MATERIA CONDENSATA E DI TECNOLOGIE PER "
        "L'ENERGIA DI PADOVA", "CONSIGLIO NAZIONALE DELLE RICERCHE - ISTITUTO DI CRISTALLOGRAFIA DI BARI"]


def test_inpa_backlog_read_in_later_runs_and_archive_skipped() -> None:
    from datetime import date, timedelta

    def entry(i: int, day: date) -> str:
        return (f"<url><loc>https://www.inpa.gov.it/bandi-e-avvisi/dettaglio-bando-avviso/?concorso_id=id{i}</loc>"
                f"<lastmod>{day.isoformat()}</lastmod></url>")

    today = date(2026, 11, 9)
    recent = [entry(i, today - timedelta(days=i % 5)) for i in range(150)]  # ~105 bandi al giorno
    archive = [entry(1000 + i, today - timedelta(days=60)) for i in range(50)]
    sitemap = "<urlset>" + "".join(recent + archive) + "</urlset>"
    first = inpa._new_ids(sitemap, {"vecchio"})
    second = inpa._new_ids(sitemap, {"vecchio", *(cid for _, cid in first)})
    assert len(first) + len(second) == 150  # gli arretrati arrivano al giro dopo
    assert not [cid for _, cid in first + second if cid.startswith("id1")  and len(cid) == 6]  # archivio mai letto


def test_inpa_sitemap_read_past_500k_chars() -> None:
    """B13: la sitemap si legge per intero (resta il tetto di 10 MB): i bandi oltre il vecchio taglio ci sono."""
    big = SITEMAP.replace("<url>", "<!--" + "x" * 600_000 + "--><url>", 1)
    with _client(_inpa_routes(**{inpa.SITEMAP: httpx.Response(200, text=big)})) as client:
        jobs = get_adapter("inpa").fetch(_source(visti=[IDS[0]]), SearchQuery(), client=client)
    assert len(jobs) == 2
