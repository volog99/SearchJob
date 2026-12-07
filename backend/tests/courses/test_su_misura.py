"""Corsi su misura (spec funzioni utili §2.8): cifre per regole, punteggio, filtri, proposte, Coursera/edX solo link."""

import uuid
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, col, delete, select

from searchjob.affinity import model, skills
from searchjob.core import tasks
from searchjob.core.config import settings
from searchjob.courses import extract, score, search, suggest, summary
from searchjob.courses.models import CourseResult
from searchjob.jobs import webpolicy
from searchjob.jobs.limits import Limits, blocked_portals
from searchjob.jobs.websearch import WebResult
from searchjob.models import User
from searchjob.profiles import Preferences
from searchjob.profiles.models import Profile
from tests.fakes.fake_encoder import fake_encode

API = settings.API_V1_STR
NOW = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)


def _r(url: str, title: str, snippet: str = "") -> WebResult:
    return WebResult(url=url, title=title, snippet=snippet)


RESULTS = [
    _r("https://www.coursera.org/learn/excel", "Excel su Coursera"),
    _r("https://courses.edx.org/excel", "Excel su edX"),
    _r("https://www.federica.eu/c/excel", "Excel Federica"),
    _r("https://ente.it/excel", "Corso Excel 120 euro", "40 ore online, certificazione ICDL"),
    _r("https://altro.it/excel", "Corso Excel", "Prezzo 900 € in aula"),
    _r("https://regione.lombardia.it/excel", "Corso Excel gratuito", "GOL"),
]


class _Backend:
    def __init__(self, results: list[WebResult] | None = None) -> None:
        self.results = RESULTS if results is None else results
        self.queries: list[str] = []

    def search(self, query: str, max_results: int = 10) -> list[WebResult]:
        self.queries.append(query)
        return self.results


def _profile(db: Session, prefs: dict[str, Any] | None = None) -> Profile:
    user = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=user.id, name=f"misura-{uuid.uuid4().hex[:12]}", sheet={}, preferences=prefs or {})
    db.add(p)
    db.commit()
    return p


@pytest.mark.parametrize(("text", "price"), [
    ("Corso a 49 €", 49), ("Costo: € 1.250,50", 1250.5), ("quota di 300 euro", 300),
    ("Voucher fino a 5.000 euro", None), ("Stipendio medio 1.500 euro al mese", None),
    ("borsa di studio di 1000 €", None), ("marca da bollo da 16 euro", None), ("Prezzo speciale", None),
])
def test_price(text: str, price: float | None) -> None:
    assert extract.facts(text).price_eur == price


@pytest.mark.parametrize(("text", "hours"), [
    ("durata 40 ore", 40), ("corso di 600 ore", 600), ("assistenza 24 ore su 24", None),
    ("risposta entro 48 ore", None), ("8 ore al giorno", None), ("lezioni dalle ore 18", None),
])
def test_hours(text: str, hours: int | None) -> None:
    assert extract.facts(text).hours == hours


def test_mode_place_certificate() -> None:
    assert extract.facts("Lezioni online").mode == "online"
    f = extract.facts("Corso in presenza a Bergamo, qualifica regionale")
    assert (f.mode, f.place, f.certificate) == ("presenza", "Bergamo", "qualifica regionale")
    assert extract.facts("in aula e a distanza").mode == "misto"
    assert extract.facts("Diploma ITS Academy").certificate == "ITS"
    assert extract.facts("The company and its courses").certificate is None
    empty = extract.facts("Corso di cucina")
    assert (empty.mode, empty.place, empty.certificate) == (None, None, None)


def _item(**kw: Any) -> search.CourseItem:
    return search.CourseItem(title=kw.pop("title", "Corso Excel"), url="https://x.it", **kw)


def test_score_unknown_is_neutral_and_expired_is_excluded() -> None:
    ctx = score.Context(today=NOW.date())
    unknown = score.score(_item(), ctx)
    assert set(unknown.parts.values()) == {0.5} and unknown.total == 0.5 and not unknown.excluded
    assert score.score(_item(deadline=date(2026, 12, 6)), ctx).excluded
    assert not score.score(_item(deadline=NOW.date()), ctx).excluded
    free, paid = score.score(_item(free=True), ctx), score.score(_item(price_eur=2000), ctx)
    assert free.parts["prezzo"] == 1 and paid.parts["prezzo"] < 0.5


