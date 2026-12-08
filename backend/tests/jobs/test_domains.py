"""Dominio registrabile e domini noti (errore 635): stesso sito, hosting condiviso, ATS di `sources/ats/`."""

import re
from pathlib import Path

import pytest

from searchjob.jobs.domains import (
    ATS_DOMAINS,
    is_ats,
    is_search_service,
    same_site,
    site_key,
)
from searchjob.jobs.sources.ats import detect

PAGE_URL = "https://ditta-finta.it/lavora-con-noi"
ATS_DIR = Path(detect.__file__).parent


@pytest.mark.parametrize(("url", "key"), [
    ("https://www.ditta-finta.it/x", "ditta-finta.it"), ("https://api.ditta-finta.it", "ditta-finta.it"),
    ("https://lavoro.ditta.co.uk/a", "ditta.co.uk"), ("https://www.ditta.com.au/", "ditta.com.au"),
    ("https://a.ditta.co.jp/", "ditta.co.jp"), ("https://a.ditta.or.jp/", "ditta.or.jp"),
    ("https://shop.ditta.co.it/", "co.it"),  # `co` è secondo livello solo dove vale (uk, jp…), non sotto .it
    ("https://www.ditta.or.it/", "or.it"),
    ("https://ditta.vercel.app/x", "ditta.vercel.app"), ("https://ditta.github.io/", "ditta.github.io"),
    ("https://d111.cloudfront.net/a.json", "d111.cloudfront.net"),
    ("https://bucket.s3.amazonaws.com/a", "bucket.s3.amazonaws.com"),
    ("https://192.168.1.10/x", "192.168.1.10"), ("", ""), ("https://localhost/", "localhost"),
])
def test_site_key(url: str, key: str) -> None:
    assert site_key(url) == key


@pytest.mark.parametrize(("url", "page", "same"), [
    ("https://api.ditta-finta.it/offerte", PAGE_URL, True), ("https://ditta-finta.it/x", "https://www.ditta-finta.it/", True),
    ("https://cmp-finto.example/vendors.json", PAGE_URL, False), ("https://ditta-finta.it.evil.example/x", PAGE_URL, False),
    ("https://lavoro.ditta.co.uk/a", "https://www.ditta.co.uk/", True), ("https://altra.co.uk/a", "https://ditta.co.uk/", False),
    ("https://altra.com.au/", "https://ditta.com.au/", False),
    ("https://altra.vercel.app/api", "https://ditta.vercel.app/", False),  # hosting condiviso: siti diversi
    ("https://altra.herokuapp.com/api", "https://ditta.herokuapp.com/", False),
    ("https://ditta.netlify.app/api", "https://ditta.netlify.app/", True),
    ("https://x.it/", "", False),
    ("https://altra.wordpress.com/api", "https://ditta.wordpress.com/", False),
    ("https://altra.pythonanywhere.com/api", "https://ditta.pythonanywhere.com/", False),
    ("https://altra.eu.pythonanywhere.com/api", "https://ditta.eu.pythonanywhere.com/", False),
    ("https://altra.altervista.org/api", "https://ditta.altervista.org/", False),
    ("https://altra.webflow.io/", "https://ditta.webflow.io/", False),
    ("https://www.ditta.pythonanywhere.com/", "https://ditta.pythonanywhere.com/", True),
])
def test_same_site(url: str, page: str, same: bool) -> None:
    assert same_site(url, page) is same


def test_search_services() -> None:
    assert is_search_service("https://finto-dsn.algolia.net/1/indexes/x")
    assert not is_search_service("https://cmp-finto.example/vendors.json")


# una bacheca per ogni piattaforma che `detect_ats` riconosce
BOARDS = ["https://boards.greenhouse.io/finta", "https://job-boards.eu.greenhouse.io/finta",
          "https://jobs.lever.co/finta", "https://jobs.eu.lever.co/finta",
          "https://finta.wd3.myworkdayjobs.com/Esterni", "https://careers.smartrecruiters.com/Finta",
          "https://finta.jobs.personio.de", "https://finta.jobs.personio.com", "https://finta.intervieweb.it/",
          "https://join.com/companies/finta", "https://finta.factorialhr.com/",
          "https://jobs.ashbyhq.com/finta", "https://apply.workable.com/finta/",
          "https://www.careers-page.com/finta", "https://finta.recruitee.com/", "https://finta.teamtailor.com/",
          "https://finta.breezy.hr/", "https://finta.bamboohr.com/careers", "https://finta.pinpointhq.com/"]


@pytest.mark.parametrize("url", BOARDS)
def test_every_detected_board_is_a_known_ats(url: str) -> None:
    assert detect.detect_ats(url) is not None and is_ats(url)


def test_detect_lists_are_in_ats_domains() -> None:
    hosts = [*detect._BY_PATH, *detect._BY_SUBDOMAIN, *detect.FACTORIAL_DOMAINS]
    assert {site_key(h) for h in hosts} <= ATS_DOMAINS


def test_adapter_api_hosts_are_in_ats_domains() -> None:
    """Gli indirizzi che gli adattatori di `sources/ats/` leggono (anche `{tenant}.dominio`) sono di un ATS noto."""
    hosts: set[str] = set()
    for path in ATS_DIR.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        hosts |= set(re.findall(r"https://(?:\{[a-z_]+\}\.)?([a-z0-9][a-z0-9.-]*\.[a-z]{2,})\b", text))
    hosts.add("api.lever.co")  # scritto con un'espressione nell'f-string di lever.py
    assert {"boards-api.greenhouse.io", "api.ashbyhq.com", "api.smartrecruiters.com"} <= hosts
    assert {h for h in hosts if site_key(h) not in ATS_DOMAINS} == set()


@pytest.mark.parametrize("suffix", ["1.azurestaticapps.net", "z6.web.core.windows.net",
                                    "eu-west-1.elasticbeanstalk.com"])
def test_regional_hosting_customers_are_different_sites(suffix: str) -> None:
    assert not same_site(f"https://altra.{suffix}/api", f"https://ditta.{suffix}/")
    assert same_site(f"https://ditta.{suffix}/api", f"https://ditta.{suffix}/")
