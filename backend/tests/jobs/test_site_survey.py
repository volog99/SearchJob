"""Classificazione dell'elenco delle fonti dell'utente (spec estrazione locale §3 e §6), senza rete né AI."""

import typing
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from searchjob.catalog import UserSite
from searchjob.core.config import settings
from searchjob.jobs import site_survey
from searchjob.jobs.limits import Limits
from searchjob.jobs.sources import jsonld
from searchjob.jobs.sources.base import SourceKind

FIX = Path(__file__).parents[1] / "fixtures"
Handler = Callable[[httpx.Request], httpx.Response]
ROBOTS_ON = Limits(respect_robots=True)  # l'utente ha acceso «Rispetto di robots.txt» (di serie è spento)


def _page(name: str) -> str:
    folder = "site_survey" if name == "home_generica.html" else "sources"
    return (FIX / folder / name).read_text(encoding="utf-8")


def _site(address: str | None, name: str = "Sito finto", sid: str = "sito_finto") -> UserSite:
    return UserSite(id=sid, name=name, address=address, category="Prova")


def _web(pages: dict[str, httpx.Response], calls: list[str]) -> httpx.Client:
    """Siti finti: robots.txt vuoto se non indicato, 404 per le pagine non previste."""

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        calls.append(url)
        if url in pages:
            return pages[url]
        return httpx.Response(200, text="") if url.endswith("/robots.txt") else httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handler))


def _html(name: str) -> httpx.Response:
    return httpx.Response(200, text=_page(name), headers={"content-type": "text/html"})


@pytest.fixture(autouse=True)
def _fast_and_public(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_URLS", True)
    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(0))


def _one(site: UserSite, pages: dict[str, httpx.Response], others: list[UserSite] | None = None,
         lim: Limits | None = None) -> tuple[site_survey.SurveyRow, list[str]]:
    calls: list[str] = []
    with _web(pages, calls) as client:
        rows = site_survey.survey([site, *(others or [])], client, lim)
    return rows[0], calls


@pytest.mark.parametrize(("fixture", "kind"), [("jsonld.html", "jsonld_ats"), ("ats_link.html", "endpoint_pubblico"),
                                               ("endpoint.html", "endpoint_pubblico"),
                                               ("developers.html", "api_ufficiale"), ("layout.html", "layout")])
def test_kind_from_home_page(fixture: str, kind: str) -> None:
    row, _ = _one(_site("dittafinta.it"), {"https://dittafinta.it/": _html(fixture)})
    assert row.kind == kind and row.page == "https://dittafinta.it/"


def test_jsonld_counts_postings_without_ai() -> None:
    row, _ = _one(_site("dittafinta.it"), {"https://dittafinta.it/": _html("jsonld.html")})
    assert row.postings == 1


def test_robots_disallow_blocks_only_when_the_user_switches_it_on() -> None:
    robots = httpx.Response(200, text="User-agent: *\nDisallow: /\n")
    pages = {"https://dittafinta.it/robots.txt": robots, "https://dittafinta.it/": _html("jsonld.html")}
    row, calls = _one(_site("dittafinta.it"), pages)
    assert row.kind == "jsonld_ats" and "https://dittafinta.it/" in calls  # di serie robots.txt è informazione
    row, calls = _one(_site("dittafinta.it"), pages, lim=ROBOTS_ON)
    assert row.kind == "solo_email" and "robots" in row.reason
    assert calls == ["https://dittafinta.it/robots.txt"]


def test_blocked_and_forbidden_portals_are_never_fetched() -> None:
    indeed, calls = _one(_site("indeed.com"), {})
    linkedin, more = _one(_site("linkedin.com"), {})
    assert indeed.kind == "solo_email" and "termini d'uso" in indeed.reason and indeed.adapter == "jobspy"
    assert linkedin.kind == "vietato"
    assert calls == more == []


def test_generic_home_tries_the_job_section_first() -> None:
    row, calls = _one(_site("quotidianofinto.it"), {
        "https://quotidianofinto.it/": _html("home_generica.html"),
        "https://quotidianofinto.it/annunci/lavoro": _html("jsonld.html")})
    assert row.kind == "jsonld_ats" and row.page == "https://quotidianofinto.it/annunci/lavoro"
    assert "https://altrosito.it/lavoro" not in calls  # mai fuori dal sito


def test_job_section_link_choice() -> None:
    assert site_survey.job_section(_page("home_generica.html"), "https://quotidianofinto.it/") == \
        "https://quotidianofinto.it/annunci/lavoro"
    assert site_survey.job_section(_page("layout.html"), "https://dittafinta.it/") is None


