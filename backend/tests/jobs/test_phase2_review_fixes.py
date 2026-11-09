"""Regressioni per i problemi trovati dalla revisione finale della Fase 2."""

import json
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.core import tasks
from searchjob.jobs import dedup, discovery, learning, search
from searchjob.jobs.models import Job, JobMatch, JobPosting, SearchRun, Source
from searchjob.jobs.rules import soft_adjustment
from searchjob.jobs.scam import ANONYMOUS, scam_signals
from searchjob.jobs.sources import SearchQuery, get_adapter, jsonld
from searchjob.jobs.sources.base import RawJob
from searchjob.jobs.sources.email_alert import parse_alert
from searchjob.mail import imap
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.profiles.preferences import Preferences

PAGES = Path(__file__).parents[1] / "fixtures" / "pages"


@pytest.fixture()
def profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Rev {uuid.uuid4().hex[:6]}")
    db.add(p)
    db.commit()
    return p


def _raw(kind: str, **kw: Any) -> RawJob:
    return RawJob(source_kind=kind, fetched_at=datetime.now(UTC), **kw)


# 1 — un riavvio durante la ricerca non deve bloccarla per sempre
def test_interrupted_task_and_run_recovered(db: Session, profile: Profile) -> None:
    db.exec(delete(tasks.Task))  # type: ignore[call-overload]
    db.commit()
    stuck = tasks.submit("search.run", {"profile_id": str(profile.id)})
    with Session(db.get_bind()) as s:
        t = s.get(tasks.Task, stuck.id)
        t.status = "running"  # type: ignore[union-attr]
        s.add(t)
        s.commit()
    old = datetime.now(UTC) - timedelta(hours=2)
    db.add(SearchRun(profile_id=profile.id, status="in_corso", started_at=old))
    db.commit()
    assert tasks.recover_interrupted() == 1
    db.expire_all()
    assert db.get(tasks.Task, stuck.id).status == "queued"  # type: ignore[union-attr]
    assert search.last_run(db, profile.id).status == "errore"  # type: ignore[union-attr]


# 2 — annunci JSON-LD della stessa azienda non vanno fusi
def test_jsonld_identifier_value_and_page_url_not_identity(db: Session, profile: Profile) -> None:
    html = """<script type="application/ld+json">[
      {"@type":"JobPosting","title":"Magazziniere","identifier":{"@type":"PropertyValue","name":"Acme Srl","value":"1"},
       "hiringOrganization":{"name":"Acme Srl"}},
      {"@type":"JobPosting","title":"Contabile","identifier":{"@type":"PropertyValue","name":"Acme Srl","value":"2"},
       "hiringOrganization":{"name":"Acme Srl"}},
      {"@type":"JobPosting","title":"Saldatore","hiringOrganization":{"name":"Acme Srl"}}]</script>"""
    jobs = jsonld.extract_jobpostings(html, "https://acme.it/lavora")
    assert [j.external_id for j in jobs] == ["jsonld:acme.it:1", "jsonld:acme.it:2", None]
    assert all(j.url is None and j.apply_url == "https://acme.it/lavora" for j in jobs)
    new, merged = dedup.upsert_jobs(db, profile, jobs)
    assert len(new) == 3 and merged == 0


def test_missing_native_ids_are_none() -> None:
    from searchjob.jobs.sources import adzuna, jooble

    now = datetime.now(UTC)
    assert adzuna._job({"title": "x"}, now).external_id is None
    assert jooble._job({"title": "x"}, now).external_id is None


# 3 — la deduplica non ricalcola il SimHash per ogni coppia
def test_dedup_simhash_computed_once_per_posting(db: Session, profile: Profile,
                                                monkeypatch: pytest.MonkeyPatch) -> None:
    text = " ".join(f"parola{i}" for i in range(80))
    dedup.upsert_jobs(db, profile, [_raw("x", title=f"T{i}", company=f"C{i}", description=f"{text} {i}")
                                    for i in range(15)])
    calls = {"n": 0}
    real = dedup.simhash

    def counting(t: str | None) -> int:
        calls["n"] += 1
        return real(t)

    monkeypatch.setattr(dedup, "simhash", counting)
    dedup.upsert_jobs(db, profile, [_raw("x", title=f"N{i}", company=f"D{i}", description=f"{text} n{i}")
                                    for i in range(5)])
    assert calls["n"] <= 10


