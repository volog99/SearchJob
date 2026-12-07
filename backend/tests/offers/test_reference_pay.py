"""Stipendio di riferimento Eurostat (`earn_ses22_49`, retribuzioni annue): risposte JSON-stat finte, cache fresca e
scaduta, rete giù, gruppo dal titolo (ESCO o nomi ISTAT) o scelto a mano."""

import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlmodel import Session

from searchjob import classifications
from searchjob.applications.models import Application
from searchjob.core import extcache
from searchjob.core.config import settings
from searchjob.jobs import esco, net_monthly
from searchjob.jobs.models import Job
from searchjob.offers import reference_pay

API = settings.API_V1_STR
CODES = ("TOTAL", "OC1", "OC2", "OC6", "OC9")  # OC0 assente, come nella tabella vera
VALUES = {"0": 36715, "1": 129937, "2": 44773, "4": 25128}


def _stat(values: Any = None, *, updated: str = "2026-02-09T23:00:00+0100",
          sex: tuple[str, ...] = ("T",)) -> dict[str, Any]:
    cats = {"freq": ("A",), "sex": sex, "isco08": CODES, "geo": ("IT",), "time": ("2022",)}
    return {"updated": updated, "id": list(cats), "size": [len(c) for c in cats.values()],
            "dimension": {k: {"category": {"index": {c: n for n, c in enumerate(v)}}} for k, v in cats.items()},
            "value": VALUES if values is None else values}


def _serve(monkeypatch: pytest.MonkeyPatch, answer: Any) -> list[httpx.Request]:
    seen: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if isinstance(answer, int):
            return httpx.Response(answer)
        if isinstance(answer, str):
            return httpx.Response(200, text=answer)
        return httpx.Response(200, json=answer)

    monkeypatch.setattr(reference_pay, "_transport", httpx.MockTransport(handle))
    return seen


def _cached() -> Any:
    return extcache.read("eurostat", reference_pay.TABLE, max_age=timedelta(days=1))