def test_score_distance_and_pertinence() -> None:
    model.set_encoder(fake_encode)
    try:
        ctx = score.Context(today=NOW.date(), town="Bergamo", radius_km=30, missing=("Microsoft Excel",))
        near = score.score(_item(mode="presenza", place="Bergamo"), ctx)
        far = score.score(_item(mode="presenza", place="Roma"), ctx)
        assert near.parts["modalita"] == 1 and far.parts["modalita"] == 0
        assert near.parts["pertinenza"] > score.score(_item(title="Cucina regionale"), ctx).parts["pertinenza"]
    finally:
        model.set_encoder(None)


def test_coursera_edx_never_read_even_with_lists_off() -> None:
    opened = Limits(blocked_list=False, open_portals=tuple(blocked_portals()["delicati"]))
    for url in ("https://www.coursera.org/learn/x", "https://courses.edx.org/x", "https://federica.eu/x"):
        assert webpolicy.never_read(url) and webpolicy.never_read(url, opened)
    assert not webpolicy.never_read("https://nonedx.org.example.it/x")


def test_summary_of_blocked_portal_makes_no_request(db: Session) -> None:
    profile = _profile(db)
    row = CourseResult(profile_id=profile.id, gap="x", title="t", url="https://www.coursera.org/learn/x")
    db.add(row)
    db.commit()
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        return httpx.Response(200)

    with pytest.raises(ValueError, match="apri il link"):
        summary.summarize(db, profile, row.id, client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert not calls


def test_summary_fills_missing_figures(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    profile = _profile(db)
    row = CourseResult(profile_id=profile.id, gap="x", title="t", url="https://ente.it/x", hours=10)
    db.add(row)
    db.commit()
    monkeypatch.setattr(summary, "run_role", lambda *a, **k: {
        "riassunto": "r", "durata": "80 ore", "sede": "online", "costo": "350 euro"})
    monkeypatch.setattr(webpolicy, "private", lambda url: False)
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, text="<p>" + "corso " * 40)))
    summary.summarize(db, profile, row.id, client=client)
    assert (row.hours, row.price_eur, row.mode) == (10, 350, "online")


@pytest.mark.parametrize(("cost", "free"), [
    ("gratuito", True), ("finanziato GOL", True), ("non gratuito", False), ("il corso non è gratuito", False),
    ("non è finanziato", False), ("gratuito solo per i disoccupati, altrimenti 300 €", False),
])
def test_summary_marks_free_only_without_negation_or_price(cost: str, free: bool) -> None:
    row = CourseResult(profile_id=uuid.uuid4(), gap="x", title="t", url="https://ente.it/x")
    summary.fill(row, {"costo": cost})
    assert row.free is free


def test_search_links_filters_and_order(db: Session) -> None:
    out = search.search(db, _profile(db), "Excel", backend=_Backend(), now=NOW)
    # nessun risultato Coursera/edX/Federica; 40 ore, online e certificato battono il solo gratuito
    assert [i.url for i in out.items] == ["https://ente.it/excel", "https://regione.lombardia.it/excel",
                                          "https://altro.it/excel"]
    assert [x.name for x in out.links] == ["Coursera", "edX", "Federica"]
    assert out.links[0].url.endswith("query=Excel") and out.links[2].url == "https://www.federica.eu/?s=Excel"
    assert {x.gap for x in out.links} == {"Excel"}
    assert set(out.items[0].parts) == set(score.PARTS)
    paid = out.items[0]
    assert (paid.price_eur, paid.hours, paid.mode, paid.certificate, paid.kind) == (120, 40, "online", "ICDL", "lacuna")