# 4 — IMAP con timeout e dai messaggi più recenti
def test_imap_timeout_and_newest_first(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    class Box:
        def __init__(self, host: str, port: int, timeout: float | None = None) -> None:
            seen["timeout"] = timeout
            self.folder = type("F", (), {"set": lambda *a, **k: None})()

        def login(self, *a: Any, **k: Any) -> Box:
            return self

        def __enter__(self) -> Box:
            return self

        def __exit__(self, *a: object) -> None:
            return None

        def fetch(self, *a: Any, **kw: Any) -> list[Any]:
            seen.update(kw)
            return []

    monkeypatch.setattr(imap, "MailBox", Box)
    account = type("A", (), {"imap_host": None, "smtp_host": "smtp.office365.com", "imap_port": 993,
                             "username": None, "address": "a@b.it"})()
    imap.fetch_alert_messages(account, "x", "Annunci", datetime.now(UTC).date())
    assert seen["timeout"] and seen["reverse"] is True and seen["mark_seen"] is False
    assert imap.imap_host(account) == "outlook.office365.com"


# 5 — nessuna richiesta automatica ai portali che vietano la lettura
def test_link_check_skips_never_read_portals(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[str] = []
    monkeypatch.setattr(search, "link_dead", lambda url, client=None: asked.append(url) or False)
    for url in ("https://www.linkedin.com/jobs/view/1/", "https://it.indeed.com/viewjob?jk=1",
                "http://192.168.1.5/x", "https://agenzia.it/offerta/1"):
        search._should_check_link(url) and search.link_dead(url)
    assert asked == ["https://agenzia.it/offerta/1"]


# 6 — gli ID nella query non vanno persi
def test_alert_links_keep_id_query() -> None:
    html = ('<a href="https://siisl.lavoro.gov.it/siisl/offerta?id=123456&utm_source=mail">Magazziniere</a>'
            '<a href="https://siisl.lavoro.gov.it/siisl/offerta?id=654321&utm_source=mail">Carrellista</a>')
    msg = imap.AlertMessage(sender="SIISL <noreply@lavoro.gov.it>", subject="Offerte", html=html, text="", date=None)
    jobs = parse_alert(msg)
    assert [j.url for j in jobs] == ["https://siisl.lavoro.gov.it/siisl/offerta?id=123456",
                                     "https://siisl.lavoro.gov.it/siisl/offerta?id=654321"]


# 7 — l'apprendimento confronta stipendi nella stessa unità
def test_learning_salary_units(db: Session, profile: Profile) -> None:
    profile.preferences = {"salary_unit": "netto_mese"}
    db.add(profile)
    db.commit()
    for _ in range(3):
        job = Job(profile_id=profile.id, data=JobPosting(title="Impiegato", company="X", salary_max=30000,
                                                         salary_unit="ral").model_dump())
        db.add(job)
        db.commit()
        match = JobMatch(job_id=job.id, profile_id=profile.id)
        db.add(match)
        db.commit()
        learning.record_discard(db, match, "stipendio", None)
    adj = learning.learned_adjustments(profile)
    assert learning.apply_learned(JobPosting(title="A", salary_max=1900, salary_unit="netto_mese"), adj, None) == 0
    assert learning.apply_learned(JobPosting(title="A", salary_max=1500, salary_unit="netto_mese"), adj, None) < 0
    [tip] = [s for s in learning.preference_suggestions(profile) if s.kind == "stipendio"]
    assert 1600 <= tip.change["salary_min"] <= 1700


# 8 — stipendi in unità diverse non vengono confrontati
def test_soft_adjustment_ignores_unknown_salary_units() -> None:
    prefs = Preferences(salary_min=1200)
    assert soft_adjustment(JobPosting(salary_max=12, salary_unit="ora"), prefs, None) == 0
    assert soft_adjustment(JobPosting(salary_max=1000, salary_unit="netto_mese"), prefs, None) < 0


# 9 — gli annunci dei siti aziendali non sono «anonimi»
@respx.mock
def test_ats_company_filled_and_fallback_not_anonymous() -> None:
    respx.get("https://boards-api.greenhouse.io/v1/boards/acmefinta/jobs").mock(return_value=httpx.Response(
        200, json={"jobs": [{"id": 1, "title": "Magazziniere", "absolute_url": "https://x/1"}]}))
    source = Source(profile_id=uuid.uuid4(), kind="ats", name="Acme Finta",
                    config={"url": "https://boards.greenhouse.io/acmefinta"})
    [job] = get_adapter("ats").fetch(source, SearchQuery(), client=httpx.Client())
    assert job.company == "Acme Finta"
    fallback = parse_alert(imap.AlertMessage(sender="LinkedIn Job Alerts <jobs@linkedin.com>", subject="Nuove offerte",
                                             html='<a href="https://www.linkedin.com/x">x</a>', text="", date=None))
    assert fallback[0].company is None
    assert ANONYMOUS not in scam_signals(JobPosting(title="Nuove offerte"), "Nuove offerte")
    assert ANONYMOUS in scam_signals(JobPosting(title="Magazziniere", description="Cerchiamo magazziniere"), "x")


# 10 — la scoperta propone solo pagine con annunci leggibili (prova di estrazione)
def test_discovery_requires_trial_extraction(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(0))
    sitemap = ('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
               '<url><loc>https://negozio.it/offerte-volantino</loc></url></urlset>')
    routes = {"https://negozio.it/": "<html><p>Benvenuti</p></html>", "https://negozio.it/sitemap.xml": sitemap,
              "https://negozio.it/offerte-volantino": "<html><p>Sconti</p></html>"}
    client = httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, text=routes[str(r.url)]) if str(r.url) in routes else httpx.Response(404)))
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    db.commit()
    from tests.fakes.fake_provider import FakeProvider
    fake = FakeProvider([json.dumps({"is_job_listing": True, "company": "Negozio", "reason": "offerte"})])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    found = discovery.classify_url("https://negozio.it/", client, session=db, profile=profile)
    assert found is not None and found.config.get("non_strutturata") is True  # solo il Cacciatore l'ha approvata
    source = Source(profile_id=profile.id, kind="jsonld", config=found.config)
    with pytest.raises(runner.AllModelsFailed):  # ora la pagina si legge con l'Estrattore AI (qui senza risposte)
        get_adapter("jsonld").fetch(source, SearchQuery(), client=client)