def test_missing_address_is_not_read() -> None:
    row, calls = _one(_site(None), {})
    assert row.kind is None and row.reason == "indirizzo mancante" and calls == []


def test_redirect_to_another_listed_site() -> None:
    moved = httpx.Response(301, headers={"location": "https://nuovosito.it/"})
    other = _site("nuovosito.it", name="Nuovo Sito", sid="nuovo_sito")
    row, _ = _one(_site("vecchiosito.it"), {"https://vecchiosito.it/": moved,
                                            "https://nuovosito.it/": _html("jsonld.html")}, [other])
    assert row.kind is None and "Nuovo Sito" in row.reason


def test_redirect_to_unlisted_host_is_classified_there() -> None:
    moved = httpx.Response(301, headers={"location": "https://www.dittafinta.com/"})
    row, _ = _one(_site("dittafinta.it"), {"https://dittafinta.it/": moved,
                                           "https://www.dittafinta.com/": _html("jsonld.html")})
    assert row.kind == "jsonld_ats" and row.page == "https://www.dittafinta.com/"


def test_unreachable_and_http_errors_have_a_reason() -> None:
    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("giù", request=request)

    with httpx.Client(transport=httpx.MockTransport(down)) as client:
        [row] = site_survey.survey([_site("spento.it")], client)
    assert row.kind is None and row.reason == "irraggiungibile (connessione non riuscita)"
    row, _ = _one(_site("chiuso.it"), {"https://chiuso.it/": httpx.Response(503)})
    assert row.kind is None and "503" in row.reason


def test_bare_domain_down_retries_with_www() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "gazzettafinta.it":
            raise httpx.ConnectError("nessun server sul dominio nudo", request=request)
        return httpx.Response(200, text="" if request.url.path == "/robots.txt" else _page("jsonld.html"))

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        [row] = site_survey.survey([_site("gazzettafinta.it")], client)
    assert row.kind == "jsonld_ats" and row.page == "https://www.gazzettafinta.it/"


def test_broken_link_in_page_does_not_stop_the_run() -> None:
    broken = httpx.Response(200, text='<html><body><a href="http://[x">Lavoro</a></body></html>')
    row, _ = _one(_site("rotto.it"), {"https://rotto.it/": broken})
    assert row.kind == "layout"
    assert site_survey.job_section('<a href="http://[x">Lavoro</a>', "https://rotto.it/") is None


def test_one_site_exploding_does_not_stop_the_others(monkeypatch: pytest.MonkeyPatch) -> None:
    real = site_survey.extract_jobpostings

    def flaky(html: str, url: str) -> list:  # type: ignore[type-arg]
        if "esplode" in url:
            raise RuntimeError("pagina strana")
        return real(html, url)

    monkeypatch.setattr(site_survey, "extract_jobpostings", flaky)
    sites = [_site("esplode.it", sid="a"), _site("dittafinta.it", sid="b")]
    with _web({"https://esplode.it/": _html("jsonld.html"), "https://dittafinta.it/": _html("jsonld.html")}, []) as c:
        rows = site_survey.survey(sites, c)
    assert rows[0].kind is None and "errore imprevisto" in rows[0].reason
    assert "RuntimeError" not in rows[0].reason  # il nome della classe resta nel log (regola 165)
    assert rows[1].kind == "jsonld_ats"


def test_redirect_reads_robots_of_the_final_host_first() -> None:
    moved = httpx.Response(301, headers={"location": "https://www.dittafinta.it/"})
    row, calls = _one(_site("dittafinta.it"), {
        "https://dittafinta.it/": moved,
        "https://www.dittafinta.it/robots.txt": httpx.Response(200, text="User-agent: *\nDisallow: /\n"),
        "https://www.dittafinta.it/": _html("jsonld.html")}, lim=ROBOTS_ON)
    assert row.kind == "solo_email" and "robots" in row.reason
    assert "https://www.dittafinta.it/" not in calls  # pagina mai scaricata


def test_redirect_waits_the_limiter_for_the_new_host(monkeypatch: pytest.MonkeyPatch) -> None:
    waited: list[str] = []

    class Recorder(jsonld.DomainRateLimiter):
        def wait(self, url: str) -> None:
            waited.append(url)

    monkeypatch.setattr(jsonld, "limiter", Recorder(0))
    moved = httpx.Response(301, headers={"location": "https://www.dittafinta.it/"})
    _one(_site("dittafinta.it"), {"https://dittafinta.it/": moved, "https://www.dittafinta.it/": _html("jsonld.html")})
    assert waited.index("https://www.dittafinta.it/robots.txt") < waited.index("https://www.dittafinta.it/")