def test_budget_free_only_and_cache_follows_the_filter(db: Session) -> None:
    profile = _profile(db, {"courses_budget_eur": 200})
    backend = _Backend()
    out = search.search(db, profile, "Excel", backend=backend, now=NOW)
    assert [i.url for i in out.items] == ["https://ente.it/excel", "https://regione.lombardia.it/excel"]
    free_query, broad_query = backend.queries  # due ricerche: i gratuiti (GOL) e l'ampia
    assert "gratuito" in free_query and "gratuito" not in broad_query
    assert out.hidden == 1 and out.notice and "Nascosti per le tue preferenze: 1" in out.notice
    profile.preferences = {"courses_free_only": True}
    out = search.search(db, profile, "Excel", backend=backend, now=NOW)  # la ricerca ampia vale anche qui
    assert [i.url for i in out.items] == ["https://regione.lombardia.it/excel"] and len(backend.queries) == 2
    search.search(db, profile, "Word", backend=backend, now=NOW)
    assert len(backend.queries) == 3 and "gratuito" in backend.queries[2]
    profile.preferences = {}
    search.search(db, profile, "Word", backend=backend, now=NOW)  # ricerca solo gratuita in cache: si rifà
    assert len(backend.queries) == 5
    search.search(db, profile, "Word", backend=backend, now=NOW)
    assert len(backend.queries) == 5


def test_expired_course_is_hidden(db: Session) -> None:
    results = [_r("https://ente.it/a", "Corso", "iscrizioni entro il 15 dicembre 2026")]
    profile = _profile(db)
    assert search.search(db, profile, "Muletto", backend=_Backend(results), now=NOW).items[0].url == "https://ente.it/a"
    later = search.search(db, profile, "Muletto", backend=_Backend(results), now=NOW + timedelta(days=20))
    assert all(i.url != "https://ente.it/a" for i in later.items)


def test_new_preferences_are_optional_and_never_go_to_ai() -> None:
    p = Preferences()
    assert p.courses_free_only is None and p.courses_budget_eur is None and p.courses_weekly is None
    full = Preferences(courses_free_only=True, courses_budget_eur=100, courses_weekly=True)
    assert full.for_ai() == {}


def _demand(*missing: str) -> skills.SkillDemandView:
    items = [skills.SkillDemand(uri="u:have", label="Già mia", count=9, have=True, course_query="Già mia")]
    items += [skills.SkillDemand(uri=f"u:{m}", label=m, count=1, have=False, course_query=m) for m in missing]
    return skills.SkillDemandView(status="ok", items=items)