def test_a_group_gets_the_official_annual_gross_and_no_isco_code_leaves(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _serve(monkeypatch, _stat())
    out = reference_pay.reference("2411")
    assert out and (out.group, out.gross_year, out.year) == ("OC2", 44773, 2022)
    assert out.label == "professioni intellettuali e scientifiche"
    assert out.updated == "2026-02-09" and "earn_ses22_49" in out.source_url
    url = seen[0].url
    assert url.path.endswith("earn_ses22_49") and url.params["indic_se"] == "ERN"
    assert url.params["geo"] == "IT" and url.params["sizeclas"] == "GE10" and url.params["nace_r2"] == "B-S_X_O"
    assert "isco08" not in url.params and "2411" not in str(url)


@pytest.mark.parametrize("isco", [None, "", "abc", "OC2"])
def test_without_a_code_nothing_is_asked_or_shown(monkeypatch: pytest.MonkeyPatch, isco: str | None) -> None:
    seen = _serve(monkeypatch, _stat())
    assert reference_pay.reference(isco) is None and not seen


def test_a_group_absent_from_the_table_shows_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    _serve(monkeypatch, _stat())
    assert reference_pay.reference("0110") is None  # forze armate: OC0 non c'è


def test_values_as_a_list_with_nulls(monkeypatch: pytest.MonkeyPatch) -> None:
    _serve(monkeypatch, _stat([36715, None, 44773, None, 25128]))
    out = reference_pay.reference("9112")
    assert out and out.gross_year == 25128


@pytest.mark.parametrize("answer", [500, "<html>manutenzione</html>", {"error": [{"status": 400}]}, [],
                                    _stat(sex=("T", "M")), _stat(updated=""), _stat({}), _stat({"2": None}),
                                    _stat([None] * 5), _stat({"2": -1}), _stat({"2": "n.d."})])
def test_a_wrong_or_empty_answer_is_not_cached_and_shows_nothing(monkeypatch: pytest.MonkeyPatch,
                                                                 answer: Any) -> None:
    _serve(monkeypatch, answer)
    assert reference_pay.reference("2411") is None
    assert _cached() is None


def test_an_oversized_answer_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    _serve(monkeypatch, _stat() | {"padding": "x" * reference_pay.MAX_BYTES})
    assert reference_pay.reference("2411") is None


def test_headers_arriving_after_the_deadline_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    ticks = iter([0.0])
    monkeypatch.setattr(reference_pay, "_clock", lambda: next(ticks, 100.0))
    monkeypatch.setattr(reference_pay, "_transport",
                        httpx.MockTransport(lambda _: httpx.Response(200, stream=httpx.ByteStream(b""))))
    with pytest.raises(ValueError, match="troppo lenta"):  # il controllo sta anche prima del ciclo
        reference_pay._download()


def test_a_fresh_cache_does_not_use_the_network(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _serve(monkeypatch, _stat())
    assert reference_pay.reference("2411") and reference_pay.reference("1120")
    assert len(seen) == 1


def test_two_first_uses_together_download_once(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        threading.Event().wait(0.3)  # l'altro filo arriva mentre si scarica
        return httpx.Response(200, json=_stat())

    monkeypatch.setattr(reference_pay, "_transport", httpx.MockTransport(handle))
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(reference_pay.reference, ["2411", "2411"]))
    assert all(results) and len(seen) == 1


def _age(days: int) -> None:
    entry = _cached()
    assert entry
    extcache.write("eurostat", reference_pay.TABLE, entry.value, now=datetime.now(UTC) - timedelta(days=days))


def test_an_expired_cache_is_refreshed(monkeypatch: pytest.MonkeyPatch) -> None:
    _serve(monkeypatch, _stat())
    reference_pay.reference("2411")
    _age(366)
    seen = _serve(monkeypatch, _stat({"2": 45000}, updated="2027-02-01T23:00:00+0100"))
    out = reference_pay.reference("2411")
    assert len(seen) == 1 and out and (out.gross_year, out.updated) == (45000, "2027-02-01")


def test_network_down_uses_the_expired_cache_and_waits_before_retrying(monkeypatch: pytest.MonkeyPatch) -> None:
    _serve(monkeypatch, _stat())
    reference_pay.reference("2411")
    _age(366)
    seen = _serve(monkeypatch, 503)
    for _ in range(2):
        out = reference_pay.reference("2411")
        assert out and out.gross_year == 44773
    assert len(seen) == 1


def test_network_down_without_cache_shows_nothing() -> None:
    assert reference_pay.reference("2411") is None


def test_with_the_sources_offline_no_request_leaves(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _serve(monkeypatch, _stat())
    monkeypatch.setattr(settings, "SOURCES_ONLINE", False)
    assert reference_pay.reference("2411") is None and not seen


def test_offline_the_message_says_the_network_is_off(client: Any, superuser_token_headers: dict[str, str],
                                                     db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "SOURCES_ONLINE", False)
    app = _offer(client, superuser_token_headers, db, "Contabile")
    assert "lettura in rete è spenta" in _get(client, superuser_token_headers, app)["message"]


def test_a_damaged_cache_value_is_downloaded_again(monkeypatch: pytest.MonkeyPatch) -> None:
    extcache.write("eurostat", reference_pay.TABLE, {"strano": 1})
    _serve(monkeypatch, _stat())
    out = reference_pay.reference("2411")
    assert out and out.gross_year == 44773


def test_the_net_is_the_annual_gross_over_thirteen_months(monkeypatch: pytest.MonkeyPatch) -> None:
    _serve(monkeypatch, _stat())
    out = reference_pay.reference("2411", comune="Bologna")
    expected = net_monthly(44773, comune="Bologna", months=13)
    assert out and out.net_month == round(expected.value)


@pytest.mark.parametrize(("title", "digit"), [
    ("Contabile", "3"), ("Contabili (m/f)", "3"), ("Cuoco", "5"), ("Camerieri di sala", "5"), ("Ingegnere", "2"),
    ("Analista programmatore - Milano", "2"), ("Commessa", "5"), ("Barista", "5"), ("Farmacista", "2"),
])
def test_without_esco_the_group_comes_from_the_istat_names(title: str, digit: str) -> None:
    code = classifications.isco_of_title(title)
    assert code and code[0] == digit


@pytest.mark.parametrize("title", [None, "", "Addetto", "Tecnico", "Responsabile", "Operaio", "Segretario",
                                   "Mestiere che non esiste", "Sviluppatore di sogni", "Assistente"])
def test_a_generic_or_unknown_title_gives_no_group(title: str | None) -> None:
    assert classifications.isco_of_title(title) is None


def _offer(client: Any, h: dict[str, str], db: Session, title: str | None) -> Application:
    pid = uuid.UUID(client.post(f"{API}/profiles/", json={"name": f"Rif {uuid.uuid4().hex[:12]}"},
                                headers=h).json()["id"])
    job = Job(profile_id=pid, source="adzuna", data={"title": title} if title else {})
    db.add(job)
    db.commit()
    app = Application(profile_id=pid, job_id=job.id, status="offerta")
    db.add(app)
    db.commit()
    return app


def _get(client: Any, h: dict[str, str], app: Application, query: str = "") -> dict[str, Any]:
    r = client.get(f"{API}/applications/{app.id}/offer/reference{query}", headers=h)
    assert r.status_code == 200
    return r.json()


def test_the_route_says_why_the_figure_is_missing_and_takes_a_chosen_group(
        client: Any, superuser_token_headers: dict[str, str], normal_user_token_headers: dict[str, str], db: Session,
        monkeypatch: pytest.MonkeyPatch) -> None:
    h = superuser_token_headers
    app = _offer(client, h, db, "Contabile - Bologna")
    off = _get(client, h, app)  # rete giù e cache vuota
    assert off["reference"] is None and "Eurostat" in off["message"] and off["source"] == "titolo"
    extcache.write("eurostat", "errore", True, now=datetime.now(UTC) - timedelta(days=1))
    _serve(monkeypatch, _stat())
    for title in (None, "Mestiere che non esiste"):
        out = _get(client, h, _offer(client, h, db, title))
        assert out["reference"] is None and out["source"] is None and "Scegli il gruppo" in out["message"]
        assert [g["code"] for g in out["groups"]] == [f"OC{i}" for i in range(1, 10)]
    chosen = _get(client, h, app, "?group=OC9")
    assert chosen["source"] == "scelto" and chosen["reference"]["gross_year"] == 25128 and chosen["message"] is None
    missing = _get(client, h, app, "?group=OC6")
    assert missing["reference"] is None and "non pubblica" in missing["message"]
    assert client.get(f"{API}/applications/{app.id}/offer/reference?group=XX", headers=h).status_code == 422
    assert client.get(f"{API}/applications/{app.id}/offer/reference",
                      headers=normal_user_token_headers).status_code in (403, 404)


def test_the_route_uses_esco_first(client: Any, superuser_token_headers: dict[str, str], db: Session,
                                   monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> None:
    (tmp_path / "occupations_it.csv").write_text(
        "conceptUri,preferredLabel,altLabels,iscoGroup\nurn:finto:1,contabile,,2411\n", encoding="utf-8")
    monkeypatch.setattr(esco, "ESCO_DIR", tmp_path)
    esco.load_index.cache_clear()
    try:
        _serve(monkeypatch, _stat())
        h = superuser_token_headers
        out = _get(client, h, _offer(client, h, db, "Contabile (m/f) - Bologna"))
        assert out["reference"]["group"] == "OC2" and out["source"] == "titolo" and out["message"] is None
    finally:
        esco.load_index.cache_clear()