def test_too_many_redirects_is_not_read_not_forbidden() -> None:
    loop = httpx.Response(302, headers={"location": "https://giro.it/"})
    row, _ = _one(_site("giro.it"), {"https://giro.it/": loop})
    assert row.kind is None and "reindirizzamenti" in row.reason


def test_job_section_forbidden_by_robots_keeps_the_home_outcome() -> None:
    robots = httpx.Response(200, text="User-agent: *\nDisallow: /annunci/\n")
    row, calls = _one(_site("quotidianofinto.it"), {
        "https://quotidianofinto.it/robots.txt": robots,
        "https://quotidianofinto.it/": _html("home_generica.html"),
        "https://quotidianofinto.it/annunci/lavoro": _html("jsonld.html")}, lim=ROBOTS_ON)
    assert row.kind == "layout" and row.page == "https://quotidianofinto.it/" and "sezione" not in row.reason
    assert "https://quotidianofinto.it/annunci/lavoro" not in calls


def test_empty_list() -> None:
    assert site_survey.survey([], httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500)))) == []
    assert "| Sito |" in site_survey.report([], "2026-12-03")


def test_dedicated_adapters_exist() -> None:
    assert site_survey.dedicated_adapter(_site("adzuna.it")) == "adzuna"
    assert site_survey.dedicated_adapter(_site("randstad.it")) == "agency"
    assert site_survey.dedicated_adapter(_site("europa.eu", name="EURES")) == "eures"
    assert site_survey.dedicated_adapter(_site("europa.eu", name="Corpo Europeo di Solidarietà")) is None
    assert site_survey.dedicated_adapter(_site(None)) is None
    assert set(site_survey.ADAPTERS.values()) <= set(typing.get_args(SourceKind))


def test_outcomes_and_report() -> None:
    sites = [_site("dittafinta.it"), _site(None, name="Senza", sid="senza")]
    with _web({"https://dittafinta.it/": _html("layout.html")}, []) as client:
        rows = site_survey.survey(sites, client)
    updated = site_survey.apply_outcomes(sites, rows, "2026-12-03")
    assert [(s.outcome, s.checked_on) for s in updated] == [("layout", "2026-12-03"), (None, "2026-12-03")]
    text = site_survey.report(rows, "2026-12-03")
    assert "| Sito finto | dittafinta.it | layout |" in text and "| Senza | — | — | indirizzo mancante |" in text


def test_outcomes_keep_the_job_section_and_the_reason() -> None:
    sites = [_site("quotidianofinto.it"), _site("dittafinta.it", name="Ditta", sid="ditta"),
             _site("giu.it", name="Giù", sid="giu")]
    pages = {"https://quotidianofinto.it/": _html("home_generica.html"),
             "https://quotidianofinto.it/annunci/lavoro": _html("jsonld.html"),
             "https://dittafinta.it/": _html("layout.html"), "https://giu.it/": httpx.Response(403)}
    with _web(pages, []) as client:
        rows = site_survey.survey(sites, client)
    assert rows[0].section == "https://quotidianofinto.it/annunci/lavoro" and rows[1].section is None
    updated = site_survey.apply_outcomes(sites, rows, "2026-12-04")
    assert updated[0].page == "https://quotidianofinto.it/annunci/lavoro"
    assert updated[1].page is None and updated[2].page is None  # la home: nessuna pagina in più
    assert [s.reason for s in updated] == [r.reason for r in rows]  # lo stesso motivo del rapporto
    assert updated[2].reason == "risponde HTTP 403" and updated[2].outcome is None


# --- J1: adattatore, sito protetto, «serve JavaScript» (spec js-formati §3) ---
SPA = ('<!doctype html><html><head><meta charset="utf-8"><title>Offerte</title></head><body>'
       '<div id="root"></div><script src="/static/app.js"></script></body></html>')
BLOCK = ('<!doctype html><html><head><meta charset="utf-8"></head><body>'
         '<iframe src="/_Incapsula_Resource?SWJIYLWA=1"></iframe></body></html>')


def _resp(status: int, text: str, **headers: str) -> httpx.Response:
    return httpx.Response(status, text=text, headers={"content-type": "text/html", **headers})


def test_dedicated_adapter_wins_over_layout() -> None:
    row, _ = _one(_site("adecco.com", name="Adecco"), {"https://adecco.com/": _html("layout.html")})
    assert row.kind == "adattatore" and row.adapter == "agency" and "agency" in row.reason


def test_dedicated_adapter_does_not_hide_structured_data() -> None:
    row, _ = _one(_site("inpa.gov.it", name="inPA"), {"https://inpa.gov.it/": _html("jsonld.html")})
    assert row.kind == "jsonld_ats" and row.adapter == "inpa"


