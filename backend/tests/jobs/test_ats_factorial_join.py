"""Adattatori `factorial` e `join` (spec js-formati §5, portati da career-ops): dati finti con la forma delle pagine
vere lette il 05/12/2026, nessuna rete vera (`respx`)."""

import json
import uuid
from pathlib import Path

import httpx
import pytest
import respx

from searchjob.jobs.models import Source
from searchjob.jobs.sources import SearchQuery, get_adapter
from searchjob.jobs.sources import jsonld as jsonld_source
from searchjob.jobs.sources.ats import join

FIX = Path(__file__).parents[1] / "fixtures" / "ats"
GRAPHQL = "https://join.com/candidate-api/graphql"


@pytest.fixture(autouse=True)
def _no_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(jsonld_source, "limiter", jsonld_source.DomainRateLimiter(0))


def _fetch(url: str, query: SearchQuery | None = None, name: str = "") -> list:  # type: ignore[type-arg]
    source = Source(profile_id=uuid.uuid4(), kind="ats", name=name, config={"url": url})
    return get_adapter("ats").fetch(source, query or SearchQuery(), client=httpx.Client())


@respx.mock
def test_factorial_board_read_in_one_page() -> None:
    respx.get("https://acmefinta.factorial.com/robots.txt").mock(return_value=httpx.Response(200, text="User-agent: *\nAllow: /"))
    page = respx.get("https://acmefinta.factorial.com/").mock(
        return_value=httpx.Response(200, text=(FIX / "factorial.html").read_text(encoding="utf-8"),
                                    headers={"content-type": "text/html; charset=utf-8"}))
    jobs = _fetch("https://acmefinta.factorialhr.com/", name="Acme Finta")
    assert page.called  # `.factorialhr.com` reindirizza: si legge su `.factorial.com`
    assert [(j.title, j.location) for j in jobs] == [
        ("Magazziniere & carrellista", "Bergamo / Milano"),  # stessa offerta in due sedi: una riga
        ("Impiegata contabile", "Bergamo, Da remoto"),  # stesso tenant su un altro dominio di Factorial
    ]  # altro tenant e indirizzo non https scartati
    first = jobs[0]
    assert first.url == first.apply_url == "https://acmefinta.factorial.com/job_posting/magazziniere-101"
    assert first.external_id == "factorial:acmefinta:101" and first.company == "Acme Finta"
    assert first.source_kind == "ats" and first.posted_at is None  # la bacheca non ha date: niente date inventate


@respx.mock
def test_factorial_markup_changed_is_an_error_not_an_empty_board() -> None:
    respx.get("https://acmefinta.factorial.com/robots.txt").mock(return_value=httpx.Response(404))
    respx.get("https://acmefinta.factorial.com/").mock(return_value=httpx.Response(
        200, text='<html><body><a href="/job_posting/magazziniere-101">Magazziniere</a></body></html>',
        headers={"content-type": "text/html"}))
    with pytest.raises(RuntimeError, match="factorial: lettura non riuscita"):
        _fetch("https://acmefinta.factorial.com/")


@respx.mock
def test_factorial_empty_board() -> None:
    respx.get("https://acmefinta.factorial.com/robots.txt").mock(return_value=httpx.Response(404))
    respx.get("https://acmefinta.factorial.com/").mock(return_value=httpx.Response(
        200, text="<html><body><p>Nessuna posizione aperta</p></body></html>", headers={"content-type": "text/html"}))
    assert _fetch("https://acmefinta.factorial.com/") == []


@respx.mock
def test_join_company_id_from_the_page_then_public_job_list() -> None:
    respx.get("https://join.com/robots.txt").mock(return_value=httpx.Response(200, text="User-agent: *\nDisallow: /*/lp/"))
    respx.get("https://join.com/companies/acmefinta").mock(return_value=httpx.Response(
        200, text=(FIX / "join.html").read_text(encoding="utf-8"), headers={"content-type": "text/html"}))
    api = respx.post(GRAPHQL).mock(return_value=httpx.Response(200, json=json.loads(
        (FIX / "join_jobs.json").read_text(encoding="utf-8"))))
    jobs = _fetch("https://join.com/companies/acmefinta", name="Acme Finta")
    sent = json.loads(api.calls[0].request.content)
    assert sent["variables"]["input"]["companyId"] == 4242
    assert [(j.title, j.location) for j in jobs] == [
        ("Magazziniere", "Bergamo, Italia"), ("Sviluppatore web", "Da remoto (Europa)"),
        ("Impiegata contabile", "Milano, Italia (ibrido)")]  # righe senza id o senza titolo scartate
    first = jobs[0]
    assert first.url == "https://join.com/companies/acmefinta/555" and first.external_id == "join:acmefinta:555"
    assert first.description == "Gestione del magazzino." and first.posted_at == "2026-11-20T09:00:00.000Z"
    assert jobs[2].posted_at is None  # data rotta: nessuna data
    assert api.calls[0].request.headers.get("cookie") is None