def test_suggest_first_five_missing_and_saved_without_network(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(skills, "demand_view", lambda *a: _demand("a1", "b2", "c3", "d4", "e5", "f6"))
    profile = _profile(db)
    backend = _Backend([_r("https://ente.it/uno", "Corso uno", "gratuito")])
    out = suggest.suggest(db, profile, backend=backend, now=NOW)
    assert len(backend.queries) == 10 and not any("Già mia" in q or "f6" in q for q in backend.queries)
    assert [(i.url, i.kind) for i in out.items] == [("https://ente.it/uno", "proposta")]  # un link una volta sola
    again = suggest.saved(db, profile, now=NOW)
    assert again.items[0].kind == "proposta" and len(backend.queries) == 10
    assert {x.gap for x in out.links} == {"a1", "b2", "c3", "d4", "e5"}  # un gruppo di link per competenza
    assert {x.gap for x in again.links} == {x.gap for x in out.links} and len(again.items) == 1


def test_suggest_and_saved_say_how_many_are_hidden(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(skills, "demand_view", lambda *a: _demand("Excel", "Word"))
    profile = _profile(db, {"courses_budget_eur": 200})
    out = suggest.suggest(db, profile, backend=_Backend(), now=NOW)
    again = suggest.saved(db, profile, now=NOW)
    for view in (out, again):  # lo stesso corso trovato per due competenze si conta una volta
        assert view.hidden == 1 and view.notice == "Nascosti per le tue preferenze: 1"


def test_suggest_with_everything_hidden_does_not_say_nothing_found(db: Session,
                                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(skills, "demand_view", lambda *a: _demand("Excel"))
    backend = _Backend([_r("https://altro.it/excel", "Corso Excel", "Prezzo 900 €")])
    out = suggest.suggest(db, _profile(db, {"courses_budget_eur": 10}), backend=backend, now=NOW)
    assert out.items == [] and out.notice == "Nascosti per le tue preferenze: 1"


def test_suggest_one_failing_search_does_not_stop_the_others(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(skills, "demand_view", lambda *a: _demand("rotta", "buona"))

    class _Half(_Backend):
        def search(self, query: str, max_results: int = 10) -> list[WebResult]:
            if "rotta" in query:
                raise RuntimeError("boom")
            return [_r("https://ente.it/b", "Corso buono")]

    out = suggest.suggest(db, _profile(db), backend=_Half(), now=NOW)
    assert [i.url for i in out.items] == ["https://ente.it/b"] and out.notice and "rotta" in out.notice


def test_suggest_without_esco_says_why_and_searches_nothing(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(skills, "demand_view",
                        lambda *a: skills.SkillDemandView(status="no_esco", message=skills.NO_ESCO))
    backend = _Backend()
    out = suggest.suggest(db, _profile(db), backend=backend, now=NOW)
    assert out.items == [] and out.notice == skills.NO_ESCO and not backend.queries


@pytest.fixture()
def clean_tasks(db: Session) -> Iterator[None]:
    def wipe() -> None:
        db.exec(delete(tasks.Task).where(col(tasks.Task.kind) == suggest.KIND))  # type: ignore[call-overload]
        db.commit()

    wipe()
    yield
    wipe()


def test_weekly_is_off_by_default_and_once_a_week(db: Session, clean_tasks: None) -> None:
    off, on = _profile(db), _profile(db, {"courses_weekly": True})

    def queued() -> list[str]:
        db.expire_all()
        rows = db.exec(select(tasks.Task).where(tasks.Task.kind == suggest.KIND)).all()
        return [t.payload["profile_id"] for t in rows if t.payload["profile_id"] in (str(off.id), str(on.id))]

    suggest.submit_due(db)
    assert queued() == [str(on.id)]
    suggest.submit_due(db)
    assert queued() == [str(on.id)]
    suggest.submit_due(db, now=datetime.now(UTC) + timedelta(days=8))
    assert queued() == [str(on.id)] * 2


def test_weekly_run_prepares_skills_first_and_respects_the_switch(db: Session,
                                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    order: list[str] = []
    monkeypatch.setattr(skills, "run_prepare", lambda payload: order.append("prepara") or {})
    monkeypatch.setattr(skills, "demand_view", lambda *a: order.append("leggi") or _demand("Excel"))
    monkeypatch.setattr(search, "get_backend", lambda: _Backend())
    off, on = _profile(db), _profile(db, {"courses_weekly": True})
    assert suggest.run_weekly({"profile_id": str(off.id)}) == {"found": 0} and not order
    assert suggest.run_weekly({"profile_id": str(on.id)})["found"] > 0 and order == ["prepara", "leggi"]


def test_routes_owner_only(client: TestClient, superuser_token_headers: dict[str, str],
                           normal_user_token_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(skills, "demand_view", lambda *a: _demand("Excel"))
    monkeypatch.setattr(search, "get_backend", lambda: _Backend())
    h = superuser_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Proposte {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    url = f"{API}/profiles/{pid}/courses"
    assert client.get(f"{url}/suggestions", headers=h).json()["items"] == []
    assert client.post(f"{url}/suggest", headers=h).json()["items"][0]["kind"] == "proposta"
    assert client.get(f"{url}/suggestions", headers=h).json()["items"]
    assert client.post(f"{url}/suggest", headers=normal_user_token_headers).status_code == 404
    assert client.get(f"{url}/suggestions", headers=normal_user_token_headers).status_code == 404


@pytest.mark.parametrize(("text", "price"), [
    ("Corso a 49.90 €", 49.9), ("Quota 99.00€", 99), ("Costo 1 500 €", 1500), ("€ 2 350,50", 2350.5),
    ("Edizione 2026 500 €", 500),
])
def test_price_with_decimal_point_and_spaced_thousands(text: str, price: float) -> None:
    assert extract.facts(text).price_eur == price


@pytest.mark.parametrize(("text", "free"), [
    ("Corso 900 €, prima lezione gratuita", False), ("Corso non finanziato", False), ("Accetta voucher", False),
    ("Il corso non è gratuito", False), ("Corso gratuito GOL", True), ("Gratuito, voucher fino a 5.000 euro", True),
])
def test_search_marks_free_with_the_same_guards(db: Session, text: str, free: bool) -> None:
    out = search.search(db, _profile(db), "Excel", backend=_Backend([_r("https://ente.it/g", "Excel", text)]), now=NOW)
    assert out.items[0].free is free


def test_summary_price_removes_free() -> None:
    row = CourseResult(profile_id=uuid.uuid4(), gap="x", title="t", url="https://ente.it/x", free=True)
    summary.fill(row, {"costo": "300 euro"})
    assert row.free is False and row.price_eur == 300


def test_new_search_keeps_what_the_summary_said(db: Session) -> None:
    profile = _profile(db)
    backend = _Backend([_r("https://ente.it/s", "Corso Excel gratuito")])
    search.search(db, profile, "Excel", backend=backend, now=NOW)
    row = db.exec(select(CourseResult).where(CourseResult.profile_id == profile.id)).one()
    row.summary = {"costo": "300 euro", "durata": "80 ore", "sede": "online"}
    db.add(row)
    db.commit()
    item = search.search(db, profile, "Excel", backend=backend, now=NOW + timedelta(days=40)).items[0]
    assert (item.price_eur, item.hours, item.mode, item.free) == (300, 80, "online", False)


class _Failing(_Backend):
    """Solo la ricerca dei gratuiti riesce: l'ampia va in errore come ddgs o Tavily."""

    last_error: str | None = None

    def search(self, query: str, max_results: int = 10) -> list[WebResult]:
        ok = "gratuito" in query
        self.last_error = None if ok else "Ricerca web non riuscita: troppe richieste"
        self.queries.append(query)
        return self.results if ok else []


def test_partial_search_is_not_cached_as_complete_and_is_said(db: Session) -> None:
    profile = _profile(db)
    out = search.search(db, profile, "Excel", backend=_Failing([_r("https://ente.it/p", "Corso")]), now=NOW)
    assert [i.url for i in out.items] == ["https://ente.it/p"] and "troppe richieste" in (out.notice or "")
    backend = _Backend([_r("https://ente.it/q", "Corso")])
    out = search.search(db, profile, "Excel", backend=backend, now=NOW)  # il parziale si rifà
    assert len(backend.queries) == 2 and [i.url for i in out.items] == ["https://ente.it/q"]


def test_partial_search_does_not_replace_the_cache(db: Session) -> None:
    profile = _profile(db)
    search.search(db, profile, "Excel", backend=_Backend([_r("https://ente.it/vecchio", "Corso")]), now=NOW)
    out = search.search(db, profile, "Excel", backend=_Failing([_r("https://ente.it/nuovo", "Corso")]),
                        now=NOW + timedelta(days=40))
    assert [i.url for i in out.items] == ["https://ente.it/vecchio"] and "troppe richieste" in (out.notice or "")


def test_suggest_says_which_search_was_incomplete(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(skills, "demand_view", lambda *a: _demand("Excel"))
    out = suggest.suggest(db, _profile(db), backend=_Failing([_r("https://ente.it/p", "Corso")]), now=NOW)
    assert out.notice and "Ricerca non riuscita per:" in out.notice


@pytest.mark.parametrize(("sede", "place"), [
    ("Bergamo", "Bergamo"), ("Via Roma 3, Bergamo (BG)", "Bergamo"), ("online", None),
])
def test_summary_reads_the_town_in_the_venue(sede: str, place: str | None) -> None:
    row = CourseResult(profile_id=uuid.uuid4(), gap="x", title="t", url="https://ente.it/x")
    summary.fill(row, {"sede": sede})
    assert row.place == place


def test_cached_search_turned_into_a_proposal_still_answers(db: Session) -> None:
    profile = _profile(db)
    backend = _Backend([_r("https://ente.it/c", "Corso")])
    search.search(db, profile, "Excel", backend=backend, now=NOW)
    out = search.search(db, profile, "Excel", backend=backend, now=NOW, kind="proposta")
    assert [(i.url, i.kind) for i in out.items] == [("https://ente.it/c", "proposta")]