@pytest.mark.parametrize("response", [_resp(200, BLOCK), _resp(403, SPA), _resp(429, BLOCK),
                                      _resp(200, SPA, **{"cf-mitigated": "challenge"})])
def test_protected_site_is_email_only_and_not_read_further(response: httpx.Response) -> None:
    row, calls = _one(_site("protetto.it"), {"https://protetto.it/": response})
    assert row.kind == "solo_email" and row.reason.startswith("sito protetto: avvisi email o a mano")
    assert calls == ["https://protetto.it/robots.txt", "https://protetto.it/"]  # nessuna sezione, nessun www


def test_protected_job_section_makes_the_site_protected() -> None:
    row, _ = _one(_site("quotidianofinto.it"), {"https://quotidianofinto.it/": _html("home_generica.html"),
                                                "https://quotidianofinto.it/annunci/lavoro": _resp(403, BLOCK)})
    assert row.kind == "solo_email" and "Incapsula" in row.reason


def test_protected_beats_the_dedicated_adapter() -> None:
    row, _ = _one(_site("adecco.com", name="Adecco"), {"https://adecco.com/": _resp(200, BLOCK)})
    assert row.kind == "solo_email" and row.adapter == "agency"
    [saved] = site_survey.apply_outcomes([row.site], [row], "2026-12-04")
    assert saved.adapter is None  # nell'elenco l'adattatore va solo con l'esito «adattatore»


@pytest.mark.parametrize("status", [429, 503])
def test_temporary_errors_without_signature_are_not_read_not_protected(status: int) -> None:
    row, _ = _one(_site("pieno.it"), {"https://pieno.it/": _resp(status, "<html><body>Riprova</body></html>")})
    assert row.kind is None and row.reason == f"risponde HTTP {status} (temporaneo)"


def test_adapter_found_after_a_redirect_is_saved_with_the_final_page() -> None:
    moved = httpx.Response(301, headers={"location": "https://www.adecco.com/"})
    row, _ = _one(_site("vecchia-agenzia.it", name="Vecchia agenzia"), {
        "https://vecchia-agenzia.it/": moved, "https://www.adecco.com/": _html("layout.html")})
    assert row.kind == "adattatore" and row.adapter == "agency"
    [saved] = site_survey.apply_outcomes([row.site], [row], "2026-12-04")
    assert saved.page == "https://www.adecco.com/"  # l'attivazione riconosce l'adattatore da qui
    assert site_survey.dedicated_adapter(saved, saved.page) == "agency"
    assert site_survey.agency_key(saved.page) == "adecco"


def test_empty_page_needs_javascript_but_stays_layout() -> None:
    row, _ = _one(_site("spa.it"), {"https://spa.it/": _resp(200, SPA)})
    assert row.kind == "layout" and row.serve_js and "serve JavaScript (radice vuota)" in row.reason


def test_page_with_text_or_job_links_does_not_need_javascript() -> None:
    long_text = SPA.replace("</body>", "".join(f"<p>Paragrafo {i} con il testo vero.</p>" for i in range(9)) + "</body>")
    job_link = SPA.replace("</body>", '<a href="https://altrosito.it/x">Offerte di lavoro</a></body>')
    for html in (long_text, job_link):
        row, _ = _one(_site("spa.it"), {"https://spa.it/": _resp(200, html)})
        assert row.kind == "layout" and not row.serve_js


def test_waf_cookie_is_only_a_hint_in_the_reason() -> None:
    row, _ = _one(_site("dittafinta.it"), {"https://dittafinta.it/": _resp(
        200, _page("layout.html"), **{"set-cookie": "incap_ses_1=abc; path=/"})})
    assert row.kind == "layout" and "indizio: Incapsula" in row.reason


def test_outcomes_and_report_carry_adapter_and_serve_js() -> None:
    sites = [_site("adecco.com", name="Adecco", sid="adecco"), _site("spa.it", name="Spa", sid="spa"),
             _site("dittafinta.it", name="Ditta", sid="ditta")]
    pages = {"https://adecco.com/": _html("layout.html"), "https://spa.it/": _resp(200, SPA),
             "https://dittafinta.it/": _html("layout.html")}
    with _web(pages, []) as client:
        rows = site_survey.survey(sites, client)
    updated = site_survey.apply_outcomes(sites, rows, "2026-12-04")
    assert [(s.outcome, s.adapter, s.serve_js) for s in updated] == [
        ("adattatore", "agency", False), ("layout", None, True), ("layout", None, False)]
    text = site_survey.report(rows, "2026-12-04")
    assert "| Adecco | adecco.com | adattatore |" in text and "| sì |" in text and "serve_js 1" in text
