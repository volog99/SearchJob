import urllib.robotparser
from pathlib import Path

import pytest

from searchjob.core.config import settings
from searchjob.jobs.classify import catalog_api, classify_site
from searchjob.jobs.limits import Limits

FIX = Path(__file__).parents[1] / "fixtures" / "sources"
OFF = Limits(respect_robots=False, blocked_list=False)


def _html(name: str) -> str:
    return (FIX / name).read_text(encoding="utf-8")


def _robots(*lines: str) -> urllib.robotparser.RobotFileParser:
    parser = urllib.robotparser.RobotFileParser()
    parser.parse(list(lines))
    return parser


@pytest.fixture(autouse=True)
def _public(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_URLS", True)


def test_jsonld_page() -> None:
    c = classify_site("https://dittafinta.it/lavora", _html("jsonld.html"), None)
    assert c.kind == "jsonld_ats"


def test_known_ats_url_is_jsonld_ats() -> None:
    assert classify_site("https://boards.greenhouse.io/dittafinta", "", None).kind == "jsonld_ats"


def test_catalog_api_from_link_in_page() -> None:
    c = classify_site("https://dittafinta.it/lavora", _html("ats_link.html"), None)
    assert c.kind == "endpoint_pubblico"
    assert c.api == {"vendor": "ashby", "slug": "dittafinta",
                     "url": "https://api.ashbyhq.com/posting-api/job-board/dittafinta?includeCompensation=true"}


def test_json_endpoint_seen_in_page() -> None:
    c = classify_site("https://dittafinta.it/lavora", _html("endpoint.html"), None)
    assert c.kind == "endpoint_pubblico"
    assert c.api == {"url": "https://dittafinta.it/api/v2/jobs?lang=it"}


def test_developers_link_is_official_api() -> None:
    c = classify_site("https://portalefinto.it/offerte", _html("developers.html"), None)
    assert c.kind == "api_ufficiale"
    assert c.api == {"url": "https://developer.portalefinto.it/api/annunci"}


def test_plain_page_is_layout() -> None:
    assert classify_site("https://dittafinta.it/lavora", _html("layout.html"), None).kind == "layout"


def test_robots_disallow_means_email_only() -> None:
    robots = _robots("User-agent: *", "Disallow: /")
    c = classify_site("https://dittafinta.it/lavora", _html("jsonld.html"), robots, Limits(respect_robots=True))
    assert c.kind == "solo_email"
    assert "robots" in c.reason


def test_blocked_portal_email_only_with_guide() -> None:
    c = classify_site("https://it.indeed.com/offerte-lavoro", "", None)
    assert c.kind == "solo_email"
    assert c.guide and "Indeed" in c.guide


def test_always_forbidden_portal() -> None:
    for url in ("https://www.linkedin.com/jobs", "https://siisl.lavoro.gov.it/offerte"):
        assert classify_site(url, "", None, OFF).kind == "vietato"


def test_switches_off_change_classification() -> None:
    robots = _robots("User-agent: *", "Disallow: /")
    assert classify_site("https://dittafinta.it/lavora", _html("jsonld.html"), robots, OFF).kind == "jsonld_ats"
    assert classify_site("https://it.indeed.com/offerte-lavoro", "", None, OFF).kind == "layout"


def test_private_network_forbidden_even_with_switches_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_URLS", False)
    assert classify_site("http://192.168.1.10/lavora", _html("jsonld.html"), None, OFF).kind == "vietato"


@pytest.mark.parametrize("url", ["https://evil.com.recruitee.com/x", "https://a.b.teamtailor.com/jobs",
                                 "https://jobs.ashbyhq.com/../admin", "https://apply.workable.com/"])
def test_unsafe_or_missing_slug_rejected(url: str) -> None:
    assert catalog_api(url) is None


def test_broken_link_in_page_is_skipped() -> None:
    """Revisione PR #42: un href scritto male («http://[x») non deve far saltare la classificazione."""
    page = '<a href="http://[x">Lavoro</a><a href="https://jobs.ashbyhq.com/dittafinta">Posizioni</a>'
    assert classify_site("https://dittafinta.it/lavora", page, None).kind == "endpoint_pubblico"


def test_catalog_subdomain_vendor() -> None:
    assert catalog_api("https://dittafinta.recruitee.com/o/magazziniere") == {
        "vendor": "recruitee", "slug": "dittafinta", "url": "https://dittafinta.recruitee.com/api/offers"}