@respx.mock
def test_join_pages_have_a_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(join, "MAX_PAGES", 2)
    respx.get("https://join.com/robots.txt").mock(return_value=httpx.Response(404))
    respx.get("https://join.com/companies/acmefinta").mock(return_value=httpx.Response(
        200, text=(FIX / "join.html").read_text(encoding="utf-8"), headers={"content-type": "text/html"}))
    page = {"data": {"publicJobs": {"items": [{"id": 1, "title": "Magazziniere"}], "pageInfo": {"pageCount": 99}}}}
    api = respx.post(GRAPHQL).mock(return_value=httpx.Response(200, json=page))
    assert len(_fetch("https://join.com/companies/acmefinta")) == 2
    assert api.call_count == 2


@pytest.mark.parametrize("answer", [
    {"errors": [{"message": "Too many requests", "extensions": {"code": "TOO_MANY_REQUESTS"}}]},
    {"data": {"publicJobs": {"items": None, "pageInfo": {"pageCount": 1}}}},
    {"data": {"publicJobs": {"items": [], "pageInfo": {}}}},
])
@respx.mock
def test_join_bad_answers_are_errors_in_italian(answer: dict) -> None:  # type: ignore[type-arg]
    respx.get("https://join.com/robots.txt").mock(return_value=httpx.Response(404))
    respx.get("https://join.com/companies/acmefinta").mock(return_value=httpx.Response(
        200, text=(FIX / "join.html").read_text(encoding="utf-8"), headers={"content-type": "text/html"}))
    respx.post(GRAPHQL).mock(return_value=httpx.Response(200, json=answer))
    with pytest.raises(RuntimeError, match="join: lettura non riuscita") as exc:
        _fetch("https://join.com/companies/acmefinta")
    assert "join.com" in str(exc.value) and "Too many" not in str(exc.value)  # messaggio nostro


@respx.mock
def test_join_page_without_company_id() -> None:
    respx.get("https://join.com/robots.txt").mock(return_value=httpx.Response(404))
    respx.get("https://join.com/companies/acmefinta").mock(return_value=httpx.Response(
        200, text="<html><body>niente</body></html>", headers={"content-type": "text/html"}))
    with pytest.raises(RuntimeError, match="join: lettura non riuscita"):
        _fetch("https://join.com/companies/acmefinta")


@pytest.mark.parametrize("html", [
    '<script id="__NEXT_DATA__" type="application/json">{"props":{"pageProps":{"pageData":{"company":{"id":7}}}}}'
    "</script>",
    '<script id="__NEXT_DATA__" type="application/json">{"props":{"pageProps":{"initialState":{"company":{"id":7}}}}}'
    "</script>",
    '<script type="application/json" id="island-page-data">{"pageData":{"company":{"id":7}}}</script>',
])
def test_join_company_id_in_each_page_shape(html: str) -> None:
    assert join.company_id(html) == 7


@pytest.mark.parametrize("html", [
    "", '<script id="__NEXT_DATA__">{rotto</script>', '<script id="island-page-data">{"pageData":{"company":'
    '{"id":"7"}}}</script>', '<script id="island-page-data">' + "[" * 100_000 + "</script>"])
def test_join_company_id_missing_or_broken(html: str) -> None:
    assert join.company_id(html) is None


@respx.mock
def test_join_answer_has_a_byte_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(join, "MAX_BYTES", 1_000)
    respx.get("https://join.com/robots.txt").mock(return_value=httpx.Response(404))
    respx.get("https://join.com/companies/acmefinta").mock(return_value=httpx.Response(
        200, text=(FIX / "join.html").read_text(encoding="utf-8"), headers={"content-type": "text/html"}))
    big = {"data": {"publicJobs": {"items": [{"id": 1, "title": "x" * 5_000}], "pageInfo": {"pageCount": 1}}}}
    respx.post(GRAPHQL).mock(return_value=httpx.Response(200, json=big))
    with pytest.raises(RuntimeError, match="join: lettura non riuscita"):
        _fetch("https://join.com/companies/acmefinta")
