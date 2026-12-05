"""Widget e iframe ATS nella pagina carriere (spec js-formati §5): `iframe[src]`, `script[src]` e configurazioni dei
widget portano all'adattatore che c'è già; impronte nostre, nessuna rete vera."""

import pytest

from searchjob.core.config import settings
from searchjob.jobs.classify import classify_site
from searchjob.jobs.sources import validate_source_config
from searchjob.jobs.sources.ats.detect import (
    FACTORIAL_DOMAINS,
    detect_ats,
    embedded_ats,
)

BASE = "https://www.dittafinta.it/lavora-con-noi"


def _page(body: str) -> str:
    return f'<html><head><meta charset="utf-8"></head><body><h1>Lavora con noi</h1>{body}</body></html>'


@pytest.fixture(autouse=True)
def _public(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_URLS", True)


@pytest.mark.parametrize(("body", "found"), [
    # Greenhouse: il token sta in `for=` dello script servito (e dell'iframe che lo script crea)
    ('<div id="grnhse_app"></div><script src="https://boards.greenhouse.io/embed/job_board/js?for=acmefinta">'
     "</script>", ("greenhouse", "acmefinta")),
    ('<iframe src="https://job-boards.greenhouse.io/embed/job_board?for=acmefinta&amp;b=x"></iframe>',
     ("greenhouse", "acmefinta")),
    ('<iframe data-src="https://acmefinta.jobs.personio.de/?language=it"></iframe>',
     ("personio", "acmefinta.jobs.personio.de")),
    ('<iframe src="https://acmefinta.recruitee.com/"></iframe>', ("recruitee", "acmefinta")),
    ('<iframe src="https://acmefinta.teamtailor.com/jobs"></iframe>', ("teamtailor", "acmefinta")),
    ('<div id="BambooHR" data-domain="acmefinta.bamboohr.com"></div>'
     '<script src="https://acmefinta.bamboohr.com/js/embed.js" async defer></script>', ("bamboohr", "acmefinta")),
    ('<script src="https://jobs.ashbyhq.com/acmefinta/embed?version=2"></script>', ("ashby", "acmefinta")),
    ('<iframe src="https://acmefinta.intervieweb.it/it/career"></iframe>', ("inrecruiting", "acmefinta")),
    ('<iframe src="https://acmefinta.factorialhr.com/"></iframe>', ("factorial", "acmefinta.factorial.com")),
    # Workable: l'id del widget è quello che l'API pubblica del widget accetta (embed.js letto il 05/12/2026)
    ('<div id="whr_embed_hook"></div><script src="https://www.workable.com/assets/embed.js"></script>'
     '<script>whr(document).ready(function(){ whr_embed(456789, {detail: "titles", base: "jobs"}); });</script>',
     ("workable", "456789")),
    # SmartRecruiters: `company_code` della configurazione del widget
    ('<script src="https://static.smartrecruiters.com/job-widget/1.6.1/script/smart_widget.js"></script>'
     '<script class="job_widget">widget({"company_code":"AcmeFinta","bg_color_widget":"#ffffff"});</script>',
     ("smartrecruiters", "AcmeFinta")),
])
def test_widget_leads_to_the_existing_adapter(body: str, found: tuple[str, str]) -> None:
    vendor, tenant, url = embedded_ats(_page(body), BASE)  # type: ignore[misc]
    assert (vendor, tenant) == found
    assert detect_ats(url) == found  # l'indirizzo salvato con la fonte basta per riconoscerla di nuovo


@pytest.mark.parametrize("body", [
    "",
    '<script src="https://www.workable.com/assets/embed.js"></script>',  # widget senza id
    '<script>whr_embed(456789, {})</script>',  # id senza lo script di Workable: non è il suo widget
    '<script>widget({"company_code":"AcmeFinta"})</script>',  # idem per SmartRecruiters
    '<script src="https://boards.greenhouse.io/embed/job_board/js"></script>',  # nessun token
    '<script src="https://boards.greenhouse.io/embed/job_board/js?for=../evil"></script>',
    '<iframe src="https://www.google.com/maps/embed"></iframe><script src="/app.js"></script>',
    '<iframe src="http://[rotto"></iframe>',
])
def test_no_widget(body: str) -> None:
    assert embedded_ats(_page(body), BASE) is None


def test_greenhouse_embed_is_not_a_tenant_called_embed() -> None:
    assert detect_ats("https://boards.greenhouse.io/embed/job_board?for=acmefinta") == ("greenhouse", "acmefinta")
    assert detect_ats("https://boards.greenhouse.io/embed/job_board") is None
    assert detect_ats("https://boards.greenhouse.io/acmefinta") == ("greenhouse", "acmefinta")


def test_factorial_and_join_hosts() -> None:
    assert detect_ats("https://acmefinta.factorialhr.com/job_posting/x-1") == ("factorial", "acmefinta.factorial.com")
    assert detect_ats("https://acmefinta.factorialhr.pt") == ("factorial", "acmefinta.factorialhr.pt")
    assert detect_ats("https://www.factorialhr.com/") is None  # sito del prodotto, non una bacheca
    assert detect_ats("https://acmefinta.factorialhr.com.evil.example/") is None
    assert detect_ats("https://join.com/companies/acmefinta") == ("join", "acmefinta")
    assert detect_ats("https://join.com/companies/acmefinta/123-magazziniere") == ("join", "acmefinta")
    assert detect_ats("https://join.com/companies") is None and detect_ats("https://join.com/") is None
    assert detect_ats("https://evil.join.com.example/companies/x") is None


def test_every_factorial_domain_passes_source_validation() -> None:
    for domain in FACTORIAL_DOMAINS:
        url = f"https://acmefinta.{domain}/"
        config = validate_source_config("ats", {"url": url})
        assert config["vendor"] == "factorial"
    with pytest.raises(ValueError):
        validate_source_config("ats", {"vendor": "factorial", "tenant": "acmefinta.factorial.com.evil.example"})
    assert validate_source_config("ats", {"url": "https://join.com/companies/acmefinta"})["tenant"] == "acmefinta"
    with pytest.raises(ValueError):
        validate_source_config("ats", {"vendor": "join", "tenant": "x/../../evil"})


def test_classification_reads_the_widget() -> None:
    html = _page('<script src="https://boards.greenhouse.io/embed/job_board/js?for=acmefinta"></script>')
    c = classify_site(BASE, html, None)
    assert c.kind == "jsonld_ats"
    assert c.api is not None and detect_ats(c.api["url"]) == ("greenhouse", "acmefinta")


def test_page_without_widget_still_layout() -> None:
    assert classify_site(BASE, _page('<script src="/app.js"></script>'), None).kind == "layout"