# 11 — la fonte JSON-LD legge sempre l'URL configurato e solo il suo percorso della sitemap
def test_jsonld_source_reads_configured_url_and_prefix(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(0))
    sitemap = ('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
               '<url><loc>https://acme.it/blog/lavoro-agile</loc></url>'
               '<url><loc>https://acme.it/lavora-con-noi/operaio</loc></url></urlset>')
    page = (PAGES / "annuncio_jsonld.html").read_text()
    seen: list[str] = []

    def handler(r: httpx.Request) -> httpx.Response:
        seen.append(str(r.url))
        if str(r.url).endswith("sitemap.xml"):
            return httpx.Response(200, text=sitemap)
        return httpx.Response(200, text=page) if "lavora-con-noi" in str(r.url) else httpx.Response(404)

    source = Source(profile_id=uuid.uuid4(), kind="jsonld", config={"url": "https://acme.it/lavora-con-noi"})
    jobs = get_adapter("jsonld").fetch(source, SearchQuery(), client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert "https://acme.it/lavora-con-noi" in seen and "https://acme.it/blog/lavoro-agile" not in seen
    assert len(jobs) == 2


# 12 — InRecruiting rispetta robots.txt
@respx.mock
def test_inrecruiting_respects_robots(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(0))
    respx.get("https://acmefinta.intervieweb.it/robots.txt").mock(
        return_value=httpx.Response(200, text="User-agent: *\nDisallow: /"))
    source = Source(profile_id=uuid.uuid4(), kind="ats", config={"url": "https://acmefinta.intervieweb.it/it/career"})
    with pytest.raises(RuntimeError, match="inrecruiting"):
        get_adapter("ats").fetch(source, SearchQuery(), client=httpx.Client())


# Privacy — un proxy cloud su localhost non salta la pseudonimizzazione
def test_local_only_for_local_providers() -> None:
    proxy = ProviderConnection(kind="api", provider="openai", label="proxy", base_url="http://localhost:4000/v1")
    assert runner.is_local(proxy) is False
    assert runner.is_local(ProviderConnection(kind="locale", provider="ollama", label="x")) is True
