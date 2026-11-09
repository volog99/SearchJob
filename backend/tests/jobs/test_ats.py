import json
import uuid
from pathlib import Path

import httpx
import respx
from sqlmodel import Session, select

from searchjob.jobs.models import Source
from searchjob.jobs.sources import SearchQuery, fetch_source, get_adapter
from searchjob.jobs.sources.ats.detect import detect_ats
from searchjob.models import User
from searchjob.profiles.models import Profile

FIX = Path(__file__).parents[1] / "fixtures" / "ats"
ALL = SearchQuery()


def _json(name: str) -> object:
    return json.loads((FIX / name).read_text())


def _fetch(url: str, query: SearchQuery = ALL) -> list:  # type: ignore[type-arg]
    source = Source(profile_id=uuid.uuid4(), kind="ats", config={"url": url})
    return get_adapter("ats").fetch(source, query, client=httpx.Client())


def test_detect_each_vendor() -> None:
    assert detect_ats("https://job-boards.eu.greenhouse.io/acmefinta?gh_src=1") == ("greenhouse", "acmefinta")
    assert detect_ats("https://boards.greenhouse.io/acmefinta/jobs/101") == ("greenhouse", "acmefinta")
    assert detect_ats("https://jobs.lever.co/acmefinta/aaa-111") == ("lever", "acmefinta")
    assert detect_ats("https://jobs.eu.lever.co/acmefinta") == ("lever", "eu:acmefinta")
    assert detect_ats("https://acme.wd3.myworkdayjobs.com/it-IT/Careers") == ("workday", "acme.wd3/Careers")
    assert detect_ats("https://careers.smartrecruiters.com/AcmeFinta") == ("smartrecruiters", "AcmeFinta")
    assert detect_ats("https://acmefinta.jobs.personio.de/job/9001") == ("personio", "acmefinta.jobs.personio.de")
    assert detect_ats("https://acmefinta.intervieweb.it/it/career") == ("inrecruiting", "acmefinta")
    assert detect_ats("https://www.intervieweb.it/") is None
    assert detect_ats("https://www.esempio.it/lavora-con-noi") is None and detect_ats("") is None


@respx.mock
def test_greenhouse_maps_postings() -> None:
    respx.get("https://boards-api.greenhouse.io/v1/boards/acmefinta/jobs").mock(
        return_value=httpx.Response(200, json=_json("greenhouse.json")))
    job = _fetch("https://boards.greenhouse.io/acmefinta")[0]
    assert (job.title, job.location, job.description) == ("Magazziniere", "Bergamo, Italia", "Gestione magazzino")
    assert job.url == job.apply_url == "https://job-boards.greenhouse.io/acmefinta/jobs/101"
    assert job.apply_channel == "form" and job.external_id == "greenhouse:acmefinta:101"
    assert job.posted_at == "2026-11-01T09:00:00-04:00" and job.source_kind == "ats"


@respx.mock
def test_lever_maps_postings() -> None:
    respx.get("https://api.lever.co/v0/postings/acmefinta").mock(
        return_value=httpx.Response(200, json=_json("lever.json")))
    [job] = _fetch("https://jobs.lever.co/acmefinta")
    assert (job.title, job.location, job.contract) == ("Addetto magazzino", "Brescia, Bergamo", "Full-time")
    assert job.apply_url == "https://jobs.lever.co/acmefinta/aaa-111/apply" and job.description == "Movimentazione merci."
    assert job.posted_at and job.posted_at.startswith("2026-")


@respx.mock
def test_workday_maps_postings() -> None:
    route = respx.post("https://acme.wd3.myworkdayjobs.com/wday/cxs/acme/Careers/jobs").mock(
        return_value=httpx.Response(200, json=_json("workday.json")))
    [job] = _fetch("https://acme.wd3.myworkdayjobs.com/it-IT/Careers", SearchQuery(roles=["magazziniere"]))
    assert json.loads(route.calls[0].request.content)["searchText"] == "magazziniere"
    assert job.title == "Operatore di magazzino" and job.location == "Bergamo"
    assert job.url == "https://acme.wd3.myworkdayjobs.com/Careers/job/Bergamo/Operatore-di-magazzino_R-555"


@respx.mock
def test_smartrecruiters_maps_postings() -> None:
    respx.get("https://api.smartrecruiters.com/v1/companies/AcmeFinta/postings").mock(
        return_value=httpx.Response(200, json=_json("smartrecruiters.json")))
    [job] = _fetch("https://careers.smartrecruiters.com/AcmeFinta")
    assert (job.title, job.company, job.location) == ("Carrellista", "Acme Finta", "Stezzano, Lombardia")
    assert job.url == "https://jobs.smartrecruiters.com/AcmeFinta/743999912345678"


@respx.mock
def test_personio_maps_postings() -> None:
    respx.get("https://acmefinta.jobs.personio.de/xml").mock(
        return_value=httpx.Response(200, text=(FIX / "personio.xml").read_text()))
    [job] = _fetch("https://acmefinta.jobs.personio.de/")
    assert (job.title, job.company, job.location) == ("Magazziniere notturno", "Acme Finta Srl", "Milano")
    assert job.contract == "permanent, full-time" and job.description == "Compiti: Ricevimento merci"
    assert job.url == "https://acmefinta.jobs.personio.de/job/9001"


@respx.mock
def test_inrecruiting_maps_postings(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from searchjob.jobs.sources import jsonld

    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(0))
    respx.get("https://acmefinta.intervieweb.it/robots.txt").mock(return_value=httpx.Response(404))
    respx.get("https://acmefinta.intervieweb.it/it/career").mock(
        return_value=httpx.Response(200, text=(FIX / "inrecruiting.html").read_text()))
    jobs = _fetch("https://acmefinta.intervieweb.it/it/career")
    assert [(j.title, j.location) for j in jobs] == [("Magazziniere & carrellista", "Treviglio (BG)"),
                                                     ("Impiegata contabile", None)]
    assert jobs[0].url == "https://acmefinta.intervieweb.it/jobs/magazziniere-carrellista-4242/it/"
    assert jobs[0].external_id == "inrecruiting:acmefinta:4242"


@respx.mock
def test_filter_by_query_roles_locally() -> None:
    respx.get("https://boards-api.greenhouse.io/v1/boards/acmefinta/jobs").mock(
        return_value=httpx.Response(200, json=_json("greenhouse.json")))
    jobs = _fetch("https://boards.greenhouse.io/acmefinta", SearchQuery(roles=["Magazziniere"]))
    assert [j.title for j in jobs] == ["Magazziniere"]
    assert len(_fetch("https://boards.greenhouse.io/acmefinta", SearchQuery(roles=[]))) == 2


@respx.mock
def test_vendor_http_error_sets_source_error(db: Session) -> None:
    respx.get("https://api.lever.co/v0/postings/acmefinta").mock(return_value=httpx.Response(500))
    owner = db.exec(select(User)).first()
    assert owner is not None
    profile = Profile(owner_id=owner.id, name="Ats")
    db.add(profile)
    db.commit()
    source = Source(profile_id=profile.id, kind="ats", config={"url": "https://jobs.lever.co/acmefinta"})
    assert fetch_source(db, source, ALL, httpx.Client()) == []
    assert source.status == "errore" and "lever" in (source.last_error or "").lower()
    unknown = Source(profile_id=profile.id, kind="ats", config={"url": "https://www.esempio.it/"})
    assert fetch_source(db, unknown, ALL, httpx.Client()) == []
    assert unknown.status == "errore"
